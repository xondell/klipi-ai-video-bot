from __future__ import annotations
from aiogram import Router, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from app.bot.keyboards.inline import main_menu
from app.bot.states import CreateVideo

router = Router(name="start")

HELP = """🎬 AI Music Video Generator

1. Tap Create music video.
2. Send MP3, WAV, M4A, OGG or FLAC.
3. Pick scene duration, format, model, generation mode and style.
4. Review the storyboard and approximate cost.
5. Tap Generate.

Commands: /start /new /projects /settings /help /cancel"""

@router.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("🎬 AI Music Video Generator\n\nTurn a music track into an AI-generated video clip.", reply_markup=main_menu())

@router.message(Command("new"))
async def new_cmd(message: Message, state: FSMContext):
    await state.clear(); await state.set_state(CreateVideo.waiting_audio)
    await message.answer("🎵 Send me your audio file.\n\nSupported:\nMP3\nWAV\nM4A\nOGG\nFLAC")

@router.callback_query(F.data == "create:new")
async def new_cb(query: CallbackQuery, state: FSMContext):
    await query.answer(); await state.clear(); await state.set_state(CreateVideo.waiting_audio)
    await query.message.answer("🎵 Send me your audio file.\n\nSupported:\nMP3\nWAV\nM4A\nOGG\nFLAC")

@router.message(Command("help"))
async def help_cmd(message: Message): await message.answer(HELP, reply_markup=main_menu())

@router.callback_query(F.data == "help:show")
async def help_cb(query: CallbackQuery): await query.answer(); await query.message.answer(HELP, reply_markup=main_menu())

@router.message(Command("cancel"))
async def cancel(message: Message, state: FSMContext, repo, generation_service):
    await state.clear()
    active = await repo.get_active_project(message.from_user.id)
    stopped = 0
    if active is not None:
        # This targets only subprocesses owned by the selected project; it never kills
        # unrelated WanGP jobs or other OS processes.
        stopped = await generation_service.cancel_project(active.id)
        await repo.update_project(active.id, status="cancelled", error=None)
    suffix = " Active local generation was stopped." if stopped else ""
    await message.answer("Cancelled." + suffix, reply_markup=main_menu())
