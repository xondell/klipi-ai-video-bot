import pytest
pytest.importorskip("aiosqlite")
from app.db.models import Project
from app.db.repository import Repository
from app.db.session import create_engine_and_session, init_db

@pytest.mark.asyncio
async def test_repository(tmp_path):
    eng,sf=create_engine_and_session(f"sqlite+aiosqlite:///{tmp_path}/app.db"); await init_db(eng); repo=Repository(sf)
    p=Project(id="00000000-0000-0000-0000-000000000001",telegram_user_id=1,title="x",status="created",settings={})
    await repo.create_project(p); assert (await repo.get_project(p.id)).title=="x"
    await repo.upsert_scene(p.id,1,"prompt",status="generated"); assert (await repo.get_scene(p.id,1)).status=="generated"
    await eng.dispose()
