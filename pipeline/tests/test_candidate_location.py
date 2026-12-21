"""호텔 후보 자동 매칭의 지역 검증 테스트."""

import unittest

from sources import rejected_location_platforms, verify_candidates


class FakePage:
    def __init__(self, pages):
        self.pages = pages
        self.current = ""

    def goto(self, url, wait_until=None):
        self.current = url

    def wait_for_timeout(self, _milliseconds):
        pass

    def title(self):
        return self.pages[self.current][0]

    def inner_text(self, _selector):
        return self.pages[self.current][1]


class CandidateLocationTests(unittest.TestCase):
    def test_rejects_same_hotel_name_in_wrong_city(self):
        page = FakePage({
            "https://example.com/busan": ("Airsky Hotel", "Airsky Hotel, Busan, South Korea"),
            "https://example.com/incheon": ("Airsky Hotel", "Airsky Hotel Incheon, Incheon, South Korea"),
        })
        candidates = [
            {"url": "https://example.com/busan", "title": "Airsky Hotel, Busan", "score": 1.0},
            {"url": "https://example.com/incheon", "title": "Airsky Hotel Incheon", "score": 1.0},
        ]

        result = verify_candidates(page, candidates, "Airsky Hotel", city_words=["Incheon", "인천"])

        self.assertIsNotNone(result)
        self.assertEqual(result["url"], "https://example.com/incheon")
        self.assertTrue(candidates[0]["verification"]["page_accessible"])
        self.assertTrue(candidates[0]["verification"]["name_match"])
        self.assertFalse(candidates[0]["verification"]["city_match"])
        self.assertTrue(candidates[1]["verification"]["page_accessible"])
        self.assertTrue(candidates[1]["verification"]["name_match"])
        self.assertTrue(candidates[1]["verification"]["city_match"])

    def test_rejects_candidate_when_city_is_not_confirmed(self):
        page = FakePage({
            "https://example.com/unknown": ("Airsky Hotel", "Airsky Hotel, South Korea"),
        })
        candidates = [{"url": "https://example.com/unknown", "title": "Airsky Hotel", "score": 1.0}]

        result = verify_candidates(page, candidates, "Airsky Hotel", city_words=["Incheon", "인천"])

        self.assertIsNone(result)
        self.assertFalse(candidates[0]["verification"]["city_match"])

    def test_identifies_existing_platform_data_to_remove_after_city_mismatch(self):
        queue = {
            "agoda": [
                {"verification": {"name_match": True, "city_match": False}},
            ],
            "tripadvisor": [
                {"verification": {"name_match": True, "city_match": False}},
            ],
            "yeogi": [
                {"verification": {"name_match": False, "city_match": False}},
            ],
            "yanolja": [],
        }

        self.assertEqual(
            rejected_location_platforms(queue),
            ["agoda", "tripadvisor"],
        )

    def test_keeps_name_check_even_when_city_matches(self):
        page = FakePage({
            "https://example.com/other": ("Blue Sky Hotel", "Blue Sky Hotel, Incheon, South Korea"),
        })
        candidates = [{"url": "https://example.com/other", "title": "Blue Sky Hotel, Incheon", "score": 0.0}]

        result = verify_candidates(page, candidates, "Airsky Hotel", city_words=["Incheon"])

        self.assertIsNone(result)
        self.assertFalse(candidates[0]["verification"]["name_match"])


if __name__ == "__main__":
    unittest.main()
