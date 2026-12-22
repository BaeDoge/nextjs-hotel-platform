"""Expedia affiliate redirects are resolved before the persistent Chrome visit."""
import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import collect
import sources


class FakeResponse:
    status = 200


class FakePage:
    def __init__(self, final_url):
        self.url = "about:blank"
        self.final_url = final_url
        self.visited = []

    def goto(self, url, wait_until=None, timeout=None):
        self.visited.append(url)
        self.url = self.final_url
        return FakeResponse()

    def wait_for_timeout(self, _):
        pass

    def wait_for_url(self, pattern, timeout=None):
        if not pattern.search(self.url):
            raise TimeoutError("final URL did not match")

    def content(self):
        return "<html><body>Shilla Stay Gangnam Yeoksam</body></html>"

    def inner_text(self, selector, timeout=None):
        return "9.1 out of 10 See all 1070 reviews"

    def title(self):
        return "Shilla Stay Gangnam Yeoksam"

    def query_selector(self, selector):
        return None


class ExpediaBrowserNavigationTests(unittest.TestCase):
    def test_affiliate_redirect_is_resolved_then_property_page_is_opened_in_chrome(self):
        affiliate_url = (
            "https://expedia.com/affiliates/"
            "seoul-hotels-shilla-stay-yeoksam.XdHTF9C"
        )
        hotel_url = (
            "https://www.expedia.com/Seoul-Hotels-Shilla-Stay-Yeoksam."
            "h8401938.Hotel-Information"
        )
        page = FakePage(hotel_url)

        with patch.object(
            sources,
            "follow_redirects",
            return_value=hotel_url,
        ) as resolve_redirect:
            info = sources.resolve_expedia(page, affiliate_url)

        resolve_redirect.assert_called_once_with(affiliate_url)
        self.assertEqual(page.visited, [hotel_url])
        self.assertTrue(info["redirect_resolved"])
        self.assertEqual(info["expedia_id"], "8401938")
        self.assertEqual(info["slug"], "seoul-hotels-shilla-stay-yeoksam")
        self.assertEqual(info["name"], "shilla stay yeoksam")
        self.assertFalse(info["blocked"])

    def test_unresolved_affiliate_redirect_is_not_marked_as_resolved(self):
        affiliate_url = "https://expedia.com/affiliates/seoul-hotels-shilla-stay-yeoksam.XdHTF9C"
        page = FakePage(affiliate_url)
        with patch.object(sources, "follow_redirects", return_value=affiliate_url):
            info = sources.resolve_expedia(page, affiliate_url)
        self.assertFalse(info["redirect_resolved"])
        self.assertIsNone(info["expedia_id"])
        self.assertIsNone(info["name"])

    def test_expedia_block_page_wording_is_recognized(self):
        self.assertIsNotNone(
            sources.BLOCK_PAT.search(
                "You have been blocked. A robot on the same network was detected."
            )
        )

    def test_expedia_review_sampling_reuses_the_loaded_detail_page(self):
        sample = {
            "n": 0,
            "n_ko": 0,
            "all_mean": None,
            "ko_mean": None,
            "basis": "",
            "texts": [],
            "diagnostics": {"page_accessible": True, "http_status": 200},
        }
        with patch.object(sources, "sample_reviews", return_value=sample) as sampler:
            sources.sample_expedia(
                object(),
                "https://www.expedia.com/Seoul-Hotels-Shilla-Stay-Yeoksam.h8401938.Hotel-Information",
                8.8,
                1070,
                limit=20,
                initial_status=200,
            )
        self.assertTrue(sampler.call_args.kwargs["reuse_current_page"])
        self.assertEqual(sampler.call_args.kwargs["initial_status"], 200)

    def test_open_ctx_uses_installed_chrome_and_configured_slow_mo(self):
        chromium = SimpleNamespace(
            launch_persistent_context=Mock(return_value="chrome-context")
        )
        playwright = SimpleNamespace(chromium=chromium)
        with patch.dict(os.environ, {"PLAYWRIGHT_SLOW_MO_MS": "420"}, clear=False):
            context = collect.open_ctx(playwright, headless=False)

        self.assertEqual(context, "chrome-context")
        chromium.launch_persistent_context.assert_called_once_with(
            ".browser-profile",
            channel="chrome",
            slow_mo=420,
            headless=False,
            locale="en-US",
        )

    def test_open_ctx_does_not_silently_fall_back_to_bundled_chromium(self):
        chromium = SimpleNamespace(
            launch_persistent_context=Mock(side_effect=RuntimeError("Chrome unavailable"))
        )
        playwright = SimpleNamespace(chromium=chromium)
        with self.assertRaisesRegex(RuntimeError, "자동 전환하지 않았습니다"):
            collect.open_ctx(playwright)
        chromium.launch_persistent_context.assert_called_once()


if __name__ == "__main__":
    unittest.main()
