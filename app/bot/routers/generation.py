from __future__ import annotations
from pathlib import Path
from uuid import uuid4
from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, FSInputFile
from app.bot.keyboards.inline import storyboard_actions, confirm_generation, completed, scene_list, scene_actions, video_model
from app.bot.states import CreateVideo
from app.config.models import VIDEO_MODELS, LOCAL_WAN_MODEL, LOCAL_WAN_I2V_MODEL
from app.db.models import GenerationJob
from app.domain.schemas import Storyboard, VideoConcept, VideoGenerationSettings
from app.jobs.queue import GenerationTask
from app.services.cost_service import CostEstimator

router=Router(name="generation")

def _fmt(sec: float)->str:
    s=int(round(sec)); return f"{s//60:02d}:{s%60:02d}"

def _model_label(model: str)->str:
    return next((v["label"] for v in VIDEO_MODELS.values() if v["id"]==model),model)

async def send_storyboard(message: Message, project_id: str, repo):
    p=await repo.get_project(project_id)
    if not p or not p.storyboard: await message.answer("Storyboard is not ready."); return
    sb=Storyboard.model_validate(p.storyboard); concept=VideoConcept.model_validate(p.concept); s=VideoGenerationSettings.model_validate(p.settings)
    est=CostEstimator().estimate_scenes(s.video_model,[x.target_duration for x in sb.scenes],s.generation_mode)
    local=s.video_model in {LOCAL_WAN_MODEL,LOCAL_WAN_I2V_MODEL}
    cost_line=(f"Video API cost: ${est.usd:.2f}\nGeneration: Local RTX 3060\nLocal generation: 480p + resize to {s.resolution}" if local else f"Approximate video API cost: ~${est.usd:.2f}")
    head=(f"🎬 MUSIC VIDEO READY\n\nTrack: {p.audio_filename}\nDuration: {_fmt(p.audio_duration or 0)}\n"
          f"BPM: {(p.analysis or {}).get('bpm') or 'unknown'}\n\nStyle: {s.custom_style or s.style}\nFormat: {s.aspect_ratio}\n"
          f"Generation: {s.generation_mode.replace('_',' ').title()}\nModel: {_model_label(s.video_model)}\nScenes: {len(sb.scenes)}\n\n"
          f"Concept:\n{concept.one_sentence_concept}\n\nEstimated generated video duration: {est.generated_seconds:.1f} sec\n{cost_line}")
    await message.answer(head)
    chunks=[]; cur=""
    for sc in sb.scenes:
        line=f"{sc.id:02d} • {_fmt(sc.start_time)}–{_fmt(sc.end_time)}\n{sc.description}\n\n"
        if len(cur)+len(line)>3600: chunks.append(cur); cur=""
        cur+=line
    if cur: chunks.append(cur)
    for i,ch in enumerate(chunks):
        await message.answer(ch,reply_markup=storyboard_actions(project_id) if i==len(chunks)-1 else None)
    if not chunks: await message.answer("No scenes.",reply_markup=storyboard_actions(project_id))

@router.callback_query(F.data.startswith("storyboard:show:"))
async def storyboard_show(query: CallbackQuery, repo):
    await query.answer(); await send_storyboard(query.message,query.data.rsplit(":",1)[1],repo)

@router.callback_query(F.data.startswith("storyboard:new:"))
async def storyboard_new(query: CallbackQuery, storyboard_service):
    pid=query.data.rsplit(":",1)[1]; await query.answer(); m=await query.message.answer("🔄 Creating a new storyboard...")
    async def progress_cb(text: str):
        try: await m.edit_text(text)
        except Exception: pass
    try:
        await storyboard_service.create_storyboard(pid,regenerate=True,progress_cb=progress_cb); await m.delete(); await send_storyboard(query.message,pid,storyboard_service.repo)
    except Exception as exc: await m.edit_text(f"❌ Could not create storyboard. Audio analysis is preserved.\n\n{str(exc)[:700]}")

@router.callback_query(F.data.startswith("concept:edit:"))
async def concept_edit(query: CallbackQuery, state: FSMContext):
    pid=query.data.rsplit(":",1)[1]; await query.answer(); await state.set_state(CreateVideo.edit_concept); await state.update_data(project_id=pid)
    await query.message.answer("Describe what you want changed in the concept. I will regenerate the concept, Visual Bible and storyboard around your feedback.")

@router.message(CreateVideo.edit_concept)
async def concept_feedback(message: Message, state: FSMContext, project_service, storyboard_service):
    data=await state.get_data(); pid=data.get("project_id")
    if not pid: await state.clear(); return
    # Treat feedback as a project-specific visual direction; reasoning then rebuilds all dependent artifacts.
    p=await project_service.repo.get_project(pid); s=VideoGenerationSettings.model_validate(p.settings or {})
    base=s.custom_style or s.style
    refined=await storyboard_service.reasoning.professionalize_style(f"Existing direction: {base}. Requested concept changes: {message.text or ''}")
    await project_service.update_settings(pid,style="custom",custom_style=refined)
    m=await message.answer("🧠 Rebuilding concept and storyboard...")
    async def progress_cb(text: str):
        try: await m.edit_text(text)
        except Exception: pass
    try:
        await storyboard_service.create_storyboard(pid,regenerate=True,progress_cb=progress_cb); await m.delete(); await send_storyboard(message,pid,project_service.repo)
    except Exception as exc: await m.edit_text(f"❌ Could not rebuild storyboard. Audio analysis is preserved.\n\n{str(exc)[:700]}")
    await state.clear()

@router.callback_query(F.data.startswith("generate:prepare:"))
async def prepare(query: CallbackQuery, repo):
    pid=query.data.rsplit(":",1)[1]; p=await repo.get_project(pid); await query.answer()
    if not p: return
    s=VideoGenerationSettings.model_validate(p.settings); sb=Storyboard.model_validate(p.storyboard or {"scenes":[]}); e=CostEstimator().estimate_scenes(s.video_model,[x.target_duration for x in sb.scenes],s.generation_mode)
    local=s.video_model in {LOCAL_WAN_MODEL,LOCAL_WAN_I2V_MODEL}
    cost=(f"Video API cost:\n${e.usd:.2f}\n\nGeneration:\nLocal RTX 3060" if local else f"Approximate cost:\n~${e.usd:.2f}\n\nPricing snapshot: {e.pricing_snapshot_date}")
    await query.message.answer(f"⚠️ Ready to generate\n\nModel:\n{_model_label(s.video_model)}\n\nAI video:\n{e.generated_seconds:.1f} sec\n\n{cost}\n\nGenerate now?",reply_markup=confirm_generation(pid))

async def _enqueue(message: Message, pid: str, repo, job_queue, action="generate", scene_id=None):
    p=await repo.get_project(pid)
    if not p: await message.answer("Project not found."); return
    jid=str(uuid4()); job=GenerationJob(id=jid,project_id=pid,status="queued",action=action,scene_id=scene_id,progress=0.0)
    await repo.create_job(job); progress=await message.answer("🎬 Creating your video\n\n✅ Audio analysis\n✅ Concept\n✅ Storyboard\n⏳ References\n\n🎞 Video generation\n░░░░░░░░░░ 0%")
    await job_queue.put(GenerationTask(jid,pid,p.telegram_user_id,action,scene_id,progress.message_id))
    await repo.update_project(pid,status="queued",error=None)

@router.callback_query(F.data.startswith("generate:confirm:"))
async def confirm(query: CallbackQuery, repo, job_queue):
    pid=query.data.rsplit(":",1)[1]; await query.answer("Queued"); await _enqueue(query.message,pid,repo,job_queue)

@router.callback_query(F.data.startswith("rebuild:"))
async def rebuild(query: CallbackQuery, repo, job_queue):
    pid=query.data.rsplit(":",1)[1]; await query.answer("Queued"); await _enqueue(query.message,pid,repo,job_queue)

@router.callback_query(F.data.startswith("get:"))
async def get_video(query: CallbackQuery, repo):
    pid=query.data.rsplit(":",1)[1]; p=await repo.get_project(pid); await query.answer()
    if not p or not p.output_path or not Path(p.output_path).exists(): await query.message.answer("Final video is not available yet."); return
    await query.message.answer_video(FSInputFile(p.output_path),caption="✅ Video complete",reply_markup=completed(pid),supports_streaming=True)

@router.callback_query(F.data.startswith("scenes:"))
async def scenes(query: CallbackQuery, repo):
    pid=query.data.rsplit(":",1)[1]; rows=await repo.list_scenes(pid); await query.answer()
    await query.message.answer("🎞 Scenes",reply_markup=scene_list(pid,[r.scene_id for r in rows]))

@router.callback_query(F.data.startswith("scene:show:"))
async def scene_show(query: CallbackQuery, repo):
    _,_,pid,sid=query.data.split(":",3); row=await repo.get_scene(pid,int(sid)); await query.answer()
    if not row: return
    await query.message.answer(f"Scene {int(sid):02d}\nStatus: {row.status}\n\nPrompt:\n{row.prompt[:3000]}",reply_markup=scene_actions(pid,int(sid)))

@router.callback_query(F.data.startswith("scene:preview:"))
async def scene_preview(query: CallbackQuery, repo):
    _,_,pid,sid=query.data.split(":",3); row=await repo.get_scene(pid,int(sid)); await query.answer()
    path=Path(row.normalized_path) if row and row.normalized_path else None
    if path and path.exists(): await query.message.answer_video(FSInputFile(path),caption=f"Scene {int(sid):02d}")
    else: await query.message.answer("This scene has no generated preview yet.")

@router.callback_query(F.data.startswith("scene:regen:"))
async def scene_regen(query: CallbackQuery, repo, job_queue):
    _,_,pid,sid=query.data.split(":",3); await query.answer("Queued"); await _enqueue(query.message,pid,repo,job_queue,"regenerate_scene",int(sid))

@router.callback_query(F.data.startswith("scene:edit:"))
async def scene_edit(query: CallbackQuery, state: FSMContext):
    _,_,pid,sid=query.data.split(":",3); await query.answer(); await state.set_state(CreateVideo.edit_scene_prompt); await state.update_data(project_id=pid,scene_id=int(sid)); await query.message.answer("Send the new English prompt for this scene.")

@router.message(CreateVideo.edit_scene_prompt)
async def scene_edit_text(message: Message, state: FSMContext, repo, storage):
    d=await state.get_data(); pid=d.get("project_id"); sid=d.get("scene_id")
    p=await repo.get_project(pid) if pid else None
    if not p or not p.storyboard or not sid: await state.clear(); return
    sb=Storyboard.model_validate(p.storyboard); scene=next((x for x in sb.scenes if x.id==sid),None)
    if not scene: await state.clear(); return
    scene.prompt=(message.text or scene.prompt).strip(); scene.status="pending"
    await repo.update_project(pid,storyboard=sb.model_dump(mode="json")); storage.write_json(pid,"storyboard/storyboard.json",sb)
    await repo.upsert_scene(pid,sid,scene.prompt,status="pending",raw_path=None,normalized_path=None,cache_key=None,error=None)
    await state.clear(); await message.answer(f"✅ Scene {sid:02d} prompt updated.",reply_markup=scene_actions(pid,sid))

@router.callback_query(F.data.startswith("scene:style:"))
async def scene_style(query: CallbackQuery, state: FSMContext):
    _,_,pid,sid=query.data.split(":",3); await query.answer(); await state.set_state(CreateVideo.edit_scene_style); await state.update_data(project_id=pid,scene_id=int(sid)); await query.message.answer("Describe the new visual style for this scene.")

@router.message(CreateVideo.edit_scene_style)
async def scene_style_text(message: Message, state: FSMContext, repo, storage, reasoning):
    d=await state.get_data(); pid=d.get("project_id"); sid=d.get("scene_id"); p=await repo.get_project(pid) if pid else None
    if not p or not p.storyboard or not sid: await state.clear(); return
    sb=Storyboard.model_validate(p.storyboard); scene=next((x for x in sb.scenes if x.id==sid),None)
    style=await reasoning.professionalize_style(message.text or "cinematic")
    scene.prompt=f"{scene.prompt}\nScene-specific visual direction: {style}"; scene.status="pending"
    await repo.update_project(pid,storyboard=sb.model_dump(mode="json")); storage.write_json(pid,"storyboard/storyboard.json",sb)
    await repo.upsert_scene(pid,sid,scene.prompt,status="pending",raw_path=None,normalized_path=None,cache_key=None,error=None)
    await state.clear(); await message.answer(f"✅ Scene {sid:02d} style updated.",reply_markup=scene_actions(pid,sid))

@router.callback_query(F.data.startswith("local:retry:"))
async def retry_local(query: CallbackQuery, repo, job_queue):
    pid=query.data.rsplit(":",1)[1]; await query.answer("Queued locally"); await _enqueue(query.message,pid,repo,job_queue)

@router.callback_query(F.data.startswith("local:cloud:"))
async def choose_cloud(query: CallbackQuery):
    pid=query.data.rsplit(":",1)[1]; await query.answer()
    await query.message.answer("☁️ Choose a cloud video model. No paid model will be selected automatically.",reply_markup=video_model(pid,include_local=False))

@router.callback_query(F.data.startswith("project:cancel:"))
async def project_cancel(query: CallbackQuery, repo, generation_service):
    pid=query.data.rsplit(":",1)[1]; p=await repo.get_project(pid); await query.answer("Cancelled")
    if p and p.status != "completed":
        await repo.update_project(pid,status="cancelled",error=None)
        await generation_service.cancel_project(pid)
    await query.message.answer("Project cancelled. Any active local Wan process for this project was asked to stop.")
