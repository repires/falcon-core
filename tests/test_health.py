"""Tests for falcon_core.health git_sha exposure."""

import json
import os
import unittest
from unittest.mock import patch

from falcon_core.health import get_git_sha, health_app, health_status


class TestHealth(unittest.TestCase):
    def test_env_sha_wins(self):
        get_git_sha.cache_clear()
        with patch.dict(os.environ, {"FALCON_GIT_SHA": "abc123"}):
            self.assertEqual(get_git_sha(), "abc123")
        get_git_sha.cache_clear()

    def test_health_status_shape(self):
        get_git_sha.cache_clear()
        with patch.dict(os.environ, {"FALCON_GIT_SHA": "deadbeef"}):
            status = health_status()
        self.assertEqual(status["status"], "ok")
        self.assertEqual(status["git_sha"], "deadbeef")
        get_git_sha.cache_clear()

    def test_health_app_returns_sha(self):
        get_git_sha.cache_clear()
        captured = {}

        def start_response(status, headers):
            captured["status"] = status
            captured["headers"] = headers

        with patch.dict(os.environ, {"FALCON_GIT_SHA": "cafebabe"}):
            body = b"".join(
                health_app({"PATH_INFO": "/health"}, start_response)
            )
        self.assertEqual(captured["status"], "200 OK")
        payload = json.loads(body)
        self.assertEqual(payload["git_sha"], "cafebabe")
        get_git_sha.cache_clear()

    def test_health_app_404(self):
        captured = {}

        def start_response(status, headers):
            captured["status"] = status

        body = b"".join(health_app({"PATH_INFO": "/nope"}, start_response))
        self.assertEqual(captured["status"], "404 Not Found")
        self.assertIn(b"not found", body)


if __name__ == "__main__":
    unittest.main()
