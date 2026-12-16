"""TLS configuration tests for website cache revalidation."""
import os
import ssl
import unittest
from unittest.mock import patch

from site_tls import create_site_ssl_context


class SiteTlsTests(unittest.TestCase):
    def test_verification_is_enabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            context = create_site_ssl_context()
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)

    def test_verification_can_be_disabled_for_trusted_corporate_network(self):
        with patch.dict(os.environ, {"SITE_SSL_VERIFY": "false"}, clear=True):
            context = create_site_ssl_context()
        self.assertEqual(context.verify_mode, ssl.CERT_NONE)
        self.assertFalse(context.check_hostname)

    def test_invalid_setting_is_rejected(self):
        with patch.dict(os.environ, {"SITE_SSL_VERIFY": "sometimes"}, clear=True):
            with self.assertRaisesRegex(ValueError, "SITE_SSL_VERIFY"):
                create_site_ssl_context()


if __name__ == "__main__":
    unittest.main()
