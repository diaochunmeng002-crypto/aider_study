import tempfile
import unittest
from pathlib import Path

from aider.llm_exchange_markdown import (
    render_request_markdown,
    request_markdown_path,
    write_request_markdown,
)


class TestLLMExchangeMarkdown(unittest.TestCase):
    def render(self, payload):
        return render_request_markdown(
            payload,
            exchange_id="000001",
            timestamp="2026-12-18T21:15:31+08:00",
            session="20261218_211531",
            model="openai/deepseek-flash",
            stream=True,
            raw_filename="000001_req.txt",
        )

    def test_renders_metadata_overview_and_full_messages(self):
        payload = {
            "temperature": 0,
            "timeout": 600,
            "messages": [
                {"role": "system", "content": "line one\nline two"},
                {"role": "user", "content": "hello world"},
            ],
        }

        markdown = self.render(payload)

        self.assertIn("# LLM Request 000001", markdown)
        self.assertIn("- Timestamp: `2026-12-18T21:15:31+08:00`", markdown)
        self.assertIn("- Session: `20261218_211531`", markdown)
        self.assertIn("- Temperature: `0`", markdown)
        self.assertIn("- Timeout: `600`", markdown)
        self.assertIn("- Raw payload: [000001_req.txt](000001_req.txt)", markdown)
        self.assertIn("- [01 system](#01-system) — 17 chars / 2 lines", markdown)
        self.assertIn("- [02 user](#02-user) — 11 chars / 1 line", markdown)
        self.assertIn(
            '## <a href="#llm-request-000001" title="返回顶部"><small>↑</small></a>'
            "&nbsp;01 system",
            markdown,
        )
        self.assertIn("line one\nline two", markdown)
        self.assertNotIn("line one\\nline two", markdown)
        self.assertTrue(markdown.endswith("\n"))

    def test_uses_dynamic_fence_for_embedded_backticks(self):
        content = "before\n````text\ninside\n````\nafter"
        markdown = self.render(
            {"messages": [{"role": "assistant", "content": content}]}
        )

        self.assertIn("`````text\nbefore", markdown)
        self.assertIn("````text\ninside\n````\nafter\n`````", markdown)

    def test_renders_multimodal_content_without_base64_blob(self):
        data_url = "data:image/png;base64,AAAA"
        markdown = self.render(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "Image file: shot.png"},
                            {
                                "type": "image_url",
                                "image_url": {"url": data_url, "detail": "high"},
                            },
                        ],
                    }
                ]
            }
        )

        self.assertIn("Image file: shot.png", markdown)
        self.assertIn(
            f"[image: data:image/png;base64, {len(data_url)} chars, detail=high]",
            markdown,
        )
        self.assertNotIn("base64,AAAA", markdown)

    def test_renders_tool_calls_and_function_call(self):
        markdown = self.render(
            {
                "messages": [
                    {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_1",
                                "type": "function",
                                "function": {"name": "read_file"},
                            }
                        ],
                        "function_call": {"name": "legacy_tool"},
                    }
                ]
            }
        )

        self.assertIn("Tool calls:", markdown)
        self.assertIn('"name": "read_file"', markdown)
        self.assertIn("Function call:", markdown)
        self.assertIn('"name": "legacy_tool"', markdown)

    def test_write_request_markdown_uses_matching_filename(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            request_path = Path(temp_dir) / "000007_req.txt"
            written = write_request_markdown(request_path, "# rendered\n")

            self.assertEqual(
                request_markdown_path(request_path),
                Path(temp_dir) / "000007_req.md",
            )
            self.assertEqual(written, request_markdown_path(request_path))
            self.assertEqual("# rendered\n", written.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
