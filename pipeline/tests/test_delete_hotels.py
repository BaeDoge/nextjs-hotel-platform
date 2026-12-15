"""등록 숙소 삭제 기능의 안전한 선택/정리 로직 테스트."""
import json
import tempfile
import unittest
from pathlib import Path

from delete_hotels import (
    HotelRecord,
    _safe_child,
    filter_batch_state,
    filter_queue_rows,
    list_local_hotels,
    merge_hotel_records,
)


class DeleteHotelHelpersTests(unittest.TestCase):
    def test_lists_local_hotels_and_reads_region_and_expedia_id(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            (directory / "sample-hotel.json").write_text(
                json.dumps({
                    "slug": "sample-hotel",
                    "name_en": "Sample Hotel",
                    "name_ko": "샘플 호텔",
                    "area": "오사카",
                    "country_code": "jp",
                    "region_slug": "osaka",
                    "info": {"expedia_id": "12345"},
                }, ensure_ascii=False),
                encoding="utf-8",
            )

            records = list_local_hotels(directory)

            self.assertEqual(list(records), ["sample-hotel"])
            hotel = records["sample-hotel"]
            self.assertEqual(hotel.name_ko, "샘플 호텔")
            self.assertEqual(hotel.region, "오사카")
            self.assertEqual(hotel.expedia_id, "12345")

    def test_merges_database_and_local_records_without_duplicates(self):
        local = {
            "sample-hotel": HotelRecord(
                slug="sample-hotel",
                name_en="Sample Hotel",
                name_ko="샘플 호텔",
                sources={"로컬 JSON"},
            )
        }
        remote = [{
            "id": "db-id",
            "slug": "sample-hotel",
            "name_en": "Sample Hotel",
            "name_ko": "샘플 호텔",
            "region": "오사카",
            "published": True,
        }, {
            "id": "db-id-2",
            "slug": "db-only-hotel",
            "name_en": "DB Only Hotel",
            "name_ko": "DB 전용 숙소",
            "published": False,
        }]

        merged = merge_hotel_records(local, remote)

        self.assertEqual(len(merged), 2)
        sample = next(item for item in merged if item.slug == "sample-hotel")
        self.assertEqual(sample.sources, {"로컬 JSON", "Supabase"})
        self.assertEqual(sample.db_id, "db-id")
        self.assertTrue(sample.published)

    def test_queue_filter_removes_only_exact_slug_or_id(self):
        rows = [{
            "expedia_id": "123",
            "expedia_url": "https://www.expedia.com/sample-hotel.h123.Hotel-Information",
        }, {
            "expedia_id": "456",
            "expedia_url": "https://www.expedia.com/another-hotel.h456.Hotel-Information",
        }, {
            "expedia_id": "789",
            "expedia_url": "https://www.expedia.com/third-hotel.h789.Hotel-Information",
        }]

        kept, removed = filter_queue_rows(rows, "sample-hotel", "123")

        self.assertEqual(removed, 1)
        self.assertEqual([row["expedia_id"] for row in kept], ["456", "789"])

    def test_batch_state_filter_matches_slug_or_expedia_id(self):
        state = {
            "123": {"hotel_slug": "sample-hotel", "status": "published"},
            "456": {"hotel_slug": "another-hotel", "status": "published"},
            "789": {"hotel_slug": "third-hotel", "status": "failed"},
        }

        updated, removed = filter_batch_state(state, "sample-hotel", "123")

        self.assertTrue(removed)
        self.assertEqual(set(updated), {"456", "789"})
        self.assertIn("123", state)  # helper does not mutate caller state

    def test_safe_child_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            parent = Path(temp_dir) / "images"
            parent.mkdir()

            child = _safe_child(parent, "sample-hotel")
            self.assertEqual(child.parent, parent)

            with self.assertRaises(ValueError):
                _safe_child(parent, "../outside")


if __name__ == "__main__":
    unittest.main()
