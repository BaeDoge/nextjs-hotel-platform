"""Tests for the review-platform quality gate."""
import unittest

from review_quality import evaluate_review_quality


def result(platform, count):
    return {"platform": platform, "count_all": count, "count_kr": 0, "sample_n": 0}


class ReviewQualityTests(unittest.TestCase):
    def test_passes_with_three_sources_and_at_least_half_coverage(self):
        report = evaluate_review_quality(
            [
                result("expedia", 800), result("booking", 500),
                result("trip", 700), result("agoda", 900),
            ],
            {"expedia": 100, "booking": 120, "trip": 25},
        )
        self.assertTrue(report["passed"])
        self.assertEqual(report["eligible_platforms"], 4)
        self.assertEqual(report["successful_platforms"], 3)
        self.assertEqual(report["coverage_percent"], 75.0)
        self.assertEqual(report["total_collected_reviews"], 245)

    def test_fails_when_only_two_platforms_yield_enough_reviews(self):
        report = evaluate_review_quality(
            [
                result("expedia", 800), result("booking", 500),
                result("trip", 700), result("agoda", 900),
            ],
            {"booking": 300, "trip": 301},
        )
        self.assertFalse(report["passed"])
        self.assertEqual(report["successful_platforms"], 2)
        self.assertEqual(report["coverage_percent"], 50.0)
        self.assertTrue(any("최소 3개" in reason for reason in report["reasons"]))

    def test_fails_when_no_reliable_matched_platforms_exist(self):
        report = evaluate_review_quality([], {})
        self.assertFalse(report["passed"])
        self.assertEqual(report["eligible_platforms"], 0)

    def test_below_twenty_texts_is_not_a_success(self):
        report = evaluate_review_quality(
            [result("booking", 500), result("trip", 700), result("agoda", 900)],
            {"booking": 19, "trip": 20, "agoda": 20},
        )
        self.assertFalse(report["passed"])
        self.assertEqual(report["successful_platforms"], 2)


if __name__ == "__main__":
    unittest.main()
