"""Reason-aware platform health and cooldown tests."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import health


class PlatformHealthTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.path = Path(self.temp_dir.name) / "platform_health.json"
        self.path.write_text("{}", encoding="utf-8")
        self.path_patcher = patch.object(health, "P", self.path)
        self.path_patcher.start()
        self.addCleanup(self.path_patcher.stop)

    def test_confirmed_block_is_skipped_immediately(self):
        health.record_blocked("klook", "HTTP 403", status_code=403)
        self.assertTrue(health.should_skip("klook"))
        state = health.inspect("klook")
        self.assertEqual(state["state"], "blocked")
        self.assertEqual(state["http_status"], 403)

    def test_accessible_page_clears_block_cooldown(self):
        health.record_blocked("booking", "challenge")
        health.record_accessible("booking", "hotel_detail_loaded")
        self.assertFalse(health.should_skip("booking"))
        self.assertEqual(health.inspect("booking")["state"], "accessible")

    def test_transient_error_does_not_disable_platform(self):
        health.record_error("trip", "timeout")
        self.assertFalse(health.should_skip("trip"))
        self.assertEqual(health.inspect("trip")["last_status"], "error")

    def test_legacy_cooldown_is_respected_until_rechecked(self):
        import time
        self.path.write_text(
            '{"tripadvisor":{"fails":3,"last":' + str(time.time()) + '}}',
            encoding="utf-8",
        )
        self.assertTrue(health.should_skip("tripadvisor"))
        health.record_accessible("tripadvisor", "manual_diagnostic")
        self.assertFalse(health.should_skip("tripadvisor"))


if __name__ == "__main__":
    unittest.main()
