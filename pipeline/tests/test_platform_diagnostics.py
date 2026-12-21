"""Platform discovery and access-block classification tests."""
import unittest
from unittest.mock import patch

import sources


class FakeResponse:
    def __init__(self, status):
        self.status = status


class FakePage:
    def __init__(self, status=200, title="Hotel", body="Hotel in Seoul"):
        self.status = status
        self._title = title
        self._body = body

    def goto(self, url, wait_until=None):
        return FakeResponse(self.status)

    def wait_for_timeout(self, _):
        pass

    def title(self):
        return self._title

    def inner_text(self, selector, timeout=None):
        return self._body


class PlatformDiagnosticTests(unittest.TestCase):
    def test_search_challenge_is_detected_even_without_result_links(self):
        page = FakePage(title="Access denied", body="Please try again later")
        with (
            patch.object(sources, "web_search", return_value=[]),
            patch.object(sources, "looks_blocked", return_value=True),
        ):
            with self.assertRaises(sources.DiscoveryBlockedError):
                sources.candidates(page, "klook", ["Shilla Stay Gangnam"])

    def test_target_http_403_is_a_platform_block(self):
        page = FakePage(status=403, title="Forbidden", body="Request blocked")
        candidate = {"url": "https://klook.com/hotels/detail/example"}
        with patch.object(sources, "looks_blocked", return_value=False):
            with self.assertRaises(sources.PlatformBlockedError):
                sources.verify_candidates(
                    page, [candidate], "Shilla Stay Gangnam",
                    city_words=["Seoul"],
                )
        self.assertTrue(candidate["verification"]["blocked"])
        self.assertEqual(candidate["verification"]["http_status"], 403)

    def test_target_http_503_is_transient_not_a_block(self):
        page = FakePage(status=503, title="Service unavailable", body="Please retry")
        candidate = {"url": "https://klook.com/hotels/detail/example"}
        with patch.object(sources, "looks_blocked", return_value=False):
            result = sources.verify_candidates(
                page, [candidate], "Shilla Stay Gangnam",
                city_words=["Seoul"],
            )
        self.assertIsNone(result)
        self.assertEqual(
            candidate["verification"],
            {"error": "http_server_error", "http_status": 503},
        )

    def test_name_and_city_still_both_required(self):
        page = FakePage(status=200, title="Shilla Stay Gangnam", body="Shilla Stay Gangnam Busan")
        candidate = {
            "url": "https://example.com/hotel",
            "score": 1.0,
        }
        with patch.object(sources, "looks_blocked", return_value=False):
            result = sources.verify_candidates(
                page, [candidate], "Shilla Stay Gangnam",
                city_words=["Seoul"],
            )
        self.assertIsNone(result)
        self.assertTrue(candidate["verification"]["name_match"])
        self.assertFalse(candidate["verification"]["city_match"])


if __name__ == "__main__":
    unittest.main()
