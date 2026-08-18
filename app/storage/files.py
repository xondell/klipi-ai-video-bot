from __future__ import annotations
import json, re, shutil
from pathlib import Path
from uuid import UUID
from pydantic import BaseModel

_ALLOWED_AUDIO_EXT = {".mp3", ".wav", ".m4a", ".ogg", ".flac"}
_SAFE = re.compile(r"[^A-Za-z0-9._-]+")

class ProjectStorage:
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir).resolve()
        self.projects_dir = self.data_dir / "projects"
        self.projects_dir.mkdir(parents=True, exist_ok=True)

    def project_dir(self, project_id: str) -> Path:
        UUID(project_id)
        p = (self.projects_dir / project_id).resolve()
        if self.projects_dir not in p.parents:
            raise ValueError("Unsafe project path")
        return p

    def init_project(self, project_id: str) -> Path:
        root = self.project_dir(project_id)
        for rel in ["source", "analysis", "storyboard", "references", "scenes/raw", "scenes/normalized", "output"]:
            (root / rel).mkdir(parents=True, exist_ok=True)
        return root

    @staticmethod
    def safe_filename(name: str) -> str:
        clean = _SAFE.sub("_", Path(name).name).strip("._")
        return clean[:180] or "audio.bin"

    def save_audio_copy(self, project_id: str, src: Path, original_name: str) -> Path:
        ext = Path(original_name).suffix.lower()
        if ext not in _ALLOWED_AUDIO_EXT:
            raise ValueError(f"Unsupported audio extension: {ext}")
        dst = self.project_dir(project_id) / "source" / f"audio_original{ext}"
        shutil.copy2(src, dst)
        return dst

    def write_json(self, project_id: str, rel: str, value: BaseModel | dict | list) -> Path:
        path = self.project_dir(project_id) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = value.model_dump(mode="json") if isinstance(value, BaseModel) else value
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def read_json(self, project_id: str, rel: str) -> dict | list:
        path = self.project_dir(project_id) / rel
        return json.loads(path.read_text(encoding="utf-8"))
