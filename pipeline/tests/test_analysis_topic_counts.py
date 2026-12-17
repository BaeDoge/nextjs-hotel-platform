"""주제별 언급 수와 실제 해당 후기를 포함한 건수가 구분되는지 확인한다."""
import unittest

from analysis import analyze


class TopicReviewCountTests(unittest.TestCase):
    def test_multiple_mentions_in_one_review_count_as_one_review(self):
        result = analyze([
            {
                "source": "booking",
                "score10": 2,
                "ko": True,
                "text": "방에 벌레가 나왔어요. 침대에도 벌레가 있었어요.",
                "classification": {"sentiment": "negative", "topics": [{"key": "bugs", "sentiment": "negative", "evidence": "방에 벌레가 나왔어요."}]},
            },
            {
                "source": "trip",
                "score10": 3,
                "ko": True,
                "text": "욕실 근처에도 벌레가 보였어요.",
                "classification": {"sentiment": "negative", "topics": [{"key": "bugs", "sentiment": "negative", "evidence": "욕실 근처에도 벌레가 보였어요."}]},
            }
        ])
        bugs = next(topic for topic in result["topics"] if topic["key"] == "bugs")
        self.assertEqual(bugs["ko_neg"], 2)
        self.assertEqual(bugs["ko_review_mentions"], 2)
        self.assertEqual(bugs["ko_review_neg"], 2)
        self.assertEqual(bugs["ko_review_pos"], 0)

    def test_positive_and_negative_reviews_are_counted_separately(self):
        result = analyze([
            {
                "source": "booking",
                "score10": 2,
                "ko": True,
                "text": "객실에 벌레가 나왔어요.",
                "classification": {"sentiment": "negative", "topics": [{"key": "bugs", "sentiment": "negative", "evidence": "객실에 벌레가 나왔어요."}]},
            },
            {
                "source": "trip",
                "score10": 9,
                "ko": True,
                "text": "벌레가 없어서 편하게 잤어요.",
                "classification": {"sentiment": "positive", "topics": [{"key": "bugs", "sentiment": "positive", "evidence": "벌레가 없어서 편하게 잤어요."}]},
            },
        ])
        bugs = next(topic for topic in result["topics"] if topic["key"] == "bugs")
        self.assertEqual(bugs["ko_review_mentions"], 2)
        self.assertEqual(bugs["ko_review_neg"], 1)
        self.assertEqual(bugs["ko_review_pos"], 1)

    def test_non_korean_review_does_not_increment_korean_unique_counts(self):
        result = analyze([
            {
                "source": "booking",
                "score10": 2,
                "ko": False,
                "text": "There were bugs in the room.",
                "classification": {"sentiment": "negative", "topics": [{"key": "bugs", "sentiment": "negative", "evidence": "There were bugs in the room."}]},
            },
            {
                "source": "trip",
                "score10": 2,
                "ko": False,
                "text": "The room had bugs near the bed.",
                "classification": {"sentiment": "negative", "topics": [{"key": "bugs", "sentiment": "negative", "evidence": "The room had bugs near the bed."}]},
            },
        ])
        bugs = next(topic for topic in result["topics"] if topic["key"] == "bugs")
        self.assertEqual(bugs["ko_review_mentions"], 0)
        self.assertEqual(bugs["ko_review_neg"], 0)


if __name__ == "__main__":
    unittest.main()
