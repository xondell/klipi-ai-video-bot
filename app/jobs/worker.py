from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from app.config.models import LOCAL_WAN_I2V_MODEL, LOCAL_WAN_MODEL
from app.db.repository import Repository
from app.domain.schemas import VideoGenerationSettings
from app.jobs.queue import GenerationTask, JobQueue
from app.services.generation_service import GenerationService

log = logging.getLogger(__name__)
LOCAL_MODELS = {LOCAL_WAN_MODEL, LOCAL_WAN_I2V_MODEL}


class GenerationWorker:
    def __init__(
        self,
        queue: JobQueue,
        generation: GenerationService,
        repo: Repository,
        bot=None,
        telegram_max_upload_mb: int = 49,
    ):
        self.queue = queue
        self.generation = generation
        self.repo = repo
        self.bot = bot
        self.telegram_max_upload_mb = telegram_max_upload_mb
        self._stop = False
        self._last_progress_edit: dict[str, float] = {}

    async def enqueue_recovered(self):
        for j in await self.repo.recover_incomplete_jobs():
            p = await self.repo.get_project(j.project_id)
            if p and p.status != "cancelled":
                await self.queue.put(
                    GenerationTask(j.id, j.project_id, p.telegram_user_id, j.action, j.scene_id, None)
                )

    async def _progress(self, task: GenerationTask, done: int, total: int, label: str):
        await self.repo.update_job(task.job_id, progress=done / max(1, total), status="running")
        if not self.bot:
            return
        # WanGP can print many denoising lines. Keep one Telegram progress message and
        # throttle edits to avoid Bot API rate limits while still exposing real CLI progress.
        import time
        now = time.monotonic()
        last = self._last_progress_edit.get(task.job_id, 0.0)
        force = done >= total or "Generated locally" in label or "Local economy remix" in label
        if not force and now - last < 2.0:
            return
        self._last_progress_edit[task.job_id] = now
        blocks = int(10 * done / max(1, total))
        bar = "█" * blocks + "░" * (10 - blocks)
        text = (
            "🎬 Creating your video\n\n"
            "✅ Audio analysis\n✅ Concept\n✅ Storyboard\n✅ References\n\n"
            f"🎞 Video generation\n{bar} {int(done/max(1,total)*100)}%\n\n{label}"
        )
        try:
            if task.progress_message_id:
                await self.bot.edit_message_text(
                    text,
                    chat_id=task.telegram_user_id,
                    message_id=task.progress_message_id,
                )
            else:
                m = await self.bot.send_message(task.telegram_user_id, text)
                task.progress_message_id = m.message_id
        except Exception:
            pass

    async def _deliver(self, task: GenerationTask, path: Path):
        if not self.bot:
            return
        from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup

        size = path.stat().st_size
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="📤 Get video", callback_data=f"get:{task.project_id}"),
                    InlineKeyboardButton(text="🎞 Scenes", callback_data=f"scenes:{task.project_id}"),
                ],
                [
                    InlineKeyboardButton(text="🔄 Rebuild", callback_data=f"rebuild:{task.project_id}"),
                    InlineKeyboardButton(text="📂 Projects", callback_data="projects:list"),
                ],
            ]
        )
        try:
            if size <= self.telegram_max_upload_mb * 1024 * 1024:
                await self.bot.send_video(
                    task.telegram_user_id,
                    FSInputFile(path),
                    caption="✅ Video complete",
                    reply_markup=kb,
                    supports_streaming=True,
                )
            else:
                await self.bot.send_message(
                    task.telegram_user_id,
                    f"✅ Video complete, but the file is {size/1024/1024:.1f} MB and exceeds the configured Telegram bot delivery limit. It is saved locally at:\n{path}",
                    reply_markup=kb,
                )
        except Exception as exc:
            await self.bot.send_message(
                task.telegram_user_id,
                f"✅ Video was created but Telegram delivery failed. Local file:\n{path}\n\nError: {str(exc)[:300]}",
                reply_markup=kb,
            )

    async def run(self):
        await self.enqueue_recovered()
        while not self._stop:
            task = await self.queue.get()
            try:
                p = await self.repo.get_project(task.project_id)
                if not p or p.status == "cancelled":
                    await self.repo.update_job(task.job_id, status="cancelled", error=None)
                    continue
                await self.repo.update_job(task.job_id, status="running", error=None)
                progress = lambda d, t, l: self._progress(task, d, t, l)
                if task.action == "regenerate_scene" and task.scene_id:
                    path = await self.generation.regenerate_scene(
                        task.project_id, task.scene_id, progress
                    )
                else:
                    path = await self.generation.generate_project(task.project_id, progress)
                await self.repo.update_job(task.job_id, status="completed", progress=1.0)
                await self._deliver(task, path)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                current = await self.repo.get_project(task.project_id)
                if current and current.status == "cancelled":
                    await self.repo.update_job(task.job_id, status="cancelled", error=None)
                    if self.bot:
                        try:
                            await self.bot.send_message(
                                task.telegram_user_id, "❌ Local generation cancelled."
                            )
                        except Exception:
                            pass
                    continue
                log.exception(
                    "generation job failed",
                    extra={
                        "project_id": task.project_id,
                        "job_id": task.job_id,
                        "error": str(exc),
                    },
                )
                await self.repo.update_job(task.job_id, status="failed", error=str(exc))
                await self.repo.update_project(task.project_id, status="failed", error=str(exc))
                if self.bot:
                    try:
                        local = False
                        if current:
                            cfg = VideoGenerationSettings.model_validate(current.settings or {})
                            local = cfg.video_model in LOCAL_MODELS
                        if local:
                            from app.bot.keyboards.inline import local_failure

                            await self.bot.send_message(
                                task.telegram_user_id,
                                "❌ Local generation failed.\n\nCompleted scenes were saved and can be resumed. No paid cloud model was started automatically.",
                                reply_markup=local_failure(task.project_id),
                            )
                        else:
                            await self.bot.send_message(
                                task.telegram_user_id,
                                f"❌ Generation failed. Completed scenes were preserved for resume.\n\n{str(exc)[:700]}",
                            )
                    except Exception:
                        pass
            finally:
                self._last_progress_edit.pop(task.job_id, None)
                self.queue.task_done()

    def stop(self):
        self._stop = True
