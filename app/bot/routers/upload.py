from __future__ import annotations
import tempfile
from pathlib import Path
from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from app.bot.keyboards.inline import scene_duration
from app.bot.states import CreateVideo

router = Router(name="upload")
SUPPORTED={".mp3",".wav",".m4a",".ogg",".flac"}

def _pick(message: Message):
    if message.audio:
        return message.audio, message.audio.file_name or "audio.mp3", message.audio.mime_type
    if message.document:
        return message.document, message.document.file_name or "audio", message.document.mime_type
    if message.voice:
        return message.voice, "voice.ogg", message.voice.mime_type
    return None,None,None

@router.message(CreateVideo.waiting_audio, F.audio | F.document | F.voice)
async def receive_audio(message: Message, state: FSMContext, bot, project_service, storyboard_service, settings):
    obj,name,mime=_pick(message)
    if obj is None: return
    ext=Path(name).suffix.lower()
    if ext not in SUPPORTED or (mime and not (mime.startswith("audio/") or mime in {"application/ogg","application/octet-stream"})):
        await message.answer("❌ Unsupported audio type. Send MP3, WAV, M4A, OGG or FLAC."); return
    if obj.file_size and obj.file_size > settings.max_audio_mb*1024*1024:
        await message.answer(f"❌ Audio is too large. Maximum configured size: {settings.max_audio_mb} MB."); return
    suffix=ext or ".bin"
    tmp=Path(tempfile.mkstemp(prefix="music-video-upload-",suffix=suffix)[1])
    try:
        await bot.download(obj, destination=tmp)
        project=await project_service.create_from_audio(message.from_user.id,tmp,name)
        status=await message.answer("✅ Audio received\n\n🔍 Analyzing track...")
        try:
            analysis=await storyboard_service.analyze_project(project.id)
        except Exception as exc:
            await project_service.repo.update_project(project.id,status="failed",error=str(exc))
            await status.edit_text(f"❌ Audio analysis failed.\n\n{str(exc)[:900]}")
            await state.clear(); return
        await state.update_data(project_id=project.id)
        mins=int(analysis.duration//60); secs=int(round(analysis.duration%60))
        bpm=f"{analysis.bpm:.0f}" if analysis.bpm else "unknown"
        await status.edit_text(
            f"✅ Audio received\n\nDuration: {mins:02d}:{secs:02d}\nFormat: {(analysis.format_name or ext.lstrip('.')).upper()}\nBPM: {bpm}\nGenre: {analysis.genre}\n\n🎞 Scene duration",
            reply_markup=scene_duration(project.id),
        )
    finally:
        tmp.unlink(missing_ok=True)

@router.message(CreateVideo.waiting_audio)
async def not_audio(message: Message):
    await message.answer("Send an audio file: MP3, WAV, M4A, OGG or FLAC.")
