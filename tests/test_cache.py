from pathlib import Path
from app.storage.cache import SceneCache

def test_cache_roundtrip(tmp_path):
    c=SceneCache(tmp_path)
    key=c.key(provider="veo",model="m",prompt="p",reference_hashes=[],aspect_ratio="16:9",duration=4,resolution="720p")
    src=tmp_path/"a.mp4"; src.write_bytes(b"video")
    c.put(key,src); dst=tmp_path/"nested"/"b.mp4"
    assert c.get(key,dst) and dst.read_bytes()==b"video"
