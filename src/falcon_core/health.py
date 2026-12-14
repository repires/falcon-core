"""Minimal /health helper exposing deployed commit SHA.

Services can mount ``health_app`` (WSGI, stdlib only) or call
``health_status()`` directly. ``get_git_sha()`` prefers env
``FALCON_GIT_SHA``/``GIT_SHA`` (set at deploy time), falls back to
``git rev-parse HEAD``, else ``"unknown"``.
"""

import json
import os
import subprocess
from functools import lru_cache


@lru_cache(maxsize=1)
def get_git_sha() -> str:
    for key in ("FALCON_GIT_SHA", "GIT_SHA"):
        val = os.environ.get(key, "").strip()
        if val:
            return val
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        sha = out.stdout.strip()
        if out.returncode == 0 and sha:
            return sha
    except Exception:
        pass
    return "unknown"


def health_status() -> dict:
    return {"status": "ok", "git_sha": get_git_sha()}


def health_app(environ, start_response):
    path = environ.get("PATH_INFO", "")
    if path != "/health":
        start_response("404 Not Found", [("Content-Type", "application/json")])
        return [b'{"error":"not found"}']
    body = json.dumps(health_status()).encode()
    start_response("200 OK", [("Content-Type", "application/json")])
    return [body]
