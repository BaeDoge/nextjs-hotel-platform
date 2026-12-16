"""Supabase TLS setup supports verified and explicitly disabled modes."""
from __future__ import annotations

import os
import ssl
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from supabase import ClientOptions

from supabase_client import (
    certificate_error_guidance,
    create_supabase_client,
    is_certificate_verification_error,
    ssl_verification_enabled,
)


class SupabaseClientTlsTests(unittest.TestCase):
    def test_client_uses_verified_os_trust_store(self):
        with patch.dict(os.environ, {"SUPABASE_CA_BUNDLE": "", "SUPABASE_SSL_VERIFY": "true"}, clear=False):
            with patch("supabase_client.HttpxClient") as http_client, patch(
                "supabase_client.create_client"
            ) as create:
                result = create_supabase_client("https://example.supabase.co", "sb_secret_test")

        context = http_client.call_args.kwargs["verify"]
        self.assertIsInstance(context, ssl.SSLContext)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)
        self.assertIsInstance(create.call_args.kwargs["options"], ClientOptions)
        self.assertIs(create.call_args.kwargs["options"].httpx_client, http_client.return_value)
        self.assertIs(result, create.return_value)

    def test_ssl_verification_can_be_disabled_explicitly(self):
        with patch.dict(os.environ, {
            "SUPABASE_SSL_VERIFY": "false",
            "SUPABASE_CA_BUNDLE": "",
        }, clear=False):
            with patch("supabase_client.HttpxClient") as http_client, patch(
                "supabase_client.create_client"
            ) as create:
                result = create_supabase_client("https://example.supabase.co", "sb_secret_test")

        self.assertIs(http_client.call_args.kwargs["verify"], False)
        self.assertIs(result, create.return_value)

    def test_ssl_verification_defaults_to_enabled_and_rejects_invalid_values(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertTrue(ssl_verification_enabled())
        with patch.dict(os.environ, {"SUPABASE_SSL_VERIFY": "maybe"}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "true 또는 false"):
                ssl_verification_enabled()

    def test_custom_ca_bundle_is_checked_before_client_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing-root-ca.pem"
            with patch.dict(os.environ, {"SUPABASE_CA_BUNDLE": str(missing), "SUPABASE_SSL_VERIFY": "true"}, clear=False):
                with patch("supabase_client.create_client") as create:
                    with self.assertRaisesRegex(RuntimeError, "SUPABASE_CA_BUNDLE 파일을 찾을 수 없습니다"):
                        create_supabase_client("https://example.supabase.co", "sb_secret_test")
            create.assert_not_called()

    def test_ssl_error_is_detected_and_guidance_keeps_verification_enabled(self):
        error = RuntimeError(
            "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: "
            "self-signed certificate in certificate chain"
        )
        self.assertTrue(is_certificate_verification_error(error))
        self.assertIn("SUPABASE_CA_BUNDLE", certificate_error_guidance())
        self.assertIn("SUPABASE_SSL_VERIFY=false", certificate_error_guidance())


if __name__ == "__main__":
    unittest.main()
