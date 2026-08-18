import json, logging, sys
from datetime import datetime, timezone

_RESERVED = set(logging.LogRecord(None,0,"",0,"",(),None).__dict__)
class JsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {"timestamp": datetime.now(timezone.utc).isoformat(), "level": record.levelname, "message": record.getMessage()}
        for key in ("user_id","project_id","job_id","scene_id","provider","model","duration","status","error"):
            if hasattr(record,key): payload[key] = getattr(record,key)
        if record.exc_info: payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)

def setup_logging(level="INFO"):
    handler = logging.StreamHandler(sys.stdout); handler.setFormatter(JsonFormatter())
    root = logging.getLogger(); root.handlers[:] = [handler]; root.setLevel(level)
