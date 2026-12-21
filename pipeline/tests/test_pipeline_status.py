"""Collection process status reporting tests."""
import unittest

from pipeline_status import collection_exit_code, deployment_allowed, publication_allowed, upload_error_guidance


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

    def test_deployment_requires_successful_supabase_upload(self):
        self.assertTrue(deployment_allowed({
            "_pipeline": {"supabase_upload": {"status": "uploaded", "ok": True}}
        }))
        self.assertFalse(deployment_allowed({
            "_pipeline": {"supabase_upload": {"status": "failed", "ok": False}}
        }))
        self.assertFalse(deployment_allowed({
            "_pipeline": {"supabase_upload": {"status": "not_configured", "ok": False}}
        }))
        self.assertFalse(deployment_allowed({"_quarantined": True}))

    def test_publication_requires_only_an_explicit_review_quality_pass(self):
        self.assertTrue(publication_allowed({"passed": True}))
        self.assertFalse(publication_allowed({"passed": False}))
        self.assertFalse(publication_allowed(None))
        self.assertFalse(publication_allowed({"passed": "true"}))

    def test_review_quality_column_error_points_to_0010(self):
        message = upload_error_guidance(
            RuntimeError("PGRST204 Could not find the 'review_quality' column")
        )
        self.assertIn("0010_review_quality_expedia_identity.sql", message)
        self.assertIn("expedia_id", message)

    def test_postgrest_missing_column_error_has_specific_migration_guidance(self):
        error = RuntimeError("PGRST204: Could not find the 'facts' column")
        message = upload_error_guidance(error)
        self.assertIn("0006_facts.sql", message)
        self.assertIn("0007_analysis_geo.sql", message)
        self.assertIn("NOTIFY pgrst", message)


if __name__ == "__main__":
    unittest.main()
