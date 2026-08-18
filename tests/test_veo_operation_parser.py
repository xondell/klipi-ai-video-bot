from types import SimpleNamespace
from app.video.providers.veo import parse_veo_video

def test_veo_operation_parser():
    v=SimpleNamespace(name="v")
    op=SimpleNamespace(response=SimpleNamespace(generated_videos=[SimpleNamespace(video=v)]))
    assert parse_veo_video(op) is v
