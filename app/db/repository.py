from __future__ import annotations
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession
from app.db.models import GenerationJob, Project, SceneRecord, User

class Repository:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]):
        self.sf = session_factory


    async def ensure_user(self, telegram_user_id: int) -> User:
        async with self.sf() as s:
            q=select(User).where(User.telegram_user_id==telegram_user_id)
            row=(await s.scalars(q)).first()
            if row is None:
                row=User(telegram_user_id=telegram_user_id); s.add(row); await s.commit(); await s.refresh(row)
            return row

    async def create_project(self, project: Project) -> Project:
        async with self.sf() as s:
            s.add(project); await s.commit(); await s.refresh(project); return project

    async def get_project(self, project_id: str) -> Project | None:
        async with self.sf() as s: return await s.get(Project, project_id)

    async def get_owned_project(self, project_id: str, telegram_user_id: int) -> Project | None:
        async with self.sf() as s:
            q = select(Project).where(Project.id==project_id, Project.telegram_user_id==telegram_user_id)
            return (await s.scalars(q)).first()

    async def update_project(self, project_id: str, **values) -> None:
        async with self.sf() as s:
            p = await s.get(Project, project_id)
            if not p: raise KeyError(project_id)
            for k,v in values.items(): setattr(p,k,v)
            await s.commit()

    async def list_projects(self, telegram_user_id: int, limit: int = 10) -> list[Project]:
        async with self.sf() as s:
            q = select(Project).where(Project.telegram_user_id==telegram_user_id).order_by(Project.created_at.desc()).limit(limit)
            return list((await s.scalars(q)).all())

    async def get_active_project(self, telegram_user_id: int) -> Project | None:
        """Return the newest project that may still own an active generation process."""
        async with self.sf() as s:
            q = (
                select(Project)
                .where(
                    Project.telegram_user_id == telegram_user_id,
                    Project.status.in_(["queued", "generating"]),
                )
                .order_by(Project.updated_at.desc(), Project.created_at.desc())
                .limit(1)
            )
            return (await s.scalars(q)).first()

    async def upsert_scene(self, project_id: str, scene_id: int, prompt: str, **values) -> None:
        async with self.sf() as s:
            q = select(SceneRecord).where(SceneRecord.project_id==project_id, SceneRecord.scene_id==scene_id)
            row = (await s.scalars(q)).first()
            if row is None:
                row = SceneRecord(project_id=project_id, scene_id=scene_id, prompt=prompt)
                s.add(row)
            row.prompt = prompt
            for k,v in values.items(): setattr(row,k,v)
            await s.commit()

    async def get_scene(self, project_id: str, scene_id: int) -> SceneRecord | None:
        async with self.sf() as s:
            q = select(SceneRecord).where(SceneRecord.project_id==project_id, SceneRecord.scene_id==scene_id)
            return (await s.scalars(q)).first()

    async def list_scenes(self, project_id: str) -> list[SceneRecord]:
        async with self.sf() as s:
            q = select(SceneRecord).where(SceneRecord.project_id==project_id).order_by(SceneRecord.scene_id)
            return list((await s.scalars(q)).all())

    async def create_job(self, job: GenerationJob) -> GenerationJob:
        async with self.sf() as s: s.add(job); await s.commit(); return job

    async def update_job(self, job_id: str, **values) -> None:
        async with self.sf() as s:
            j = await s.get(GenerationJob, job_id)
            if not j: return
            for k,v in values.items(): setattr(j,k,v)
            await s.commit()

    async def recover_incomplete_jobs(self) -> list[GenerationJob]:
        async with self.sf() as s:
            q = select(GenerationJob).where(GenerationJob.status.in_(["queued","running"]))
            return list((await s.scalars(q)).all())
