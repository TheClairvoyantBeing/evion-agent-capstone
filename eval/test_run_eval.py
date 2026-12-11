import unittest

from eval.run_eval import normalize_langfuse_base_url


class NormalizeLangfuseBaseUrlTests(unittest.TestCase):
    def test_maps_legacy_host_when_base_url_is_absent(self) -> None:
        environment = {"LANGFUSE_HOST": "https://legacy.example"}

        normalize_langfuse_base_url(environment)

        self.assertEqual(
            environment["LANGFUSE_BASE_URL"], "https://legacy.example"
        )

    def test_preserves_explicit_base_url(self) -> None:
        environment = {
            "LANGFUSE_HOST": "https://legacy.example",
            "LANGFUSE_BASE_URL": "https://explicit.example",
        }

        normalize_langfuse_base_url(environment)

        self.assertEqual(
            environment["LANGFUSE_BASE_URL"], "https://explicit.example"
        )

    def test_does_not_add_base_url_without_legacy_host(self) -> None:
        environment: dict[str, str] = {}

        normalize_langfuse_base_url(environment)

        self.assertNotIn("LANGFUSE_BASE_URL", environment)


if __name__ == "__main__":
    unittest.main()
