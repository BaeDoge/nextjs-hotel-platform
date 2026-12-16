"""Collection process status reporting tests."""
import unittest

from pipeline_status import collection_exit_code, upload_error_guidance


class CollectionStatusTests(unittest.TestCase):
    def test_successful_upload_returns_zero(self):
        self.assertEqual(
            collection_exit_code({
                "_pipeline": {"supabase_upload": {"status": "uploaded", "ok": True}}
            }),
            0,
        )

    def test_local_only_and_dry_run_are_not_failures(self):
        self.assertEqual(
            collection_exit_code({
                "_pipeline": {"supabase_upload": {"status": "not_configured", "ok": False}}
            }),
            0,
        )
        self.assertEqual(collection_exit_code({}, dry_run=True), 0)

    def test_failed_or_invalid_upload_returns_nonzero(self):
        for status in ("failed", "invalid_credentials", "incomplete_configuration", "pending"):
            with self.subTest(status=status):
                self.assertEqual(
                    collection_exit_code({
                        "_pipeline": {"supabase_upload": {"status": status, "ok": False}}
                    }),
                    1,
                )

    def test_postgrest_missing_column_error_has_specific_migration_guidance(self):
        error = RuntimeError("PGRST204: Could not find the 'facts' column")
        message = upload_error_guidance(error)
        self.assertIn("0006_facts.sql", message)
        self.assertIn("0007_analysis_geo.sql", message)
        self.assertIn("NOTIFY pgrst", message)


if __name__ == "__main__":
    unittest.main()
