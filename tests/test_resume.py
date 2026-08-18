import pytest
pytest.importorskip("aiosqlite")
from app.db.models import Project, GenerationJob
from app.db.repository import Repository
from app.db.session import create_engine_and_session, init_db

@pytest.mark.asyncio
async def test_resume_jobs(tmp_path):
    eng,sf=create_engine_and_session(f"sqlite+aiosqlite:///{tmp_path}/app.db"); await init_db(eng); repo=Repository(sf)
    p=Project(id="00000000-0000-0000-0000-000000000002",telegram_user_id=1,title="x",status="queued",settings={}); await repo.create_project(p)
    await repo.create_job(GenerationJob(id="00000000-0000-0000-0000-000000000003",project_id=p.id,status="running",action="generate"))
    jobs=await repo.recover_incomplete_jobs(); assert len(jobs)==1 and jobs[0].project_id==p.id
    await eng.dispose()
