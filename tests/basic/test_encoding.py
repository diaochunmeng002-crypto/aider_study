import os
import sys
import unittest
from contextlib import ExitStack
from unittest import mock

from aider.encoding import configure_utf8_stdio


class FakeStream:
    def __init__(self):
        self.calls = []

    def reconfigure(self, **kwargs):
        self.calls.append(kwargs)


class TestEncoding(unittest.TestCase):
    def test_configures_utf8_streams_and_environment(self):
        stdout = FakeStream()
        stderr = FakeStream()
        with ExitStack() as stack:
            stack.enter_context(mock.patch.object(sys, "stdout", stdout))
            stack.enter_context(mock.patch.object(sys, "stderr", stderr))
            stack.enter_context(mock.patch.dict(os.environ, {}, clear=False))
            os.environ.pop("PYTHONIOENCODING", None)
            os.environ.pop("PYTHONUTF8", None)

            configure_utf8_stdio()

            self.assertEqual(os.environ["PYTHONIOENCODING"], "utf-8")
            self.assertEqual(os.environ["PYTHONUTF8"], "1")
            self.assertEqual(
                stdout.calls,
                [{"encoding": "utf-8", "errors": "replace"}],
            )
            self.assertEqual(
                stderr.calls,
                [{"encoding": "utf-8", "errors": "replace"}],
            )


if __name__ == "__main__":
    unittest.main()
