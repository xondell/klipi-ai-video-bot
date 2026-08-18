from __future__ import annotations
import argparse, asyncio, shutil, sys
from app.config.settings import settings

async def run_bot() -> None:
    missing=settings.validate_runtime_secrets()
    if missing: raise RuntimeError("Missing required environment variables: " + ", ".join(missing))
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("FFmpeg is not installed. Ubuntu: sudo apt update && sudo apt install -y ffmpeg")
    settings.ensure_dirs()

    from aiogram import Bot, Dispatcher
    from aiogram.fsm.storage.memory import MemoryStorage
    from app.ai.client import GoogleClient
    from app.ai.image_provider import GoogleImageProvider
    from app.ai.reasoning import ReasoningService
    from app.audio.analyzer import AudioAnalyzer
    from app.audio.gemini_analyzer import GeminiAudioAnalyzer
    from app.bot.routers import start_router, upload_router, settings_router, generation_router, projects_router
    from app.db.repository import Repository
    from app.db.session import create_engine_and_session, init_db
    from app.jobs.queue import JobQueue
    from app.jobs.worker import GenerationWorker
    from app.services.generation_service import GenerationService
    from app.services.project_service import ProjectService
    from app.services.storyboard_service import StoryboardService
    from app.storage.cache import SceneCache
    from app.storage.files import ProjectStorage
    from app.utils.logging import setup_logging
    from app.video.ffmpeg import FFmpegService
    from app.video.providers.local_wan import LocalWanConfig, LocalWanVideoProvider
    from app.domain.schemas import VideoGenerationSettings

    setup_logging(settings.log_level)
    engine,sf=create_engine_and_session(settings.database_url); await init_db(engine)
    repo=Repository(sf); storage=ProjectStorage(settings.data_dir); cache=SceneCache(settings.data_dir/"cache")
    google=GoogleClient(settings.gemini_api_key).client
    reasoning=ReasoningService(google,settings.default_reasoning_model,settings.gemini_thinking_level)
    image=GoogleImageProvider(google,settings.default_image_model)
    audio=AudioAnalyzer(GeminiAudioAnalyzer(google,settings.default_reasoning_model,settings.gemini_thinking_level))
    defaults=VideoGenerationSettings(
        aspect_ratio=settings.default_aspect_ratio, resolution=settings.default_video_resolution,
        video_model=settings.default_video_model, generation_mode=settings.default_generation_mode, style=settings.default_style,
    )
    project_service=ProjectService(repo,storage,defaults); storyboard_service=StoryboardService(repo,storage,audio,reasoning)
    ffmpeg=FFmpegService()
    local_provider=None
    if settings.local_video_enabled and settings.wangp_dir and settings.wangp_python:
        local_provider=LocalWanVideoProvider(LocalWanConfig(
            wangp_dir=settings.wangp_dir.expanduser().resolve(),
            wangp_python=settings.wangp_python.expanduser().resolve(),
            hf_cache_dir=settings.local_model_cache_dir.expanduser().resolve() if settings.local_model_cache_dir else None,
            width=settings.local_video_width,
            height=settings.local_video_height,
            frames=settings.local_video_frames,
            steps=settings.local_video_steps,
            timeout_seconds=settings.local_video_generation_timeout,
            max_concurrency=settings.local_video_max_concurrency,
            low_memory_fallback=settings.local_wangp_low_memory_fallback,
        ))
    generation=GenerationService(client=google,repo=repo,storage=storage,cache=cache,image_provider=image,reasoning=reasoning,ffmpeg=ffmpeg,max_parallel=settings.max_parallel_video_generations,retries=settings.max_video_retries,poll_interval=settings.google_poll_interval_seconds,timeout_seconds=settings.veo_timeout_seconds,local_provider=local_provider)
    queue=JobQueue(); bot=Bot(settings.telegram_bot_token); worker=GenerationWorker(queue,generation,repo,bot,settings.telegram_max_upload_mb)
    dp=Dispatcher(storage=MemoryStorage())
    for r in [start_router,upload_router,settings_router,generation_router,projects_router]: dp.include_router(r)
    worker_task=asyncio.create_task(worker.run(),name="generation-worker")
    try:
        await dp.start_polling(bot,settings=settings,repo=repo,storage=storage,project_service=project_service,storyboard_service=storyboard_service,reasoning=reasoning,job_queue=queue,generation_service=generation)
    finally:
        worker.stop(); worker_task.cancel()
        try: await worker_task
        except asyncio.CancelledError: pass
        await bot.session.close(); await engine.dispose()
        try:
            close=getattr(google,"close",None)
            if close: close()
        except Exception: pass

async def run_smoke() -> int:
    """Offline startup smoke check: imports, DB init, and router registration without network calls."""
    settings.ensure_dirs()
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        print("SMOKE FAIL: ffmpeg/ffprobe missing"); return 1
    try:
        from aiogram import Dispatcher
        from aiogram.fsm.storage.memory import MemoryStorage
        from app.bot.routers import start_router, upload_router, settings_router, generation_router, projects_router
        from app.db.session import create_engine_and_session, init_db
        engine,_=create_engine_and_session(settings.database_url); await init_db(engine)
        dp=Dispatcher(storage=MemoryStorage())
        for r in [start_router,upload_router,settings_router,generation_router,projects_router]: dp.include_router(r)
        print(f"SMOKE OK: database initialized; {len(dp.sub_routers)} routers registered")
        await engine.dispose(); return 0
    except Exception as exc:
        print(f"SMOKE FAIL: {exc}"); return 1

async def _main(argv: list[str]) -> int:
    parser=argparse.ArgumentParser(prog="python -m app.main")
    sub=parser.add_subparsers(dest="command"); sub.add_parser("run"); doctor_p=sub.add_parser("doctor"); doctor_p.add_argument("--local-video-test",action="store_true"); sub.add_parser("smoke")
    ns=parser.parse_args(argv)
    if ns.command=="doctor":
        from app.doctor import run_doctor
        return await run_doctor(settings,local_video_test=getattr(ns,"local_video_test",False))
    if ns.command=="smoke": return await run_smoke()
    await run_bot(); return 0

def main():
    try: raise SystemExit(asyncio.run(_main(sys.argv[1:])))
    except KeyboardInterrupt: raise SystemExit(130)

if __name__ == "__main__": main()
