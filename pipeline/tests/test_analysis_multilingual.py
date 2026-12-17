"""Multilingual review analysis and privacy-safe evidence tests."""
import unittest

from analysis import analyze, lang_of, safe_excerpt


class MultilingualReviewAnalysisTests(unittest.TestCase):
    def test_detects_non_english_scripts_and_accented_latin_text(self):
        self.assertEqual(lang_of("チェックインがとても便利でした"), "ja")
        self.assertEqual(lang_of("酒店的房间很干净"), "other")
        self.assertEqual(lang_of("La habitación estaba muy limpia"), "other")
        self.assertEqual(lang_of("Muy buen hotel, bien situado"), "other")
        self.assertEqual(lang_of("The room was clean and the staff were friendly"), "en")

    def test_excerpt_masks_room_codes_and_titled_names(self):
        excerpt = safe_excerpt("Mr. Smith said room 1208 was noisy; booking no: ABC-98765.")
        self.assertNotIn("Smith", excerpt)
        self.assertNotIn("1208", excerpt)
        self.assertNotIn("ABC-98765", excerpt)
        self.assertIn("[이름]", excerpt)
        self.assertIn("[번호]", excerpt)
        self.assertLessEqual(len(excerpt), 117)

    def test_korean_and_all_language_cohorts_are_separate(self):
        reviews = [
            {"source": "booking", "text": "체크인 대기와 절차가 불편했어요.", "score10": None, "ko": True, "lang": "ko", "classification": {"sentiment": "negative", "topics": [{"key": "checkin", "sentiment": "negative", "evidence": "체크인 대기와 절차가 불편했어요."}]}},
            {"source": "trip", "text": "The check-in was quick and excellent.", "score10": None, "ko": False, "lang": "en", "classification": {"sentiment": "positive", "topics": [{"key": "checkin", "sentiment": "positive", "evidence": "The check-in was quick and excellent."}]}},
            {"source": "trip", "text": "办理入住排队很久", "analysis_text": "체크인 과정이 불편하고 복잡했어요.", "score10": None, "ko": False, "lang": "other", "classification": {"sentiment": "mixed", "topics": [{"key": "checkin", "sentiment": "negative", "evidence": "체크인 과정이 불편하고 복잡했어요."}]}},
            {"source": "booking", "text": "チェックインがとてもスムーズでした", "analysis_text": "체크인 과정이 빠르고 좋았어요.", "score10": None, "ko": False, "lang": "ja", "classification": {"sentiment": "positive", "topics": [{"key": "checkin", "sentiment": "positive", "evidence": "체크인 과정이 빠르고 좋았어요."}]}},
            {"source": "trip", "text": "The check-in time was noon.", "score10": None, "ko": False, "lang": "en", "classification": {"sentiment": "neutral", "topics": []}},
        ]

        result = analyze(reviews)
        self.assertEqual(result["n"], 5)
        self.assertEqual(result["n_used"], 1)
        self.assertEqual(result["langs"], {"ko": 1, "en": 2, "other": 1, "ja": 1})
        self.assertEqual(result["overall"]["n"], 5)
        self.assertEqual(result["satisfaction"]["dissatisfied"], 100)

        checkin = next(topic for topic in result["topics"] if topic["key"] == "checkin")
        self.assertEqual(checkin["review_mentions"], 4)
        self.assertEqual(checkin["review_neg"], 1)
        self.assertEqual(checkin["review_mixed"], 1)
        self.assertEqual(checkin["ko_review_mentions"], 1)
        self.assertEqual(checkin["ko_review_neg"], 1)

        excerpts = result["evidence"]
        self.assertIn("checkin", excerpts)
        self.assertTrue(any(item["lang"] == "ko" for item in excerpts["checkin"]))
        self.assertIn("checkin", result["evidence_mixed"])
        self.assertTrue(any(item["translated"] for item in result["evidence_mixed"]["checkin"]))

    def test_excerpt_masks_contact_details_and_links(self):
        excerpt = safe_excerpt(
            "Email: guest@example.com; phone: +1 (202) 555-0199; website: "
            "https://example.com/private?token=12345"
        )
        self.assertNotIn("guest@example.com", excerpt)
        self.assertNotIn("555-0199", excerpt)
        self.assertNotIn("https://example.com", excerpt)
        self.assertIn("[이메일]", excerpt)
        self.assertIn("[링크]", excerpt)


if __name__ == "__main__":
    unittest.main()
