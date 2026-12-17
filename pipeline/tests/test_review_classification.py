"""Local LLM whole-review sentiment classification tests."""
import io
import json
import os
import unittest
from unittest.mock import patch

from llm_reviews import classify_reviews


class ReviewClassificationTests(unittest.TestCase):
    def test_classifies_overall_context_and_validates_topic_evidence(self):
        reviews = [
            {
                "source": "booking",
                "text": "호텔 가격이 크게 비싸지 않으면서도 직원 서비스와 청결이 좋았어요.",
                "lang": "ko",
                "ko": True,
            },
            {
                "source": "trip",
                "text": "3명이 사용하기 좁은 것 빼고 가성비 숙소로 추천합니다.",
                "lang": "ko",
                "ko": True,
            },
        ]
        expected = {
            "items": [
                {
                    "id": 0,
                    "sentiment": "positive",
                    "topics": [
                        {"key": "staff", "sentiment": "positive", "evidence": "직원 서비스와 청결이 좋았어요."}
                    ],
                },
                {
                    "id": 1,
                    "sentiment": "mixed",
                    "topics": [
                        {"key": "room", "sentiment": "negative", "evidence": "3명이 사용하기 좁은 것"},
                        {"key": "value", "sentiment": "positive", "evidence": "가성비 숙소로 추천합니다."},
                    ],
                },
            ]
        }
        response = io.BytesIO(json.dumps({
            "choices": [{"message": {"content": json.dumps(expected, ensure_ascii=False)}}]
        }, ensure_ascii=False).encode("utf-8"))

        with (
            patch.dict(os.environ, {
                "OMNIROUTE_BASE_URL": "http://127.0.0.1:20128/v1",
                "OMNIROUTE_API_KEY": "local-test",
                "OMNIROUTE_MODEL": "test-model",
            }, clear=True),
            patch("urllib.request.urlopen", return_value=response) as urlopen,
        ):
            result = classify_reviews(
                reviews,
                topics=[
                    {"key": "room", "label": "객실 크기"},
                    {"key": "staff", "label": "직원·서비스"},
                    {"key": "value", "label": "가성비"},
                ],
                batch_size=2,
            )

        self.assertEqual(result["classified"], 2)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(reviews[0]["classification"]["sentiment"], "positive")
        self.assertEqual(reviews[1]["classification"]["sentiment"], "mixed")
        self.assertEqual(reviews[1]["classification"]["topics"][0]["sentiment"], "negative")
        self.assertEqual(
            reviews[1]["classification"]["topics"][0]["evidence"],
            "3명이 사용하기 좁은 것",
        )

        request = urlopen.call_args.args[0]
        prompt = json.loads(request.data.decode("utf-8"))["messages"][1]["content"]
        self.assertIn("좁지만 추천", prompt)
        self.assertIn("직원 분들의 서비스와 룸 청결도", prompt)
        self.assertIn("침대 2개 방이라 다른 공간이 조금 좁다는 거 외에는 대체로 만족합니다", prompt)
        self.assertIn("negative로 분류하지 않습니다", prompt)


    def test_uses_korean_translation_when_classifying_foreign_review(self):
        reviews = [
            {
                "source": "booking",
                "text": "The room is small but I was satisfied overall.",
                "analysis_text": "객실이 좁지만 전반적으로 만족했어요.",
                "lang": "en",
                "ko": False,
            }
        ]
        expected = {
            "items": [{
                "id": 0,
                "sentiment": "mixed",
                "topics": [{
                    "key": "room",
                    "sentiment": "negative",
                    "evidence": "객실이 좁지만",
                }],
            }]
        }
        response = io.BytesIO(json.dumps({
            "choices": [{"message": {"content": json.dumps(expected, ensure_ascii=False)}}]
        }, ensure_ascii=False).encode("utf-8"))

        with (
            patch.dict(os.environ, {
                "OMNIROUTE_BASE_URL": "http://127.0.0.1:20128/v1",
                "OMNIROUTE_API_KEY": "local-test",
                "OMNIROUTE_MODEL": "test-model",
            }, clear=True),
            patch("urllib.request.urlopen", return_value=response) as urlopen,
        ):
            result = classify_reviews(
                reviews,
                topics=[{"key": "room", "label": "객실 크기"}],
                batch_size=1,
            )

        self.assertEqual(result["classified"], 1)
        prompt = json.loads(urlopen.call_args.args[0].data.decode("utf-8"))["messages"][1]["content"]
        self.assertIn("객실이 좁지만 전반적으로 만족했어요.", prompt)
        self.assertNotIn("The room is small but I was satisfied overall.", prompt)


if __name__ == "__main__":
    unittest.main()
