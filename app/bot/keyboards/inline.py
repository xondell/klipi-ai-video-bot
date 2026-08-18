from __future__ import annotations
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from app.config.models import VIDEO_MODELS

STYLE_VALUES = {
    "cinematic":"cinematic", "scifi":"sci-fi", "cyberpunk":"cyberpunk", "anime":"anime",
    "vhs":"retro vhs", "dark":"dark", "dreamy":"dreamy", "surreal":"surreal", "nature":"nature",
    "photo":"photorealistic", "fashion":"fashion", "musicvideo":"modern music video", "film":"film",
    "psychedelic":"psychedelic", "custom":"custom",
}
STYLE_PRESETS = [
    ("🎥 Cinematic", "cinematic"), ("🌌 Sci-Fi", "scifi"),
    ("🌃 Cyberpunk", "cyberpunk"), ("🎨 Anime", "anime"),
    ("📼 Retro VHS", "vhs"), ("🖤 Dark", "dark"),
    ("☁️ Dreamy", "dreamy"), ("🧠 Surreal", "surreal"),
    ("🌿 Nature", "nature"), ("📸 Photorealistic", "photo"),
    ("🕶 Fashion", "fashion"), ("🎵 Modern Music Video", "musicvideo"),
    ("🎞 Film", "film"), ("🌀 Psychedelic", "psychedelic"), ("✨ Custom", "custom"),
]

def _rows(items, width=2):
    return [items[i:i+width] for i in range(0, len(items), width)]

def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎬 Create music video", callback_data="create:new")],
        [InlineKeyboardButton(text="📂 My projects", callback_data="projects:list"), InlineKeyboardButton(text="⚙️ Settings", callback_data="settings:global")],
        [InlineKeyboardButton(text="❓ Help", callback_data="help:show")],
    ])

def scene_duration(project_id: str):
    vals=[("🤖 Auto","auto"),("2 sec","2"),("3 sec","3"),("4 sec","4"),("5 sec","5"),("6 sec","6"),("8 sec","8"),("10 sec","10")]
    return InlineKeyboardMarkup(inline_keyboard=_rows([InlineKeyboardButton(text=t, callback_data=f"cfg:scene:{project_id}:{v}") for t,v in vals],2))

def aspect_ratio(project_id: str):
    vals=[("🖥 16:9 — YouTube","16:9"),("📱 9:16 — TikTok/Reels","9:16"),("⬜ 1:1 — Square","1:1"),("📸 4:5 — Instagram","4:5")]
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t,callback_data=f"cfg:aspect:{project_id}:{v}")] for t,v in vals])

def video_model(project_id: str, *, include_local: bool=True, include_i2v: bool=False):
    rows=[]
    if include_local:
        rows.append([InlineKeyboardButton(text="🖥 Local Wan 2.1 — FREE",callback_data=f"cfg:model:{project_id}:local_wan")])
        if include_i2v:
            rows.append([InlineKeyboardButton(text="🖼 Local Wan Image → Video",callback_data=f"cfg:model:{project_id}:local_wan_i2v")])
    labels={"omni":"⚡ Gemini Omni Flash — Recommended","veo_lite":"💸 Veo 3.1 Lite","veo_fast":"🚀 Veo 3.1 Fast","veo_quality":"🎬 Veo 3.1 Quality"}
    for key in ("omni","veo_lite","veo_fast","veo_quality"):
        rows.append([InlineKeyboardButton(text=labels[key],callback_data=f"cfg:model:{project_id}:{key}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def generation_mode(project_id: str, *, local: bool=False):
    if local:
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🖥 Local Economy",callback_data=f"cfg:mode:{project_id}:local_economy")],
            [InlineKeyboardButton(text="🆓 Local Free",callback_data=f"cfg:mode:{project_id}:local_free")],
            [InlineKeyboardButton(text="🎬 Full Local AI",callback_data=f"cfg:mode:{project_id}:full_ai")],
        ])
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💸 Economy",callback_data=f"cfg:mode:{project_id}:economy")],
        [InlineKeyboardButton(text="⚡ Standard",callback_data=f"cfg:mode:{project_id}:standard")],
        [InlineKeyboardButton(text="🎬 Full AI",callback_data=f"cfg:mode:{project_id}:full_ai")],
    ])

def style_menu(project_id: str):
    return InlineKeyboardMarkup(inline_keyboard=_rows([InlineKeyboardButton(text=t,callback_data=f"cfg:style:{project_id}:{v}") for t,v in STYLE_PRESETS],2))

def storyboard_actions(project_id: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Generate",callback_data=f"generate:prepare:{project_id}"), InlineKeyboardButton(text="🔄 New storyboard",callback_data=f"storyboard:new:{project_id}")],
        [InlineKeyboardButton(text="✏️ Edit concept",callback_data=f"concept:edit:{project_id}"), InlineKeyboardButton(text="⚙️ Settings",callback_data=f"settings:project:{project_id}")],
        [InlineKeyboardButton(text="❌ Cancel",callback_data=f"project:cancel:{project_id}")],
    ])

def confirm_generation(project_id: str):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ Generate",callback_data=f"generate:confirm:{project_id}"), InlineKeyboardButton(text="⬅️ Back",callback_data=f"storyboard:show:{project_id}")]])

def completed(project_id: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📤 Get video",callback_data=f"get:{project_id}"), InlineKeyboardButton(text="🎞 Scenes",callback_data=f"scenes:{project_id}")],
        [InlineKeyboardButton(text="🔄 Rebuild",callback_data=f"rebuild:{project_id}"), InlineKeyboardButton(text="📂 Projects",callback_data="projects:list")],
    ])

def scene_list(project_id: str, scene_ids: list[int]):
    buttons=[InlineKeyboardButton(text=f"Scene {i:02d}",callback_data=f"scene:show:{project_id}:{i}") for i in scene_ids]
    rows=_rows(buttons,3); rows.append([InlineKeyboardButton(text="⬅️ Project",callback_data=f"project:show:{project_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def scene_actions(project_id: str, scene_id: int):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="▶️ Preview",callback_data=f"scene:preview:{project_id}:{scene_id}"), InlineKeyboardButton(text="🔄 Regenerate",callback_data=f"scene:regen:{project_id}:{scene_id}")],
        [InlineKeyboardButton(text="✏️ Edit prompt",callback_data=f"scene:edit:{project_id}:{scene_id}"), InlineKeyboardButton(text="🎨 Change style",callback_data=f"scene:style:{project_id}:{scene_id}")],
        [InlineKeyboardButton(text="⬅️ Back",callback_data=f"scenes:{project_id}")],
    ])


def local_failure(project_id: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Retry Local",callback_data=f"local:retry:{project_id}")],
        [InlineKeyboardButton(text="☁️ Choose Cloud Model",callback_data=f"local:cloud:{project_id}")],
        [InlineKeyboardButton(text="❌ Cancel",callback_data=f"project:cancel:{project_id}")],
    ])
