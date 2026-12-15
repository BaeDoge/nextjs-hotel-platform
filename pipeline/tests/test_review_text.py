"""공용 후기 텍스트 전처리 테스트."""
import unittest

from review_text import core_tokens, strip_tags


class ReviewTextTests(unittest.TestCase):
    def test_core_tokens_removes_generic_location_terms(self):
        self.assertEqual(core_tokens("오사카 난바 호텔 인터게이트"), ["인터게이트"])

    def test_core_tokens_keeps_original_tokens_if_all_are_generic(self):
        self.assertEqual(core_tokens("오사카 호텔"), ["오사카", "호텔"])

    def test_strip_tags_decodes_entities(self):
        self.assertEqual(strip_tags("<b>객실</b> &amp; 조식"), "객실 & 조식")


if __name__ == "__main__":
    unittest.main()
