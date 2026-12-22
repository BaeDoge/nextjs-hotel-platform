"""Platform discovery and access-block classification tests."""
import unittest
from unittest.mock import patch

import sources


class FakeResponse:
    def __init__(self, status):
        self.status = status


class FakePage:
    def __init__(self, status=200, title="Hotel", body="Hotel in Seoul", final_url=None):
        self.status = status
        self._title = title
        self._body = body
        self.final_url = final_url
        self.url = ""

    def goto(self, url, wait_until=None):
        self.url = self.final_url or url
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

    def test_trip_com_login_redirect_is_not_a_verified_hotel_page(self):
        page = FakePage(
            status=200,
            title="Sign in to Trip.com",
            body="Sign in to continue",
            final_url="https://www.trip.com/account/signin?backurl=%2Fhotels%2F",
        )
        candidate = {
            "url": "https://www.trip.com/hotels/seoul-hotel-detail-1355454/shilla-stay-gangnam-yeoksam/",
            "score": 1.0,
        }
        with patch.object(sources, "looks_blocked", return_value=False):
            result = sources.verify_candidates(
                page,
                [candidate],
                "Shilla Stay Gangnam Yeoksam",
                city_words=["Seoul"],
            )
        self.assertIsNone(result)
        verification = candidate["verification"]
        self.assertFalse(verification["page_accessible"])
        self.assertTrue(verification["site_accessible"])
        self.assertTrue(verification["authentication_required"])
        self.assertEqual(verification["reason"], "authentication_required")

    def test_japanese_review_tab_label_is_supported(self):
        self.assertIsNotNone(sources.REVIEW_CONTROL_RE.search("クチコミ"))
        self.assertIsNotNone(sources.REVIEW_CONTROL_RE.search("口コミ"))
        self.assertIsNotNone(sources.REVIEW_CONTROL_RE.search("レビュー"))

    def test_target_http_503_is_transient_not_a_block(self):
        page = FakePage(status=503, title="Service unavailable", body="Please retry")
        candidate = {"url": "https://klook.com/hotels/detail/example"}
        with patch.object(sources, "looks_blocked", return_value=False):
            result = sources.verify_candidates(
                page, [candidate], "Shilla Stay Gangnam",
                city_words=["Seoul"],
            )
        self.assertIsNone(result)
        self.assertFalse(candidate["verification"]["page_accessible"])
        self.assertEqual(candidate["verification"]["error"], "http_server_error")
        self.assertEqual(candidate["verification"]["http_status"], 503)
        self.assertEqual(candidate["verification"]["reason"], "server_error")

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


    def test_expedia_seoul_slug_provides_location_when_coordinates_missing(self):
        location = sources.location_from_expedia_slug(
            "seoul-hotels-shilla-stay-yeoksam"
        )
        self.assertEqual(location["country_code"], "kr")
        self.assertEqual(location["city_en"], "Seoul")
        self.assertEqual(location["city_ko"], "서울")
        self.assertEqual(location["region_slug"], "seoul")

    def test_shilla_stay_gets_official_and_korean_search_aliases(self):
        with patch.object(sources, "korean_name", return_value=None):
            aliases = sources.korean_name_variants(
                "Shilla Stay Gangnam Yeoksam",
                "seoul-hotels-shilla-stay-yeoksam",
            )
        self.assertIn("신라스테이 역삼", aliases)
        self.assertIn("신라스테이 강남 역삼", aliases)

    def test_korean_alias_can_verify_property_with_korean_city(self):
        page = FakePage(
            status=200,
            title="신라스테이 역삼",
            body="신라스테이 역삼 서울특별시 강남구 언주로 517",
        )
        candidate = {
            "url": "https://example.com/hotel",
            "score": 1.0,
        }
        with patch.object(sources, "looks_blocked", return_value=False):
            result = sources.verify_candidates(
                page,
                [candidate],
                "Shilla Stay Gangnam Yeoksam",
                city_words=["Seoul", "서울"],
                name_variants=["신라스테이 역삼", "신라스테이 강남 역삼"],
            )
        self.assertIsNotNone(result)
        self.assertTrue(candidate["verification"]["page_accessible"])
        self.assertTrue(candidate["verification"]["name_match"])
        self.assertTrue(candidate["verification"]["city_match"])
        self.assertEqual(candidate["verification"]["matched_name_variant"], "신라스테이 역삼")

    def test_name_match_city_mismatch_records_accessible_page(self):
        page = FakePage(
            status=200,
            title="신라스테이 강남",
            body="신라스테이 강남 부산광역시",
        )
        candidate = {
            "url": "https://example.com/hotel",
            "score": 1.0,
        }
        with patch.object(sources, "looks_blocked", return_value=False):
            result = sources.verify_candidates(
                page,
                [candidate],
                "Shilla Stay Gangnam Yeoksam",
                city_words=["Seoul"],
                name_variants=["신라스테이 강남 역삼"],
            )
        self.assertIsNone(result)
        self.assertTrue(candidate["verification"]["page_accessible"])
        self.assertTrue(candidate["verification"]["name_match"])
        self.assertFalse(candidate["verification"]["city_match"])
        self.assertEqual(candidate["verification"]["reason"], "city_mismatch")

    def test_rating_only_generic_adapter_still_attempts_review_extraction(self):
        page = FakePage(status=200)
        sample = {
            "n": 2,
            "n_ko": 2,
            "all_mean": 8.0,
            "ko_mean": 8.0,
            "basis": "lang",
            "texts": [(True, 8.0, "깨끗하고 편리했습니다.")],
            "diagnostics": {
                "page_accessible": True,
                "json_responses": 1,
                "parsed_review_rows": 2,
            },
        }
        with (
            patch.object(sources, "jsonld_rating", return_value=None),
            patch.object(sources, "next_data_rating", return_value=None),
            patch.object(sources, "text_rating", return_value=None),
            patch.object(sources, "sample_reviews", return_value=sample) as sampler,
        ):
            result = sources.fetch_generic("myrealtrip", 5)(page, "https://example.com/hotel", 20)
        sampler.assert_called_once()
        self.assertEqual(len(result.texts), 1)
        self.assertEqual(result.diagnostics["parsed_review_rows"], 2)


if __name__ == "__main__":
    unittest.main()
