"""Progress, timeout and batch-size tests for local LLM review translation."""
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


def response_for_request(request, timeout):
    request_payload = json.loads(request.data.decode("utf-8"))
    prompt = request_payload["messages"][1]["content"]
    items = json.loads(prompt.split("INPUT:\n", 1)[1])
    translated = {
        "items": [
            {"id": item["id"], "translation_ko": "한국어 번역"}
            for item in items
        ]
    }
    payload = {"choices": [{"message": {
        "content": json.dumps(translated, ensure_ascii=False)
    }}]}
    return io.BytesIO(json.dumps(payload, ensure_ascii=False).encode("utf-8"))


class LlmReviewProgressTests(unittest.TestCase):
    def test_direct_review_endpoint_overrides_omniroute_and_does_not_forward_its_key(self):
        reviews = [{"text": "部屋がきれいでした。", "lang": "ja"}]

        def direct_response(request, timeout):
            self.assertEqual(request.full_url, "http://127.0.0.1:8080/v1/chat/completions")
            header_names = {name.lower() for name, _value in request.header_items()}
            self.assertNotIn("authorization", header_names)
            self.assertEqual(timeout, 120)
            return response_for_request(request, timeout)

        with (
            patch.dict(os.environ, {
                "REVIEW_LLM_BASE_URL": "http://127.0.0.1:8080/v1",
                "OMNIROUTE_BASE_URL": "http://127.0.0.1:20128/v1",
                "OMNIROUTE_API_KEY": "must-not-be-forwarded",
                "OMNIROUTE_MODEL": "Qwen3.6-35B-A3B-UD-Q4_K_M.gguf",
                "OMNIROUTE_TRANSLATE_EN": "true",
            }, clear=True),
            patch("urllib.request.urlopen", side_effect=direct_response) as urlopen,
        ):
            output = io.StringIO()
            with redirect_stdout(output):
                result = translate_reviews(reviews, batch_size=1)

        self.assertEqual(result["translated"], 1)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(urlopen.call_count, 1)
        self.assertIn("직접 llama-server", output.getvalue())

    def test_omniroute_still_requires_its_api_key_when_no_direct_endpoint(self):
        with patch.dict(os.environ, {
            "OMNIROUTE_BASE_URL": "http://127.0.0.1:20128/v1",
        }, clear=True):
            from llm_reviews import enabled
            self.assertFalse(enabled())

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
        self.assertIn("요청 진행 1/2", output.getvalue())
        self.assertIn("진행 2/2", output.getvalue())

    def test_failed_batch_logs_the_error_and_continues(self):
        reviews = [
            {"text": "Great breakfast.", "lang": "en"},
            {"text": "Comfortable bed.", "lang": "en"},
        ]
        with (
            patch.dict(os.environ, {
                "OMNIROUTE_BASE_URL": "http://127.0.0.1:20128/v1",
                "OMNIROUTE_API_KEY": "local-test",
                "OMNIROUTE_TIMEOUT": "10",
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
        self.assertIn("요청 진행 2/2", output.getvalue())

    def test_default_batches_are_bounded_by_count_and_characters(self):
        reviews = [
            {"text": chr(65 + index) * 200, "lang": "ja"}
            for index in range(5)
        ]
        with (
            patch.dict(os.environ, {
                "OMNIROUTE_BASE_URL": "http://127.0.0.1:20128/v1",
                "OMNIROUTE_API_KEY": "local-test",
                "OMNIROUTE_BATCH_SIZE": "4",
                "OMNIROUTE_REVIEW_MAX_CHARS": "200",
                "OMNIROUTE_BATCH_MAX_CHARS": "400",
                "OMNIROUTE_MAX_TOKENS": "2000",
                "OMNIROUTE_TIMEOUT": "7",
            }, clear=True),
            patch(
                "urllib.request.urlopen",
                side_effect=response_for_request,
            ) as urlopen,
        ):
            output = io.StringIO()
            with redirect_stdout(output):
                result = translate_reviews(reviews)

        self.assertEqual(result["translated"], 5)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(urlopen.call_count, 3)  # 2 + 2 + 1 reviews
        self.assertIn("3개 묶음", output.getvalue())

        for call in urlopen.call_args_list:
            request = call.args[0]
            self.assertEqual(call.kwargs["timeout"], 7)
            payload = json.loads(request.data.decode("utf-8"))
            prompt = payload["messages"][1]["content"]
            items = json.loads(prompt.split("INPUT:\n", 1)[1])
            self.assertLessEqual(len(items), 4)
            self.assertLessEqual(sum(len(item["text"]) for item in items), 400)
            self.assertTrue(all(len(item["text"]) <= 200 for item in items))
            self.assertLessEqual(payload["max_tokens"], 2000)
            self.assertEqual(payload["response_format"]["type"], "json_schema")
            self.assertTrue(payload["response_format"]["json_schema"]["strict"])
            self.assertEqual(
                payload["response_format"]["json_schema"]["schema"]["required"],
                ["items"],
            )
            self.assertEqual(payload["chat_template_kwargs"], {"enable_thinking": False})
            self.assertEqual(payload["reasoning_effort"], "none")
            self.assertFalse(payload["stream"])


    def test_stops_after_two_consecutive_invalid_json_batches(self):
        reviews = [
            {"text": "Great room.", "lang": "en"},
            {"text": "Friendly staff.", "lang": "en"},
            {"text": "Good breakfast.", "lang": "en"},
        ]
        def invalid_response():
            return io.BytesIO(json.dumps({
                "choices": [{"finish_reason": "stop", "message": {"content": "not json"}}]
            }).encode("utf-8"))
        with (
            patch.dict(os.environ, {
                "OMNIROUTE_BASE_URL": "http://127.0.0.1:20128/v1",
                "OMNIROUTE_API_KEY": "local-test",
                "OMNIROUTE_BATCH_SIZE": "1",
                "OMNIROUTE_PROGRESS_EVERY": "10",
            }, clear=True),
            patch("urllib.request.urlopen", side_effect=[invalid_response(), invalid_response()]) as urlopen,
        ):
            output = io.StringIO()
            with redirect_stdout(output):
                result = translate_reviews(reviews)

        self.assertEqual(urlopen.call_count, 2)
        self.assertTrue(result["stopped_early"])
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(result["failed"], 2)
        self.assertIn("남은 1건 처리를 중단", output.getvalue())

    def test_empty_model_content_logs_finish_reason_and_reasoning_length(self):
        reviews = [{"text": "Clean room.", "lang": "en"}]
        payload = {"choices": [{"finish_reason": "length", "message": {
            "content": "", "reasoning_content": "internal reasoning"
        }}]}
        response = io.BytesIO(json.dumps(payload).encode("utf-8"))
        with (
            patch.dict(os.environ, {
                "OMNIROUTE_BASE_URL": "http://127.0.0.1:20128/v1",
                "OMNIROUTE_API_KEY": "local-test",
            }, clear=True),
            patch("urllib.request.urlopen", return_value=response),
        ):
            output = io.StringIO()
            with redirect_stdout(output):
                result = translate_reviews(reviews, batch_size=1)

        self.assertEqual(result["translated"], 0)
        self.assertEqual(result["failed"], 1)
        self.assertIn("empty model content", output.getvalue())
        self.assertIn("finish_reason='length'", output.getvalue())
        self.assertIn("reasoning_chars=18", output.getvalue())

    def test_markdown_fenced_json_is_accepted(self):
        reviews = [{"text": "Clean room.", "lang": "en"}]
        model_content = 'Here is the result:\n```json\n' + json.dumps({
            "items": [{"id": 0, "translation_ko": "객실이 깨끗합니다."}]
        }, ensure_ascii=False) + '\n```'
        payload = {"choices": [{"finish_reason": "stop", "message": {
            "content": model_content
        }}]}
        response = io.BytesIO(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        with (
            patch.dict(os.environ, {
                "OMNIROUTE_BASE_URL": "http://127.0.0.1:20128/v1",
                "OMNIROUTE_API_KEY": "local-test",
            }, clear=True),
            patch("urllib.request.urlopen", return_value=response),
        ):
            output = io.StringIO()
            with redirect_stdout(output):
                result = translate_reviews(reviews, batch_size=1)

        self.assertEqual(result["translated"], 1)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(reviews[0]["analysis_text"], "객실이 깨끗합니다.")

    def test_invalid_model_json_reports_finish_reason_without_response_text(self):
        reviews = [{"text": "Clean room.", "lang": "en"}]
        payload = {"choices": [{"finish_reason": "length", "message": {
            "content": "not json", "reasoning_content": "thinking"
        }}]}
        response = io.BytesIO(json.dumps(payload).encode("utf-8"))
        with (
            patch.dict(os.environ, {
                "OMNIROUTE_BASE_URL": "http://127.0.0.1:20128/v1",
                "OMNIROUTE_API_KEY": "local-test",
            }, clear=True),
            patch("urllib.request.urlopen", return_value=response),
        ):
            output = io.StringIO()
            with redirect_stdout(output):
                result = translate_reviews(reviews, batch_size=1)

        self.assertEqual(result["translated"], 0)
        self.assertEqual(result["failed"], 1)
        self.assertIn("invalid model JSON", output.getvalue())
        self.assertIn("finish_reason='length'", output.getvalue())
        self.assertNotIn("not json", output.getvalue())


    def test_markdown_fenced_top_level_array_is_normalized(self):
        reviews = [{"text": "Great location.", "lang": "en"}]
        model_content = """```json
[
  {"id": 0, "translation_ko": "위치가 훌륭합니다."}
]
```"""
        payload = {"choices": [{"finish_reason": "stop", "message": {
            "content": model_content
        }}]}
        response = io.BytesIO(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        with (
            patch.dict(os.environ, {
                "OMNIROUTE_BASE_URL": "http://127.0.0.1:20128/v1",
                "OMNIROUTE_API_KEY": "local-test",
            }, clear=True),
            patch("urllib.request.urlopen", return_value=response),
        ):
            output = io.StringIO()
            with redirect_stdout(output):
                result = translate_reviews(reviews, batch_size=1)

        self.assertEqual(result["translated"], 1)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(reviews[0]["analysis_text"], "위치가 훌륭합니다.")



if __name__ == "__main__":
    unittest.main()
