"""배치 실행 상태와 재실행 조건의 회귀 테스트."""
import datetime as dt
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from batch import is_fresh, load_state, save_state, state_from_result


class BatchStateTests(unittest.TestCase):
    def setUp(self):
        self.now = dt.datetime(2026, 12, 15, 0, 0, tzinfo=dt.timezone.utc)
        self.row = {
            "expedia_url": "https://www.expedia.com/example-hotel.h123456.Hotel-Information",
            "affiliate_url": "https://www.expedia.com/affiliates/example",
        }
        self.record = {
            "status": "published",
            "expedia_url": self.row["expedia_url"],
            "affiliate_url": self.row["affiliate_url"],
            "updated_at": self.now.isoformat(),
            "stages": {
                "raw_backup": {"status": "saved", "ok": True},
                "supabase_upload": {"status": "uploaded", "ok": True},
                "supabase_publish": {"status": "published", "ok": True},
            },
        }

    def args(self, *, dry_run=False, publish=False, max_age_days=14):
        return SimpleNamespace(dry_run=dry_run, publish=publish, max_age_days=max_age_days)

    def test_successful_upload_is_skipped_for_normal_run(self):
        self.assertTrue(is_fresh(self.record, self.row, self.args(), now=self.now))

    def test_publish_mode_requires_published_stage(self):
        record = {**self.record, "stages": {**self.record["stages"], "supabase_publish": {"status": "quality_gate_not_met", "ok": False}}}
        self.assertFalse(is_fresh(record, self.row, self.args(publish=True), now=self.now))
        self.assertTrue(is_fresh(record, self.row, self.args(publish=False), now=self.now))

    def test_dry_run_requires_raw_backup_only(self):
        record = {**self.record, "stages": {"raw_backup": {"status": "saved", "ok": True}}}
        self.assertTrue(is_fresh(record, self.row, self.args(dry_run=True), now=self.now))
        self.assertFalse(is_fresh(record, self.row, self.args(dry_run=False), now=self.now))

    def test_changed_affiliate_link_invalidates_previous_result(self):
        changed = {**self.row, "affiliate_url": "https://www.expedia.com/affiliates/new-link"}
        self.assertFalse(is_fresh(self.record, changed, self.args(), now=self.now))

    def test_legacy_ok_record_is_not_trusted(self):
        legacy = {"status": "ok", "at": self.now.isoformat()}
        self.assertFalse(is_fresh(legacy, self.row, self.args(), now=self.now))

    def test_expired_record_is_not_skipped(self):
        self.assertFalse(is_fresh(self.record, self.row, self.args(max_age_days=1), now=self.now + dt.timedelta(days=2)))

    def test_zero_age_window_always_reprocesses(self):
        self.assertFalse(is_fresh(self.record, self.row, self.args(max_age_days=0), now=self.now))

    def test_state_file_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "out" / "batch_state.json"
            save_state(path, {"123456": self.record})
            self.assertEqual(load_state(path), {"123456": self.record})
            self.assertFalse(path.with_name(path.name + ".tmp").exists())

    def test_state_from_result_distinguishes_published(self):
        payload = {
            "info": {"slug": "example-hotel"},
            "_pipeline": {
                "validation": {"status": "passed", "ok": True},
                "raw_backup": {"status": "saved", "ok": True},
                "local_data": {"status": "saved", "ok": True},
                "supabase_upload": {"status": "uploaded", "ok": True},
                "supabase_publish": {"status": "published", "ok": True},
                "revalidation": {"status": "succeeded", "ok": True},
            },
        }
        result = state_from_result(self.row, payload, 1, self.now.isoformat(), self.now.isoformat(), self.args())
        self.assertEqual(result["status"], "published")
        self.assertEqual(result["hotel_slug"], "example-hotel")
        self.assertTrue(result["stages"]["supabase_publish"]["ok"])

    def test_quarantined_result_is_recorded_and_never_deployable(self):
        from batch import is_publishable_result

        payload = {
            "_quarantined": True,
            "info": {"slug": "example-hotel"},
            "review_quality": {"passed": False},
            "_pipeline": {"validation": {"status": "quarantined", "ok": False}},
        }
        result = state_from_result(
            self.row, payload, 2, self.now.isoformat(), self.now.isoformat(), self.args()
        )
        self.assertEqual(result["status"], "quarantined")
        self.assertTrue(result["stages"]["collection"]["ok"])
        self.assertFalse(result["stages"]["validation"]["ok"])
        self.assertTrue(result["stages"]["quarantine_report"]["ok"])
        self.assertFalse(result["stages"]["supabase_upload"]["ok"])
        self.assertFalse(is_publishable_result(payload))
        self.assertFalse(is_publishable_result(None))

    def test_successful_supabase_upload_is_deployable(self):
        from batch import is_publishable_result
        self.assertTrue(is_publishable_result({
            "info": {"slug": "example-hotel"},
            "_pipeline": {"supabase_upload": {"status": "uploaded", "ok": True}},
        }))

    def test_upload_failure_is_not_deployable(self):
        from batch import is_publishable_result
        self.assertFalse(is_publishable_result({
            "info": {"slug": "example-hotel"},
            "_pipeline": {"supabase_upload": {"status": "failed", "ok": False}},
        }))

    def test_empty_collection_is_insufficient_data(self):
        result = state_from_result(self.row, None, 1, self.now.isoformat(), self.now.isoformat(), self.args())
        self.assertEqual(result["status"], "insufficient_data")
        self.assertFalse(result["stages"]["collection"]["ok"])


if __name__ == "__main__":
    unittest.main()
