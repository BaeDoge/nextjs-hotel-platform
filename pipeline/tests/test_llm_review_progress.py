"""Progress and timeout diagnostics tests for local LLM review translation."""
import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from llm_reviews import translate_reviews


def translation_response(review_id, translated_text):
    payload = {
        "choices": [{
            "message": {
                "content": json.dumps({
                    "items": [{
                        "id": review_id,
                        "translation_ko": translated_text,
                    }]
                }, ensure_ascii=False)
            }
        }]
    }
    return io.BytesIO(json.dumps(payload, ensure_ascii=False).encode("utf-8"))


class LlmReviewProgressTests(unittest.TestCase):
    def test_translation_reports_each_batch_and_uses_configured_timeout(self):
        reviews = [
            {"text": "The room was clean.", "lang": "en"},
            {"text": "部屋がきれいでした。", "lang": "ja"},
            {"text": "객실이 깨끗했습니다.", "lang": "ko"},
        ]
        with (
            patch.dict(os.environ, {
                "OMNIROUTE_BASE_URL": "http://127.0.0.1:20128/v1",
                "OMNIROUTE_API_KEY": "local-test",
                "OMNIROUTE_TIMEOUT": "9",
                "OMNIROUTE_TRANSLATE_EN": "true",
            }, clear=True),
            patch(
                "urllib.request.urlopen",
                side_effect=[
                    translation_response(0, "객실이 깨끗했습니다."),
                    translation_response(1, "방이 깨끗했습니다."),
                ],
            ) as urlopen,
        ):
            output = io.StringIO()
            with redirect_stdout(output):
                result = translate_reviews(reviews, batch_size=1)

        self.assertEqual(result["translated"], 2)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(urlopen.call_count, 2)
        self.assertTrue(all(call.kwargs["timeout"] == 9 for call in urlopen.call_args_list))
        self.assertIn("1/2 묶음 요청 중", output.getvalue())
        self.assertIn("2/2 묶음 완료", output.getvalue())

    def test_failed_batch_logs_the_error_and_continues(self):
        reviews = [
            {"text": "Great breakfast.", "lang": "en"},
            {"text": "Comfortable bed.", "lang": "en"},
        ]
        with (
            patch.dict(os.environ, {
                "OMNIROUTE_BASE_URL": "http://127.0.0.1:20128/v1",
                "OMNIROUTE_API_KEY": "local-test",
                "OMNIROUTE_TIMEOUT": "3",
            }, clear=True),
            patch(
                "urllib.request.urlopen",
                side_effect=[
                    TimeoutError("local model timed out"),
                    translation_response(1, "편안한 침대입니다."),
                ],
            ),
        ):
            output = io.StringIO()
            with redirect_stdout(output):
                result = translate_reviews(reviews, batch_size=1)

        self.assertEqual(result["translated"], 1)
        self.assertEqual(result["failed"], 1)
        self.assertIn("TimeoutError: local model timed out", output.getvalue())
        self.assertIn("2/2 묶음 요청 중", output.getvalue())


if __name__ == "__main__":
    unittest.main()
