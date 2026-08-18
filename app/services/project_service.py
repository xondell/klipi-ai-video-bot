from __future__ import annotations
from pathlib import Path
from uuid import uuid4
from app.db.models import Project
from app.db.repository import Repository
from app.domain.schemas import ProjectManifest, VideoGenerationSettings
from app.storage.files import ProjectStorage

class ProjectService:
    def __init__(self, repo: Repository, storage: ProjectStorage, defaults: VideoGenerationSettings | None = None):
        self.repo=repo; self.storage=storage; self.defaults=defaults or VideoGenerationSettings()

    async def create_from_audio(self, telegram_user_id: int, temp_path: Path, original_name: str) -> Project:
        pid=str(uuid4()); self.storage.init_project(pid)
        audio_path=self.storage.save_audio_copy(pid,temp_path,original_name)
        settings=self.defaults.model_copy(deep=True)
        await self.repo.ensure_user(telegram_user_id)
        p=Project(id=pid,telegram_user_id=telegram_user_id,title=Path(original_name).stem[:180] or "Music Video",status="created",settings=settings.model_dump(),audio_filename=ProjectStorage.safe_filename(original_name),audio_path=str(audio_path))
        await self.repo.create_project(p)
        manifest=ProjectManifest(project_id=pid,telegram_user_id=telegram_user_id,audio_filename=p.audio_filename,audio_path=str(audio_path),status=p.status,settings=settings)
        self.storage.write_json(pid,"project.json",manifest)
        return p

    async def update_settings(self, project_id: str, **updates) -> VideoGenerationSettings:
        p=await self.repo.get_project(project_id)
        if not p: raise KeyError(project_id)
        s=VideoGenerationSettings.model_validate(p.settings or {})
        data=s.model_dump(); data.update(updates); s=VideoGenerationSettings.model_validate(data)
        await self.repo.update_project(project_id,settings=s.model_dump())
        return s
