import io
import os
import socket
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cli import main as cli_main


def run_cli(argv):
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return cli_main(argv)


class TestCli(unittest.TestCase):
    def test_check_passes(self):
        self.assertEqual(run_cli(["check"]), 0)

    def test_report_ok(self):
        self.assertEqual(run_cli(["report"]), 0)
        self.assertEqual(run_cli(["report", "--k", "2"]), 0)
        self.assertEqual(
            run_cli(["report", "--trace-type", "wrong_then_fixed"]), 0)

    def test_check_missing_input_is_error_2(self):
        self.assertEqual(
            run_cli(["check", "--input", "/tmp/no-such-early-stop-xyz.json"]), 2)

    def test_demo_ok(self):
        self.assertEqual(run_cli(["demo"]), 0)


class TestNoNetwork(unittest.TestCase):
    def test_report_builds_with_sockets_blocked(self):
        real = socket.socket

        def blocked(*a, **k):
            raise AssertionError("network use is forbidden")

        socket.socket = blocked
        try:
            from reasoning_early_stop.report import build_report
            r = build_report()
            self.assertIn("by_k", r)
        finally:
            socket.socket = real


if __name__ == "__main__":
    unittest.main()
