from __future__ import annotations
from pathlib import Path
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message, InlineKeyboardButton, InlineKeyboardMarkup
from app.bot.keyboards.inline import completed, storyboard_actions

router=Router(name="projects")

def _fmt(sec):
    s=int(round(sec or 0)); return f"{s//60:02d}:{s%60:02d}"

async def show_projects(message: Message, user_id: int, repo):
    projects=await repo.list_projects(user_id,10)
    if not projects: await message.answer("📂 No projects yet."); return
    rows=[]
    for i,p in enumerate(projects,1):
        rows.append([InlineKeyboardButton(text=f"{i}. {p.title[:26]} • {_fmt(p.audio_duration)} • {p.status.title()}",callback_data=f"project:show:{p.id}")])
    await message.answer("📂 My projects",reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

@router.message(Command("projects"))
async def projects_cmd(message: Message, repo): await show_projects(message,message.from_user.id,repo)

@router.callback_query(F.data == "projects:list")
async def projects_cb(query: CallbackQuery, repo): await query.answer(); await show_projects(query.message,query.from_user.id,repo)

@router.callback_query(F.data.startswith("project:show:"))
async def project_show(query: CallbackQuery, repo):
    pid=query.data.rsplit(":",1)[1]; p=await repo.get_project(pid); await query.answer()
    if not p or p.telegram_user_id!=query.from_user.id: await query.message.answer("Project not found."); return
    text=f"🎬 {p.title}\n\nTrack: {p.audio_filename}\nDuration: {_fmt(p.audio_duration)}\nStatus: {p.status.title()}"
    if p.error: text+=f"\n\nLast error: {p.error[:500]}"
    kb=completed(pid) if p.status=="completed" and p.output_path and Path(p.output_path).exists() else storyboard_actions(pid) if p.storyboard else None
    await query.message.answer(text,reply_markup=kb)
