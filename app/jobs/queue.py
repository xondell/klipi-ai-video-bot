from __future__ import annotations
import asyncio
from dataclasses import dataclass

@dataclass(slots=True)
class GenerationTask:
    job_id: str
    project_id: str
    telegram_user_id: int
    action: str="generate"
    scene_id: int | None=None
    progress_message_id: int | None=None

class JobQueue:
    def __init__(self): self._q: asyncio.Queue[GenerationTask]=asyncio.Queue()
    async def put(self,task:GenerationTask): await self._q.put(task)
    async def get(self)->GenerationTask: return await self._q.get()
    def task_done(self): self._q.task_done()
