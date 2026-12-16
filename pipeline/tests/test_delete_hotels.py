"""등록 숙소 삭제 기능의 안전한 선택/정리 로직 테스트."""
import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from delete_hotels import (
    HotelRecord,
    _safe_child,
    delete_hotel,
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


    def test_local_delete_backs_up_files_and_cleans_related_state(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            local_dir = root / "data" / "hotels"
            raw_dir = root / "pipeline" / "out"
            queue_dir = raw_dir / "queues"
            image_dir = root / "public" / "hotels"
            backup_root = raw_dir / "deleted_hotels"
            slug = "sample-hotel"

            local_dir.mkdir(parents=True)
            queue_dir.mkdir(parents=True)
            (image_dir / slug).mkdir(parents=True)
            (image_dir / slug / "photo.jpg").write_bytes(b"image")
            (local_dir / f"{slug}.json").write_text(
                json.dumps({"slug": slug, "name_en": "Sample Hotel"}),
                encoding="utf-8",
            )
            (raw_dir / f"{slug}.json").write_text(
                json.dumps({"info": {"slug": slug, "expedia_id": "123"}}),
                encoding="utf-8",
            )

            queue = queue_dir / "tokyo.csv"
            with queue.open("w", encoding="utf-8-sig", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=["expedia_id", "expedia_url"])
                writer.writeheader()
                writer.writerow({
                    "expedia_id": "123",
                    "expedia_url": "https://www.expedia.com/sample-hotel.h123.Hotel-Information",
                })
                writer.writerow({
                    "expedia_id": "456",
                    "expedia_url": "https://www.expedia.com/other-hotel.h456.Hotel-Information",
                })

            state_path = raw_dir / "batch_state.json"
            state_path.write_text(json.dumps({
                "123": {"hotel_slug": slug, "status": "published"},
                "456": {"hotel_slug": "other-hotel", "status": "published"},
            }), encoding="utf-8")

            with (
                patch("delete_hotels.ROOT_DIR", root),
                patch("delete_hotels.LOCAL_DATA_DIR", local_dir),
                patch("delete_hotels.RAW_DATA_DIR", raw_dir),
                patch("delete_hotels.QUEUE_DIR", queue_dir),
                patch("delete_hotels.BATCH_STATE", state_path),
                patch("delete_hotels.IMAGE_DIR", image_dir),
                patch("delete_hotels.BACKUP_ROOT", backup_root),
            ):
                result = delete_hotel(
                    HotelRecord(slug=slug, name_en="Sample Hotel", expedia_id="123"),
                    client=None,
                    allow_local_only=True,
                )

            self.assertFalse((local_dir / f"{slug}.json").exists())
            self.assertFalse((raw_dir / f"{slug}.json").exists())
            self.assertFalse((image_dir / slug).exists())
            backup = Path(result["backup_dir"])
            self.assertTrue((backup / "data" / f"{slug}.json").exists())
            self.assertTrue((backup / "pipeline_out" / f"{slug}.json").exists())
            self.assertTrue((backup / "images" / slug / "photo.jpg").exists())
            self.assertEqual(result["queue_rows_removed"], 1)
            self.assertTrue(result["batch_state_removed"])
            self.assertEqual(set(json.loads(state_path.read_text(encoding="utf-8"))), {"456"})
            with queue.open("r", encoding="utf-8-sig", newline="") as file:
                self.assertEqual([row["expedia_id"] for row in csv.DictReader(file)], ["456"])

    def test_site_revalidation_can_disable_ssl_verification(self):
        from delete_hotels import _revalidate_site

        response = MagicMock()
        response.__enter__.return_value.status = 200
        with (
            patch.dict(os.environ, {
                "SITE_URL": "https://example.com",
                "REVALIDATE_SECRET": "test-secret",
                "SITE_SSL_VERIFY": "false",
            }, clear=False),
            patch("urllib.request.urlopen", return_value=response) as urlopen,
        ):
            result = _revalidate_site(HotelRecord(slug="sample-hotel", name_en="Sample Hotel"))

        self.assertTrue(result)
        self.assertEqual(urlopen.call_count, 3)
        for call in urlopen.call_args_list:
            context = call.kwargs["context"]
            self.assertEqual(context.verify_mode, 0)
            self.assertFalse(context.check_hostname)

    def test_site_revalidation_verifies_ssl_by_default(self):
        from delete_hotels import _revalidate_site
        import ssl

        response = unittest.mock.MagicMock()
        response.__enter__.return_value.status = 200
        env = {
            key: value for key, value in os.environ.items()
            if key != "SITE_SSL_VERIFY"
        }
        env.update({
            "SITE_URL": "https://example.com",
            "REVALIDATE_SECRET": "test-secret",
        })
        with (
            patch.dict(os.environ, env, clear=True),
            patch("urllib.request.urlopen", return_value=response) as urlopen,
        ):
            result = _revalidate_site(HotelRecord(slug="sample-hotel", name_en="Sample Hotel"))

        self.assertTrue(result)
        context = urlopen.call_args.kwargs["context"]
        self.assertIsInstance(context, ssl.SSLContext)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)

    def test_site_revalidation_invalid_ssl_setting_skips_cache_calls(self):
        from delete_hotels import _revalidate_site

        with (
            patch.dict(os.environ, {
                "SITE_URL": "https://example.com",
                "REVALIDATE_SECRET": "test-secret",
                "SITE_SSL_VERIFY": "sometimes",
            }, clear=False),
            patch("urllib.request.urlopen") as urlopen,
        ):
            result = _revalidate_site(HotelRecord(slug="sample-hotel", name_en="Sample Hotel"))

        self.assertFalse(result)
        urlopen.assert_not_called()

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
