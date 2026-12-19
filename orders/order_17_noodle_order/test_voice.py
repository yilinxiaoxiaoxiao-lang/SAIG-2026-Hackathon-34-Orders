"""Offline regression tests for customer speech. No live orders or provider calls."""
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import app


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app.app)
        self.addCleanup(self.client.close)
        cache = patch.object(app, "voice_cache", app.OrderedDict())
        cache.start()
        self.addCleanup(cache.stop)

    def post(self, text):
        return self.client.post("/api/voice/speak", json={"text": text})

    @patch.object(app, "synthesize")
    def test_rejected_before_synthesis(self, synthesize):
        for text in ("", "   ", "养 生", "第 一", "面" * 241):
            self.assertEqual(self.post(text).status_code, 422)
        synthesize.assert_not_called()

    @patch.object(app, "synthesize", return_value=b"test audio")
    def test_cached_audio(self, synthesize):
        text = "面" * 240
        for _ in range(2):
            response = self.post(text)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["content-type"], "audio/wav")
            self.assertEqual(response.content, synthesize.return_value)
        synthesize.assert_called_once_with(text)

    @patch.object(app, "synthesize", side_effect=[TimeoutError(), b"retry"])
    def test_failure_is_not_cached(self, synthesize):
        self.assertEqual(self.post("芝麻热干面").status_code, 503)
        self.assertEqual(self.post("芝麻热干面").content, b"retry")


if __name__ == "__main__":
    unittest.main()
