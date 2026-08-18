from __future__ import annotations
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from app.bot.keyboards.inline import aspect_ratio, video_model, generation_mode, style_menu, scene_duration, STYLE_VALUES
from app.bot.states import CreateVideo
from app.config.models import VIDEO_MODELS, LOCAL_WAN_MODEL, LOCAL_WAN_I2V_MODEL

router=Router(name="settings")

@router.message(Command("settings"))
async def settings_cmd(message: Message, settings):
    await message.answer(f"⚙️ Defaults\n\nScene duration: Auto\nFormat: {settings.default_aspect_ratio}\nResolution: {settings.default_video_resolution}\nVideo model: {settings.default_video_model}\nGeneration: {settings.default_generation_mode}\nStyle: {settings.default_style}\nLocal Wan: {'enabled' if settings.local_video_enabled else 'not configured'}")

@router.callback_query(F.data == "settings:global")
async def settings_global(query: CallbackQuery, settings):
    await query.answer(); await query.message.answer(f"⚙️ Defaults\n\nFormat: {settings.default_aspect_ratio}\nResolution: {settings.default_video_resolution}\nModel: {settings.default_video_model}\nMode: {settings.default_generation_mode}\nStyle: {settings.default_style}\nLocal Wan: {'enabled' if settings.local_video_enabled else 'not configured'}\n\nPer-project settings are selected when a new clip is created.")

@router.callback_query(F.data.startswith("cfg:scene:"))
async def cfg_scene(query: CallbackQuery, project_service):
    _,_,pid,val=query.data.split(":",3); value="auto" if val=="auto" else float(val)
    await project_service.update_settings(pid,scene_duration=value); await query.answer()
    await query.message.edit_text("📐 Format",reply_markup=aspect_ratio(pid))

@router.callback_query(F.data.startswith("cfg:aspect:"))
async def cfg_aspect(query: CallbackQuery, project_service, settings):
    _,_,pid,val=query.data.split(":",3)
    await project_service.update_settings(pid,aspect_ratio=val); await query.answer()
    local_status = "🖥 Local Wan 2.1 — FREE\nRuns on your RTX 3060. No video API cost. Slower than cloud generation.\n\n" if settings.local_video_enabled else "🖥 Local Wan 2.1 — FREE (run setup_local_ai.sh first)\n\n"
    await query.message.edit_text("🤖 Video model\n\n"+local_status+"⚡ Gemini Omni Flash — Recommended\n💸 Veo 3.1 Lite — lower generation cost\n🚀 Veo 3.1 Fast — fast/high-quality Veo\n🎬 Veo 3.1 Quality — maximum Veo quality",reply_markup=video_model(pid,include_i2v=settings.local_wan_i2v_enabled))

@router.callback_query(F.data.startswith("cfg:model:"))
async def cfg_model(query: CallbackQuery, project_service, settings):
    _,_,pid,key=query.data.split(":",3)
    if key not in VIDEO_MODELS: await query.answer("Unknown model",show_alert=True); return
    model_id=VIDEO_MODELS[key]["id"]
    if model_id in {LOCAL_WAN_MODEL,LOCAL_WAN_I2V_MODEL} and not settings.local_video_enabled:
        await query.answer("Local Wan is not installed yet. Run ./setup_local_ai.sh",show_alert=True); return
    if model_id==LOCAL_WAN_I2V_MODEL and not settings.local_wan_i2v_enabled:
        await query.answer("Optional Local Image→Video model is not installed.",show_alert=True); return
    await project_service.update_settings(pid,video_model=model_id); await query.answer()
    if model_id in {LOCAL_WAN_MODEL,LOCAL_WAN_I2V_MODEL}:
        text="🎚 Generation mode\n\n🖥 Local Economy — recommended for RTX 3060 6 GB; about 15–25 key Wan generations + local FFmpeg remixes\n🆓 Local Free — most scenes use local Wan; all video generation stays on your computer\n🎬 Full Local AI — every scene is generated locally; very slow\n\nLocal generation uses your computer.\nVideo API cost: $0.00\nOutput: 720p (local generation 480p + resize)"
        markup=generation_mode(pid,local=True)
    else:
        text="🎚 Generation mode\n\n💸 Economy — AI video for key scenes, animated AI images elsewhere\n⚡ Standard — most of the timeline is AI video\n🎬 Full AI — the entire timeline uses generated video"
        markup=generation_mode(pid)
    await query.message.edit_text(text,reply_markup=markup)

@router.callback_query(F.data.startswith("cfg:mode:"))
async def cfg_mode(query: CallbackQuery, project_service):
    _,_,pid,val=query.data.split(":",3)
    await project_service.update_settings(pid,generation_mode=val); await query.answer()
    await query.message.edit_text("🎨 Visual style",reply_markup=style_menu(pid))

async def _finish_style(message, pid: str, project_service, storyboard_service, state: FSMContext, style: str, custom: str|None=None):
    await project_service.update_settings(pid,style=style,custom_style=custom)
    progress=await message.answer("🧠 Building concept…")

    async def progress_cb(text: str):
        try:
            await progress.edit_text(text)
        except Exception:
            pass

    try:
        await storyboard_service.create_storyboard(pid,regenerate=False,progress_cb=progress_cb)
        from app.bot.routers.generation import send_storyboard
        await progress.delete(); await send_storyboard(message,pid,project_service.repo)
    except Exception as exc:
        await project_service.repo.update_project(pid,status="analyzed",error=str(exc))
        await progress.edit_text(
            "❌ Storyboard could not be created. The audio analysis was preserved, so you can retry without uploading the track again.\n\n"
            + str(exc)[:700]
        )
    await state.clear()

@router.callback_query(F.data.startswith("cfg:style:"))
async def cfg_style(query: CallbackQuery, state: FSMContext, project_service, storyboard_service):
    _,_,pid,val=query.data.split(":",3); await query.answer()
    val=STYLE_VALUES.get(val,val)
    if val=="custom":
        await state.set_state(CreateVideo.custom_style); await state.update_data(project_id=pid)
        await query.message.answer("Describe the desired visual style."); return
    await _finish_style(query.message,pid,project_service,storyboard_service,state,val)

@router.message(CreateVideo.custom_style)
async def custom_style(message: Message, state: FSMContext, project_service, storyboard_service):
    data=await state.get_data(); pid=data.get("project_id")
    if not pid: await state.clear(); return
    try:
        professional=await storyboard_service.reasoning.professionalize_style(message.text or "cinematic")
    except Exception:
        professional=message.text or "cinematic"
    await _finish_style(message,pid,project_service,storyboard_service,state,"custom",professional)

@router.callback_query(F.data.startswith("settings:project:"))
async def project_settings(query: CallbackQuery):
    pid=query.data.rsplit(":",1)[1]; await query.answer(); await query.message.answer("🎞 Scene duration",reply_markup=scene_duration(pid))
