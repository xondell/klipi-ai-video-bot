from app.config.settings import Settings

def test_settings_defaults(tmp_path):
    s=Settings(_env_file=None,DATA_DIR=tmp_path,DATABASE_URL=f"sqlite+aiosqlite:///{tmp_path}/app.db")
    assert s.default_reasoning_model=="gemini-3.7-flash"
    assert s.default_video_model=="gemini-omni-flash-preview"
    assert s.default_image_model=="gemini-3.1-flash-image"
    assert s.max_parallel_video_generations==2
