from __future__ import annotations
import hashlib, json, shutil
from pathlib import Path

class SceneCache:
    def __init__(self, cache_dir: Path):
        self.root = Path(cache_dir) / "scenes"
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def key(*, provider: str, model: str, prompt: str, reference_hashes: list[str], aspect_ratio: str, duration: float, resolution: str, extras: dict | None = None) -> str:
        payload = {"provider":provider,"model":model,"prompt":prompt,"reference_hashes":reference_hashes,"aspect_ratio":aspect_ratio,"duration":duration,"resolution":resolution,"extras":extras or {}}
        raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
        return hashlib.sha256(raw).hexdigest()

    def get(self, key: str, destination: Path) -> bool:
        src = self.root / f"{key}.mp4"
        if not src.exists(): return False
        destination.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, destination); return True

    def put(self, key: str, source: Path, *, overwrite: bool = False) -> Path:
        dst = self.root / f"{key}.mp4"
        if overwrite or not dst.exists(): shutil.copy2(source, dst)
        return dst
