GEMINI_REASONING_MODEL = "gemini-3.7-flash"
GEMINI_THINKING_LEVEL = "medium"
VIDEO_MODEL_DEFAULT = "gemini-omni-flash-preview"
IMAGE_MODEL = "gemini-3.1-flash-image"
LOCAL_WAN_MODEL = "wan21_t2v_1_3b"
LOCAL_WAN_I2V_MODEL = "wan21_fun_inp_1_3b"

VIDEO_MODELS = {
    "local_wan": {"id": LOCAL_WAN_MODEL, "label": "🖥 Local Wan 2.1 — FREE"},
    "local_wan_i2v": {"id": LOCAL_WAN_I2V_MODEL, "label": "🖼 Local Wan Image → Video"},
    "omni": {"id": "gemini-omni-flash-preview", "label": "⚡ Gemini Omni Flash"},
    "veo_lite": {"id": "veo-3.1-lite-generate-preview", "label": "💸 Veo 3.1 Lite"},
    "veo_fast": {"id": "veo-3.1-fast-generate-preview", "label": "🚀 Veo 3.1 Fast"},
    "veo_quality": {"id": "veo-3.1-generate-preview", "label": "🎬 Veo 3.1 Quality"},
}

DEFAULT_REASONING_MODEL = GEMINI_REASONING_MODEL
DEFAULT_VIDEO_MODEL = VIDEO_MODEL_DEFAULT
DEFAULT_IMAGE_MODEL = IMAGE_MODEL
DEFAULT_ASPECT_RATIO = "16:9"
DEFAULT_VIDEO_RESOLUTION = "720p"
DEFAULT_SCENE_MODE = "auto"
DEFAULT_GENERATION_MODE = "standard"
DEFAULT_STYLE = "cinematic"
