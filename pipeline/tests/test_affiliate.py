"""Expedia Creator 추적 링크 검증 테스트."""
import unittest

from affiliate import is_affiliate_url


class AffiliateUrlTests(unittest.TestCase):
    def test_accepts_creator_affiliate_path(self):
        self.assertTrue(is_affiliate_url("https://expedia.com/affiliates/example.hc6Sfa8"))

    def test_accepts_affcid_query_parameter(self):
        self.assertTrue(is_affiliate_url("https://www.expedia.com/Hotel-Search?affcid=12345"))

    def test_rejects_normal_property_url(self):
        self.assertFalse(is_affiliate_url("https://www.expedia.com/Osaka-Hotels-Example.h12345.Hotel-Information"))

    def test_rejects_non_expedia_host(self):
        self.assertFalse(is_affiliate_url("https://example.com/affiliates/property"))

    def test_rejects_http_url(self):
        self.assertFalse(is_affiliate_url("http://www.expedia.com/affiliates/property"))

    def test_rejects_empty_and_malformed_values(self):
        self.assertFalse(is_affiliate_url(""))
        self.assertFalse(is_affiliate_url("not a URL"))


if __name__ == "__main__":
    unittest.main()
