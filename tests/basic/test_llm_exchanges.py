import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from aider.llm_exchanges import (
    LLMExchangeLogger,
    configure_llm_exchange_root,
)


class TestLLMExchanges(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_exchange_writes_request_response_pair(self):
        logger = LLMExchangeLogger(self.root, model="test-model", stream=False)
        logger.write_request(
            {
                "model": "test-model",
                "messages": [{"role": "user", "content": "hello"}],
            }
        )
        logger.write_response({"choices": [{"message": {"content": "world"}}]})
        logger.success()

        self.assertIsNotNone(logger.request_path)
        self.assertIsNotNone(logger.request_markdown_path)
        self.assertIsNotNone(logger.response_path)
        self.assertIsNone(logger.markdown_error)
        self.assertRegex(logger.request_path.name, r"^\d{6}_req\.txt$")
        self.assertRegex(logger.request_markdown_path.name, r"^\d{6}_req\.md$")
        self.assertRegex(logger.response_path.name, r"^\d{6}_res\.txt$")
        self.assertEqual(
            logger.request_path.stem.removesuffix("_req"),
            logger.response_path.stem.removesuffix("_res"),
        )
        self.assertEqual(logger.request_path.parent, logger.response_path.parent)
        self.assertEqual("llm_exchanges", logger.request_path.parent.parent.name)
        self.assertRegex(logger.request_path.parent.name, r"^\d{8}_\d{6}(?:_\d{3})?$")

        request_text = logger.request_path.read_text(encoding="utf-8")
        request_markdown = logger.request_markdown_path.read_text(encoding="utf-8")
        response_text = logger.response_path.read_text(encoding="utf-8")
        self.assertIn("hello", request_text)
        self.assertIn("# LLM Request ", request_markdown)
        self.assertIn("- [01 user](#01-user)", request_markdown)
        self.assertIn(
            '<a href="#llm-request-',
            request_markdown,
        )
        self.assertIn("hello", request_markdown)
        self.assertIn("world", response_text)
        self.assertFalse(logger.response_path.with_suffix(".md").exists())
        self.assertIn(f"Session: {logger.request_path.parent.name}", request_text)
        self.assertIn(f"Session: {logger.request_path.parent.name}", response_text)
        self.assertIn("## Status\nsuccess", response_text)

    def test_stream_exchange_logs_raw_chunks_and_text(self):
        first = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    delta=SimpleNamespace(
                        content="hel",
                        reasoning_content=None,
                        reasoning=None,
                    )
                )
            ]
        )
        second = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    delta=SimpleNamespace(
                        content="lo",
                        reasoning_content="think",
                        reasoning=None,
                    )
                )
            ]
        )

        logger = LLMExchangeLogger(self.root, model="test-model", stream=True)
        logger.write_request({"messages": [{"role": "user", "content": "hello"}]})
        self.assertEqual(list(logger.wrap_stream([first, second])), [first, second])

        response_text = logger.response_path.read_text(encoding="utf-8")
        self.assertIn("Raw stream chunks", response_text)
        self.assertIn("## Concatenated content\nhello", response_text)
        self.assertIn("## Concatenated reasoning\nthink", response_text)
        self.assertIn("## Status\nsuccess", response_text)

    @patch(
        "aider.llm_exchanges.render_request_markdown",
        side_effect=RuntimeError("markdown failed"),
    )
    def test_markdown_failure_keeps_raw_logging_enabled(self, _mock_render):
        logger = LLMExchangeLogger(self.root, model="test-model", stream=False)
        logger.write_request(
            {"messages": [{"role": "user", "content": "hello"}]}
        )
        logger.write_response({"choices": [{"message": {"content": "world"}}]})
        logger.success()

        self.assertTrue(logger.enabled)
        self.assertIsNone(logger.request_markdown_path)
        self.assertIsInstance(logger.markdown_error, RuntimeError)
        self.assertTrue(logger.request_path.exists())
        self.assertFalse(logger.request_path.with_suffix(".md").exists())
        self.assertIn("hello", logger.request_path.read_text(encoding="utf-8"))
        self.assertIn(
            "## Status\nsuccess",
            logger.response_path.read_text(encoding="utf-8"),
        )

    def test_same_second_exchanges_use_distinct_pairs(self):
        first = LLMExchangeLogger(self.root, model="test-model", stream=False)
        second = LLMExchangeLogger(self.root, model="test-model", stream=False)

        self.assertNotEqual(first.request_path, second.request_path)
        self.assertNotEqual(first.response_path, second.response_path)
        self.assertEqual(first.request_path.parent, second.request_path.parent)

        first.success()
        second.success()

    def test_model_completion_uses_configured_exchange_root(self):
        from aider import models as models_module

        model = models_module.Model.__new__(models_module.Model)
        model.name = "test-model"
        model.verbose = False
        model.use_temperature = False
        model.extra_params = {}
        model.is_deepseek_r1 = lambda: False
        model.is_ollama = lambda: False

        original_completion = models_module.litellm.completion
        models_module.litellm.completion = lambda **_kwargs: {
            "choices": [{"message": {"content": "logged response"}}]
        }
        configure_llm_exchange_root(self.root)
        try:
            _hash, response = model.send_completion(
                [{"role": "user", "content": "logged request"}],
                functions=None,
                stream=False,
            )
        finally:
            models_module.litellm.completion = original_completion
            configure_llm_exchange_root(None)

        self.assertIn("logged response", str(response))
        exchange_files = list((self.root / "llm_exchanges").rglob("*.txt"))
        self.assertEqual(2, len(exchange_files))
        markdown_files = list((self.root / "llm_exchanges").rglob("*_req.md"))
        self.assertEqual(1, len(markdown_files))
        combined = "\n".join(path.read_text(encoding="utf-8") for path in exchange_files)
        self.assertIn("logged request", combined)
        self.assertIn("logged response", combined)
        self.assertIn(
            "logged request",
            markdown_files[0].read_text(encoding="utf-8"),
        )


if __name__ == "__main__":
    unittest.main()
