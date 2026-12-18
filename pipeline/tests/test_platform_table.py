"""Tests for East-Asian-width-aware platform tables."""
import unittest

from platform_table import display_width, format_platform_table


class PlatformTableTests(unittest.TestCase):
    def test_hangul_width_is_two_cells(self):
        self.assertEqual(display_width("플랫폼"), 6)
        self.assertEqual(display_width("Expedia"), 7)

    def test_rows_keep_fixed_display_width_and_wrap_notes(self):
        attempts = [
            {
                "platform": "google",
                "status": "few_reviews",
                "review_count": 3508,
                "collected_texts": 5,
                "note": "리뷰 5개 불러와 한국어 원문 4개이며 본문 추가 확인이 필요합니다.",
            },
            {
                "platform": "booking",
                "status": "review_success",
                "review_count": 578,
                "collected_texts": 300,
                "note": "리뷰 표본 300건 기준",
            },
        ]
        output = format_platform_table(
            attempts,
            lambda value: {"google": "Google Maps", "booking": "Booking.com"}[value],
            terminal_width=100,
        )
        rows = output.splitlines()
        body_rows = rows[1:]
        self.assertTrue(all(display_width(line) == display_width(rows[1]) for line in body_rows))
        self.assertGreater(len(rows), 6)
        self.assertIn("Google Maps", output)
        self.assertIn("Booking.com", output)


if __name__ == "__main__":
    unittest.main()
