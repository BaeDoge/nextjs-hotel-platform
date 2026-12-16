"""Kakao hotel-review search timeout and progress tests."""
import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from kakao import kakao_reviews


def response(payload):
    return io.BytesIO(json.dumps(payload, ensure_ascii=False).encode("utf-8"))


class KakaoReviewTests(unittest.TestCase):
    def test_missing_api_key_skips_search(self):
        with (
            patch.dict(os.environ, {}, clear=True),
            patch("urllib.request.urlopen") as urlopen,
        ):
            self.assertEqual(kakao_reviews("호텔 한큐"), [])
        urlopen.assert_not_called()

    def test_search_uses_bounded_pages_timeout_and_prints_progress(self):
        payload = {
            "documents": [{
                "title": "한큐 레스파이어 숙박 후기",
                "contents": "한큐 호텔 객실과 조식이 좋았습니다.",
                "url": "https://blog.example/review-1",
            }],
            "meta": {"is_end": True},
        }
        with (
            patch.dict(os.environ, {
                "KAKAO_REST_API_KEY": "test-key",
                "KAKAO_TIMEOUT": "7",
                "KAKAO_MAX_PAGES": "1",
            }, clear=True),
            patch("urllib.request.urlopen", side_effect=[response(payload), response(payload)]) as urlopen,
        ):
            output = io.StringIO()
            with redirect_stdout(output):
                results = kakao_reviews("한큐 호텔", limit=20)

        self.assertEqual(len(results), 1)  # 동일 URL의 중복 결과는 제외
        self.assertEqual(urlopen.call_count, 2)  # 블로그 1회 + 카페 1회
        self.assertTrue(all(call.kwargs["timeout"] == 7 for call in urlopen.call_args_list))
        self.assertIn("블로그 검색 1/1페이지 요청 중", output.getvalue())
        self.assertIn("카페 검색 1/1페이지 요청 중", output.getvalue())
        self.assertIn("검색 종료: 요청 2회", output.getvalue())


if __name__ == "__main__":
    unittest.main()
