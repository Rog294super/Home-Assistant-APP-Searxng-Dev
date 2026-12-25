import unittest
from pathlib import Path
import importlib.util

module_path = Path(__file__).with_name("validate_base_url.py")
module_spec = importlib.util.spec_from_file_location("validate_base_url_test", module_path)
module = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(module)
validate_base_url = module.validate_base_url



class TestValidateBaseUrl(unittest.TestCase):
    def test_accepts_valid_http_url(self):
        self.assertEqual(validate_base_url("http://searxng.local/"), "http://searxng.local/")

    def test_accepts_valid_https_url_with_path(self):
        self.assertEqual(validate_base_url("https://example.com/searxng/"), "https://example.com/searxng/")

    def test_rejects_missing_scheme(self):
        with self.assertRaises(ValueError):
            validate_base_url("searxng.local/")

    def test_rejects_double_slash_path(self):
        with self.assertRaises(ValueError):
            validate_base_url("https://example.com//")

    def test_rejects_credentials_and_query_string(self):
        with self.assertRaises(ValueError):
            validate_base_url("https://user:pass@example.com/searxng/?a=b")

    def test_rejects_fragment(self):
        with self.assertRaises(ValueError):
            validate_base_url("https://example.com/searxng/#fragment")

    def test_rejects_whitespace_control_characters_and_invalid_ports(self):
        for candidate in (
            "http://a\nb/",
            "http://a b/",
            "http://host:abc/",
        ):
            with self.subTest(candidate=candidate):
                with self.assertRaises(ValueError):
                    validate_base_url(candidate)


if __name__ == "__main__":
    unittest.main()
