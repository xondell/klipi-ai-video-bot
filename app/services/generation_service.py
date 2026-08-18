from __future__ import annotations

import asyncio
import hashlib
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path

from app.ai.image_provider import GoogleImageProvider
from app.ai.reasoning import ReasoningService
from app.db.repository import Repository
from app.domain.schemas import AudioAnalysis, Scene, Storyboard, VideoConcept, VideoGenerationSettings, VisualBible
from app.storage.cache import SceneCache
from app.storage.files import ProjectStorage
from app.utils.retry import async_retry
from app.video.compositor import VideoCompositor
from app.video.ffmpeg import FFmpegService
from app.video.providers.local_wan import (
    LOCAL_WAN_I2V_MODEL_ID,
    LOCAL_WAN_MODEL_ID,
    LocalWanVideoProvider,
)
from app.video.providers.omni import GeminiOmniVideoProvider
from app.video.providers.veo import VeoVideoProvider

log = logging.getLogger(__name__)
ProgressCallback = Callable[[int, int, str], Awaitable[None]]
LOCAL_MODELS = {LOCAL_WAN_MODEL_ID, LOCAL_WAN_I2V_MODEL_ID}


class GenerationService:
    def __init__(
        self,
        *,
        client,
        repo: Repository,
        storage: ProjectStorage,
        cache: SceneCache,
        image_provider: GoogleImageProvider,
        reasoning: ReasoningService,
        ffmpeg: FFmpegService,
        max_parallel: int = 2,
        retries: int = 3,
        poll_interval: float = 5,
        timeout_seconds: int = 720,
        local_provider: LocalWanVideoProvider | None = None,
    ):
        self.client = client
        self.repo = repo
        self.storage = storage
        self.cache = cache
        self.image = image_provider
        self.reasoning = reasoning
        self.ffmpeg = ffmpeg
        self.compositor = VideoCompositor(ffmpeg)
        self.sem = asyncio.Semaphore(max_parallel)
        self.retries = retries
        self.poll_interval = poll_interval
        self.timeout_seconds = timeout_seconds
        self.local_provider = local_provider

    @staticmethod
    def is_local_model(model: str) -> bool:
        return model in LOCAL_MODELS

    def provider(self, model: str):
        if model == LOCAL_WAN_MODEL_ID or model == LOCAL_WAN_I2V_MODEL_ID:
            if not self.local_provider:
                raise RuntimeError("Local Wan is not configured. Run ./setup_local_ai.sh")
            return self.local_provider
        if model == "gemini-omni-flash-preview":
            return GeminiOmniVideoProvider(self.client, model, self.poll_interval)
        if model.startswith("veo-3.1-"):
            return VeoVideoProvider(self.client, model, self.poll_interval, self.timeout_seconds)
        raise ValueError(f"Unsupported video model: {model}")

    async def cancel_project(self, project_id: str, scene_id: int | None = None) -> int:
        if not self.local_provider:
            return 0
        return await self.local_provider.cancel_project(project_id, scene_id)

    @staticmethod
    def _reference_hashes(paths: list[Path]) -> list[str]:
        return [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.exists()]

    async def ensure_reference(
        self,
        project_id: str,
        bible: VisualBible,
        concept: VideoConcept,
        settings: VideoGenerationSettings,
    ) -> list[Path]:
        root = self.storage.project_dir(project_id) / "references"
        if bible.main_character or bible.character_description:
            out = root / "main_character.png"
            prompt = (
                f"Master character reference sheet for consistent video generation. "
                f"{bible.main_character or concept.main_subject}. {bible.character_description or ''}. "
                f"Clothing: {bible.clothing or 'as defined by concept'}. Neutral full-body and portrait presentation. "
                f"{bible.visual_style}. Lighting: {bible.lighting}. Palette: {', '.join(bible.color_palette)}. No text."
            )
        else:
            out = root / "style_reference.png"
            prompt = (
                f"Master style and environment reference for a music video. World: {bible.environment}. "
                f"Architecture: {bible.architecture or 'organic environment'}. Style: {bible.visual_style}. "
                f"Lighting: {bible.lighting}. Palette: {', '.join(bible.color_palette)}. "
                f"Texture: {bible.texture}. No text."
            )
        if out.exists():
            return [out]
        await self.image.generate_reference(
            prompt,
            out,
            "9:16" if settings.aspect_ratio in {"9:16", "4:5"} else "16:9",
        )
        return [out]

    @staticmethod
    def _local_economy_indices(
        total: int, target: int = 20, priorities: list[int] | None = None
    ) -> set[int]:
        target = min(max(1, target), total)
        if total <= target:
            return set(range(total))
        if target == 1:
            if priorities and len(priorities) == total:
                return {max(range(total), key=lambda i: (priorities[i], -i))}
            return {0}
        if priorities and len(priorities) == total:
            # Preserve opening/closing continuity, then let the AI-assigned priority
            # choose musically/narratively important unique Wan generations.
            selected = {0, total - 1}
            ranked = sorted(range(total), key=lambda i: (-int(priorities[i]), i))
            for idx in ranked:
                selected.add(idx)
                if len(selected) >= target:
                    break
            return selected
        # Backward-compatible deterministic fallback for old storyboards that predate
        # local_generation_priority.
        return {round(i * (total - 1) / (target - 1)) for i in range(target)}

    def _use_video(self, idx: int, total: int, mode: str) -> bool:
        if mode == "full_ai":
            return True
        if mode in {"standard", "local_free"}:
            return (idx % 6) != 5
        if mode == "local_economy":
            return idx in self._local_economy_indices(total, 20)
        return idx in {0, total - 1} or idx % 2 == 0

    async def _generate_video_with_rewrite(self, provider, scene, settings, raw, refs):
        async def call():
            return await provider.generate_scene(scene, settings, raw, refs)

        # Retrying a local inference can waste tens of minutes and repeat an OOM.
        # Local failures are surfaced for explicit Retry Local; cloud retains transient retries.
        attempts = 1 if getattr(provider, "is_local", False) else self.retries
        try:
            return await async_retry(call, attempts)
        except Exception as exc:
            text = str(exc).lower()
            if not getattr(provider, "is_local", False) and any(
                x in text for x in ["safety", "blocked", "policy", "invalid prompt", "400"]
            ):
                revised = await self.reasoning.rewrite_rejected_prompt(scene.prompt)
                scene = scene.model_copy(update={"prompt": revised})
                return await provider.generate_scene(scene, settings, raw, refs)
            raise

    def _cache_parts(self, settings: VideoGenerationSettings) -> tuple[str, dict]:
        if self.is_local_model(settings.video_model):
            lp = self.local_provider
            extras = {
                "width": lp.config.width if lp else 832,
                "height": lp.config.height if lp else 480,
                "frames": lp.config.frames if lp else 49,
                "steps": lp.config.steps if lp else 20,
                "seed": -1,
                "low_memory_fallback": lp.config.low_memory_fallback if lp else False,
            }
            return "local_wan", extras
        return ("omni" if settings.video_model.startswith("gemini-omni") else "veo"), {}

    async def _one_scene(
        self,
        project_id: str,
        scene: Scene,
        settings: VideoGenerationSettings,
        refs: list[Path],
        force: bool = False,
    ) -> Path:
        root = self.storage.project_dir(project_id)
        raw = root / "scenes/raw" / f"scene_{scene.id:03d}.mp4"
        norm = root / "scenes/normalized" / f"scene_{scene.id:03d}.mp4"
        existing = await self.repo.get_scene(project_id, scene.id)
        provider_name, extras = self._cache_parts(settings)
        key = self.cache.key(
            provider=provider_name,
            model=settings.video_model,
            prompt=scene.prompt,
            reference_hashes=self._reference_hashes(refs),
            aspect_ratio=settings.aspect_ratio,
            duration=scene.target_duration,
            resolution=settings.resolution,
            extras=extras,
        )
        if (
            not force
            and existing
            and existing.status in {"generated", "assembled"}
            and existing.cache_key == key
            and existing.normalized_path
            and Path(existing.normalized_path).exists()
        ):
            return Path(existing.normalized_path)
        await self.repo.upsert_scene(
            project_id, scene.id, scene.prompt, status="generating", cache_key=key, error=None
        )
        if not force and self.cache.get(key, raw):
            await self.ffmpeg.normalize_scene(
                raw,
                norm,
                settings.aspect_ratio,
                scene.target_duration,
                scene.transition_in,
                scene.transition_out,
            )
            await self.repo.upsert_scene(
                project_id,
                scene.id,
                scene.prompt,
                status="generated",
                raw_path=str(raw),
                normalized_path=str(norm),
                cache_key=key,
                settings={"cache_hit": True, "provider": provider_name, "model": settings.video_model, **extras},
            )
            return norm

        provider = self.provider(settings.video_model)
        if getattr(provider, "is_local", False):
            await self._generate_video_with_rewrite(provider, scene, settings, raw, refs)
        else:
            async with self.sem:
                await self._generate_video_with_rewrite(provider, scene, settings, raw, refs)
                # Cloud providers can honor scene durations; retry a materially short response once.
                generated_duration = await self.ffmpeg.probe_duration(raw)
                shortage = scene.target_duration - generated_duration
                if shortage > max(0.35, 3 / self.ffmpeg.fps):
                    strict_scene = scene.model_copy(
                        update={
                            "prompt": scene.prompt
                            + f"\nCritical timing requirement: the generated shot must contain continuous usable motion for at least {scene.target_duration:.2f} seconds."
                        }
                    )
                    raw.unlink(missing_ok=True)
                    await self._generate_video_with_rewrite(provider, strict_scene, settings, raw, refs)

        self.cache.put(key, raw, overwrite=force)
        await self.ffmpeg.normalize_scene(
            raw,
            norm,
            settings.aspect_ratio,
            scene.target_duration,
            scene.transition_in,
            scene.transition_out,
        )
        await self.repo.upsert_scene(
            project_id,
            scene.id,
            scene.prompt,
            status="generated",
            raw_path=str(raw),
            normalized_path=str(norm),
            cache_key=key,
            settings={"provider": provider_name, "model": settings.video_model, **extras},
        )
        return norm

    async def _one_still(self, project_id: str, scene: Scene, settings: VideoGenerationSettings) -> Path:
        root = self.storage.project_dir(project_id)
        img = root / "scenes/raw" / f"scene_{scene.id:03d}.png"
        norm = root / "scenes/normalized" / f"scene_{scene.id:03d}.mp4"
        existing = await self.repo.get_scene(project_id, scene.id)
        if (
            existing
            and existing.status in {"generated", "assembled"}
            and existing.normalized_path
            and Path(existing.normalized_path).exists()
        ):
            return Path(existing.normalized_path)
        prompt = f"Music video keyframe, {scene.prompt}. Freeze one visually strong moment. No text."
        await self.image.generate_reference(
            prompt, img, "9:16" if settings.aspect_ratio in {"9:16", "4:5"} else "16:9"
        )
        await self.ffmpeg.still_motion_scene(img, norm, settings.aspect_ratio, scene.target_duration)
        await self.repo.upsert_scene(
            project_id,
            scene.id,
            scene.prompt,
            status="generated",
            raw_path=str(img),
            normalized_path=str(norm),
            settings={"economy_still": True},
        )
        return norm

    async def _one_local_reuse(
        self,
        project_id: str,
        scene: Scene,
        settings: VideoGenerationSettings,
        source_raw: Path,
        source_scene_id: int,
        variant: int,
    ) -> Path:
        root = self.storage.project_dir(project_id)
        norm = root / "scenes/normalized" / f"scene_{scene.id:03d}.mp4"
        source_sha256 = hashlib.sha256(source_raw.read_bytes()).hexdigest()
        reuse_signature = {
            "local_economy_reuse": True,
            "source_scene_id": source_scene_id,
            "source_sha256": source_sha256,
            "prompt_sha256": hashlib.sha256(scene.prompt.encode("utf-8")).hexdigest(),
            "variant": int(variant) % 4,
            "aspect_ratio": settings.aspect_ratio,
            "target_duration": round(float(scene.target_duration), 6),
            "provider": "local_wan",
            "model": settings.video_model,
        }
        existing = await self.repo.get_scene(project_id, scene.id)
        if (
            existing
            and existing.status in {"generated", "assembled"}
            and all((existing.settings or {}).get(k) == v for k, v in reuse_signature.items())
            and existing.normalized_path
            and Path(existing.normalized_path).exists()
        ):
            return Path(existing.normalized_path)
        await self.ffmpeg.remix_motion_scene(
            source_raw, norm, settings.aspect_ratio, scene.target_duration, variant=variant
        )
        await self.repo.upsert_scene(
            project_id,
            scene.id,
            scene.prompt,
            status="generated",
            raw_path=str(source_raw),
            normalized_path=str(norm),
            settings=reuse_signature,
        )
        return norm

    async def _generate_local_scenes(
        self,
        project_id: str,
        storyboard: Storyboard,
        settings: VideoGenerationSettings,
        refs: list[Path],
        progress: ProgressCallback | None,
    ) -> list[Path]:
        total = len(storyboard.scenes)
        if settings.generation_mode == "local_economy":
            priorities = [int(scene.local_generation_priority) for scene in storyboard.scenes]
            selected = sorted(self._local_economy_indices(total, 20, priorities))
        else:
            selected = [i for i in range(total) if self._use_video(i, total, settings.generation_mode)]
        if not selected and total:
            selected = [0]
        results: dict[int, Path] = {}
        raw_sources: dict[int, Path] = {}
        done = 0

        # Deliberately sequential at the service layer as a second guard in addition to
        # LocalWanVideoProvider's semaphore: this laptop must never run two Wan generations.
        for idx in selected:
            scene = storyboard.scenes[idx]
            previous_hook = self.local_provider.progress_hook if self.local_provider else None

            async def wangp_progress(step: int, step_total: int, phase: str, *, _scene=scene) -> None:
                if not progress:
                    return
                # Overall timeline progress remains scene-based.  The WanGP line below is
                # parsed from its real CLI output; no fake per-scene percentage is invented.
                await progress(
                    done,
                    total,
                    f"Provider: 🖥 Local Wan 2.1 — FREE\n"
                    f"Scene: {_scene.id} / {total}\n"
                    f"GPU: {self.local_provider.gpu_name if self.local_provider else 'Local NVIDIA GPU'}\n"
                    f"Status: Generating locally...\nWanGP: {step} / {step_total} • {phase}",
                )

            if self.local_provider:
                self.local_provider.progress_hook = wangp_progress
            try:
                out = await self._one_scene(project_id, scene, settings, refs)
                results[idx] = out
                row = await self.repo.get_scene(project_id, scene.id)
                if not row or not row.raw_path:
                    raise RuntimeError(f"Local scene {scene.id} has no raw source")
                raw_sources[idx] = Path(row.raw_path)
                done += 1
                if progress:
                    await progress(
                        done,
                        total,
                        f"Provider: 🖥 Local Wan 2.1 — FREE\nScene: {scene.id} / {total}\nGPU: {self.local_provider.gpu_name if self.local_provider else 'Local NVIDIA GPU'}\nStatus: Generated locally",
                    )
            except Exception as exc:
                await self.repo.upsert_scene(
                    project_id, scene.id, scene.prompt, status="failed", error=str(exc)
                )
                raise
            finally:
                if self.local_provider:
                    self.local_provider.progress_hook = previous_hook

        # Fill ungenerated timeline segments with deterministic FFmpeg variations of the
        # nearest local Wan scene. No paid cloud video fallback is ever invoked.
        for idx, scene in enumerate(storyboard.scenes):
            if idx in results:
                continue
            nearest = min(selected, key=lambda source_idx: abs(source_idx - idx))
            out = await self._one_local_reuse(
                project_id,
                scene,
                settings,
                raw_sources[nearest],
                storyboard.scenes[nearest].id,
                variant=idx,
            )
            results[idx] = out
            done += 1
            if progress:
                await progress(
                    done,
                    total,
                    f"Provider: 🖥 Local Wan 2.1 — FREE\nScene: {scene.id} / {total}\nGPU: {self.local_provider.gpu_name if self.local_provider else 'Local NVIDIA GPU'}\nStatus: Local economy remix",
                )
        return [results[i] for i in range(total)]

    async def generate_project(self, project_id: str, progress: ProgressCallback | None = None) -> Path:
        p = await self.repo.get_project(project_id)
        if (
            not p
            or not p.storyboard
            or not p.analysis
            or not p.concept
            or not p.visual_bible
            or not p.audio_path
        ):
            raise ValueError("Project is not ready for generation")
        settings = VideoGenerationSettings.model_validate(p.settings)
        analysis = AudioAnalysis.model_validate(p.analysis)
        storyboard = Storyboard.model_validate(p.storyboard)
        concept = VideoConcept.model_validate(p.concept)
        bible = VisualBible.model_validate(p.visual_bible)
        await self.repo.update_project(project_id, status="generating", error=None)

        # Pure T2V local mode does not need a cloud-generated reference image.
        if settings.video_model == LOCAL_WAN_MODEL_ID:
            refs: list[Path] = []
        else:
            refs = await self.ensure_reference(project_id, bible, concept, settings)

        total = len(storyboard.scenes)
        if self.is_local_model(settings.video_model):
            normalized = await self._generate_local_scenes(
                project_id, storyboard, settings, refs, progress
            )
        else:
            completed_count = 0
            progress_lock = asyncio.Lock()

            async def work(idx, scene):
                nonlocal completed_count
                try:
                    if self._use_video(idx, total, settings.generation_mode):
                        out = await self._one_scene(project_id, scene, settings, refs)
                    else:
                        out = await self._one_still(project_id, scene, settings)
                    if progress:
                        async with progress_lock:
                            completed_count += 1
                            await progress(completed_count, total, f"Scene {scene.id}/{total}")
                    return idx, out
                except Exception as exc:
                    await self.repo.upsert_scene(
                        project_id, scene.id, scene.prompt, status="failed", error=str(exc)
                    )
                    raise

            results = await asyncio.gather(*(work(i, s) for i, s in enumerate(storyboard.scenes)))
            normalized = [path for _, path in sorted(results)]

        output = self.storage.project_dir(project_id) / "output/final.mp4"
        await self.compositor.assemble(
            normalized,
            Path(p.audio_path),
            output,
            analysis.duration,
            [s.transition_out for s in storyboard.scenes[:-1]],
        )
        for scene in storyboard.scenes:
            row = await self.repo.get_scene(project_id, scene.id)
            if row and row.status == "generated":
                await self.repo.upsert_scene(
                    project_id,
                    scene.id,
                    scene.prompt,
                    status="assembled",
                    normalized_path=row.normalized_path,
                    raw_path=row.raw_path,
                    cache_key=row.cache_key or None,
                    settings=row.settings,
                )
        await self.repo.update_project(project_id, status="completed", output_path=str(output), error=None)
        return output

    async def regenerate_scene(
        self,
        project_id: str,
        scene_id: int,
        progress: ProgressCallback | None = None,
    ) -> Path:
        p = await self.repo.get_project(project_id)
        if (
            not p
            or not p.storyboard
            or not p.analysis
            or not p.concept
            or not p.visual_bible
            or not p.audio_path
        ):
            raise ValueError("Project not ready")
        sb = Storyboard.model_validate(p.storyboard)
        scene = next((s for s in sb.scenes if s.id == scene_id), None)
        if not scene:
            raise KeyError(scene_id)
        settings = VideoGenerationSettings.model_validate(p.settings)
        if settings.video_model == LOCAL_WAN_MODEL_ID:
            refs: list[Path] = []
        else:
            refs = await self.ensure_reference(
                project_id,
                VisualBible.model_validate(p.visual_bible),
                VideoConcept.model_validate(p.concept),
                settings,
            )
        await self._one_scene(project_id, scene, settings, refs, force=True)
        rows = await self.repo.list_scenes(project_id)
        paths = [Path(r.normalized_path) for r in rows if r.normalized_path]
        if len(paths) != len(sb.scenes):
            raise RuntimeError("Cannot reassemble: some scenes are missing")
        output = self.storage.project_dir(project_id) / "output/final.mp4"
        await self.compositor.assemble(
            paths,
            Path(p.audio_path),
            output,
            AudioAnalysis.model_validate(p.analysis).duration,
            [s.transition_out for s in sb.scenes[:-1]],
        )
        await self.repo.update_project(project_id, status="completed", output_path=str(output), error=None)
        if progress:
            await progress(scene_id, len(sb.scenes), f"Scene {scene_id} regenerated")
        return output
