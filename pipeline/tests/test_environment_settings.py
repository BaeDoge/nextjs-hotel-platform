"""Environment-gated automation settings must remain opt-in and safe."""
import os
import unittest
from unittest.mock import patch

from git_deploy import deploy_generated, env_enabled
from discover import env_max_hotels as discover_max_hotels
from batch import env_max_hotels as batch_max_hotels
from delete_hotels import load_supabase


class EnvironmentSettingsTests(unittest.TestCase):
    def test_git_auto_deploy_is_disabled_by_default(self):
        with patch.dict(os.environ, {"AUTO_GIT_DEPLOY": "false"}, clear=False), patch("git_deploy.load_dotenv"), patch("git_deploy._git") as git:
            self.assertFalse(deploy_generated(["sample-hotel"]))
            git.assert_not_called()

    def test_discover_limit_defaults_and_clamps(self):
        with patch.dict(os.environ, {"DISCOVER_MAX_HOTELS": "12"}, clear=False):
            self.assertEqual(discover_max_hotels(), 12)
            self.assertEqual(batch_max_hotels(), 12)
        with patch.dict(os.environ, {"DISCOVER_MAX_HOTELS": "invalid"}, clear=False):
            self.assertEqual(discover_max_hotels(), 20)
            self.assertEqual(batch_max_hotels(), 20)
        with patch.dict(os.environ, {"DISCOVER_MAX_HOTELS": "0"}, clear=False):
            self.assertEqual(discover_max_hotels(), 1)
            self.assertEqual(batch_max_hotels(), 1)

    def test_secret_key_takes_priority_over_legacy_windows_key(self):
        with patch.dict(os.environ, {
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_SECRET_KEY": "sb_secret_new",
            "SUPABASE_SERVICE_KEY": "sb_publishable_legacy",
        }, clear=False), patch("delete_hotels.create_supabase_client") as create:
            client = load_supabase()
            self.assertIs(client, create.return_value)
            create.assert_called_once_with("https://example.supabase.co", "sb_secret_new")

    def test_delete_rejects_publishable_key_but_accepts_secret(self):
        with patch.dict(os.environ, {"SUPABASE_URL": "https://example.supabase.co", "SUPABASE_SECRET_KEY": "sb_publishable_test"}, clear=False):
            with self.assertRaisesRegex(RuntimeError, "Windows"):
                load_supabase()

        with patch.dict(os.environ, {"SUPABASE_URL": "https://example.supabase.co", "SUPABASE_SECRET_KEY": "sb_secret_test"}, clear=False), patch("delete_hotels.create_supabase_client") as create:
            client = load_supabase()
            self.assertIs(client, create.return_value)
            create.assert_called_once_with("https://example.supabase.co", "sb_secret_test")


if __name__ == "__main__":
    unittest.main()
