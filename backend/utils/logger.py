"""
ACAD Assistant - Centralized Logging & Execution Trace System.
Adheres strictly to the Universal Development Standards in AGENTS.MD:
- logs/acad_assistant.log: Standard operational text log.
- logs/execution_traces.jsonl: Structured JSON Lines audit log with traceId, level, event, component, and meta.
"""

import os
import sys
import json
import uuid
import time
import tempfile
import threading
from datetime import datetime
from typing import Dict, Any, Optional

MAX_LOG_BYTES = 5 * 1024 * 1024
MAX_LOG_BACKUPS = 5


def is_serverless_readonly() -> bool:
    """Detects serverless / read-only filesystem runtimes (Vercel, AWS Lambda, explicit flag)."""
    return bool(
        os.environ.get("VERCEL")
        or os.environ.get("VERCEL_ENV")
        or os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
        or (os.environ.get("ACAD_READONLY_FS", "").strip().lower() in ("1", "true", "yes"))
    )


# Locate root directory and configure dual-mode (disk vs stdout serverless) logging
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))
_DEFAULT_LOGS_DIR = os.path.join(PROJECT_ROOT, "logs")

_DISK_LOGGING_ENABLED = False
_STDOUT_LOGGING_ENABLED = is_serverless_readonly()

if _STDOUT_LOGGING_ENABLED:
    LOGS_DIR = os.path.join(tempfile.gettempdir(), "acad_logs")
else:
    LOGS_DIR = _DEFAULT_LOGS_DIR
    try:
        os.makedirs(LOGS_DIR, exist_ok=True)
        _DISK_LOGGING_ENABLED = True
    except OSError:
        _DISK_LOGGING_ENABLED = False
        _STDOUT_LOGGING_ENABLED = True
        LOGS_DIR = os.path.join(tempfile.gettempdir(), "acad_logs")

TEXT_LOG_PATH = os.path.join(LOGS_DIR, "acad_assistant.log")
JSONL_LOG_PATH = os.path.join(LOGS_DIR, "execution_traces.jsonl")

_log_lock = threading.Lock()


def get_logger_status() -> Dict[str, Any]:
    """Returns current logging mode metadata for diagnostics."""
    return {
        "mode": "stdout" if _STDOUT_LOGGING_ENABLED and not _DISK_LOGGING_ENABLED else "disk",
        "serverless_readonly": is_serverless_readonly(),
        "disk_enabled": _DISK_LOGGING_ENABLED,
        "stdout_enabled": _STDOUT_LOGGING_ENABLED,
    }


def _rotate_if_needed(path: str) -> None:
    """Rotates log file when exceeding MAX_LOG_BYTES up to MAX_LOG_BACKUPS archives."""
    try:
        if not os.path.exists(path) or os.path.getsize(path) < MAX_LOG_BYTES:
            return
        for idx in range(MAX_LOG_BACKUPS, 0, -1):
            src = f"{path}.{idx - 1}" if idx > 1 else path
            dst = f"{path}.{idx}"
            if os.path.exists(src):
                if os.path.exists(dst):
                    os.remove(dst)
                os.replace(src, dst)
    except OSError:
        pass


def generate_trace_id(prefix: str = "acad") -> str:
    """Generates a unique deterministic-length trace identifier."""
    return f"{prefix}_{int(time.time())}_{uuid.uuid4().hex[:6]}"


def log_event(
    level: str,
    component: str,
    event: str,
    message: str,
    meta: Optional[Dict[str, Any]] = None,
    trace_id: Optional[str] = None
) -> str:
    """
    Logs an event synchronously to both acad_assistant.log and execution_traces.jsonl.
    Returns the trace_id associated with this record.
    """
    tid = trace_id or generate_trace_id()
    now_dt = datetime.now()
    iso_timestamp = now_dt.isoformat()
    human_timestamp = now_dt.strftime("%Y-%m-%d %H:%M:%S")

    clean_level = level.upper()
    meta_dict = meta or {}

    # 1. Text Log Record
    text_line = f"[{human_timestamp}] [{clean_level}] [{component.upper()}] [{tid}] {event}: {message}"
    if meta_dict:
        try:
            meta_str = json.dumps(meta_dict, ensure_ascii=False)
            text_line += f" | META: {meta_str}"
        except Exception:
            pass
    text_line += "\n"

    # 2. Structured JSONL Record
    json_record = {
        "timestamp": iso_timestamp,
        "level": clean_level,
        "traceId": tid,
        "event": event,
        "component": component,
        "message": message,
        "meta": meta_dict
    }
    jsonl_line = json.dumps(json_record, ensure_ascii=False) + "\n"

    # Thread-safe write to disk (local) and/or structured stdout (serverless read-only)
    global _DISK_LOGGING_ENABLED, _STDOUT_LOGGING_ENABLED
    with _log_lock:
        if _STDOUT_LOGGING_ENABLED:
            try:
                sys.stdout.write(jsonl_line)
                sys.stdout.flush()
            except Exception:
                pass

        if _DISK_LOGGING_ENABLED:
            try:
                _rotate_if_needed(TEXT_LOG_PATH)
                with open(TEXT_LOG_PATH, "a", encoding="utf-8") as f_text:
                    f_text.write(text_line)
                _rotate_if_needed(JSONL_LOG_PATH)
                with open(JSONL_LOG_PATH, "a", encoding="utf-8") as f_jsonl:
                    f_jsonl.write(jsonl_line)
            except OSError:
                # Degrade gracefully to stdout if disk becomes read-only at runtime
                _DISK_LOGGING_ENABLED = False
                _STDOUT_LOGGING_ENABLED = True
                try:
                    sys.stdout.write(jsonl_line)
                    sys.stdout.flush()
                except Exception:
                    pass
            except Exception as e:
                print(f"[LOGGER ERROR] Failed writing log: {e}")

    return tid


def info(component: str, event: str, message: str, meta: Optional[Dict[str, Any]] = None, trace_id: Optional[str] = None) -> str:
    return log_event("INFO", component, event, message, meta, trace_id)


def warning(component: str, event: str, message: str, meta: Optional[Dict[str, Any]] = None, trace_id: Optional[str] = None) -> str:
    return log_event("WARN", component, event, message, meta, trace_id)


def error(component: str, event: str, message: str, meta: Optional[Dict[str, Any]] = None, trace_id: Optional[str] = None) -> str:
    return log_event("ERROR", component, event, message, meta, trace_id)


def debug(component: str, event: str, message: str, meta: Optional[Dict[str, Any]] = None, trace_id: Optional[str] = None) -> str:
    return log_event("DEBUG", component, event, message, meta, trace_id)

