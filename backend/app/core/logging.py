import json
import logging
import sys
from typing import Any

# Never written to logs, wherever they appear (ADR 0009 and the location rule in the architecture).
SCRUBBED_KEYS = {
    "lat",
    "lon",
    "latitude",
    "longitude",
    "accuracy",
    "code",
    "token",
    "password",
    "secret",
    "authorization",
    "cookie",
}


def scrub(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: ("[removido]" if k.lower() in SCRUBBED_KEYS else scrub(v)) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [scrub(v) for v in value]
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra = getattr(record, "data", None)
        if extra:
            entry["data"] = scrub(extra)
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False, default=str)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
