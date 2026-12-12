"""A waiter must fail when its producer is gone (05/12: a chain slept on a verdict whose run had been killed).

Three properties, each of which was missing from the inline loops the chains used:
  * a marker is only accepted when it parses and carries the expected keys (a half-written file is not a verdict);
  * a producer log that stops being written for `stale_minutes` fails the wait immediately;
  * a deadline fails the wait instead of sleeping forever.
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import wait_for  # noqa: E402


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class WaitForTest(unittest.TestCase):

    def test_a_valid_marker_is_returned(self):
        with tempfile.TemporaryDirectory() as root:
            marker = os.path.join(root, "verdict.json")
            with open(marker, "w", encoding="utf-8") as handle:
                handle.write('{"verdict": "ACCEPT", "score": 0.53}')
            blob = wait_for.wait(marker, minutes=1, clock=FakeClock())
        self.assertEqual(blob["verdict"], "ACCEPT")

    def test_a_half_written_marker_is_refused(self):
        with tempfile.TemporaryDirectory() as root:
            marker = os.path.join(root, "verdict.json")
            with open(marker, "w", encoding="utf-8") as handle:
                handle.write('{"verdict": "ACC')
            with self.assertRaises(SystemExit) as caught:
                wait_for.wait(marker, minutes=1, clock=FakeClock())
        self.assertIn("not a valid JSON marker", str(caught.exception))

    def test_a_marker_without_the_expected_keys_is_refused(self):
        with tempfile.TemporaryDirectory() as root:
            marker = os.path.join(root, "verdict.json")
            with open(marker, "w", encoding="utf-8") as handle:
                handle.write('{"something": 1}')
            with self.assertRaises(SystemExit):
                wait_for.wait(marker, minutes=1, keys=("verdict",), clock=FakeClock())

    def test_a_stale_producer_fails_the_wait(self):
        with tempfile.TemporaryDirectory() as root:
            producer = os.path.join(root, "chain.log")
            with open(producer, "w", encoding="utf-8") as handle:
                handle.write("the last line\n")
            clock = FakeClock()
            # the log's mtime is real time, clock.time() is synthetic: make the log look old by touching it into the past
            os.utime(producer, (clock.time() - 3600, clock.time() - 3600))
            with self.assertRaises(SystemExit) as caught:
                wait_for.wait(os.path.join(root, "verdict.json"), minutes=10, producer=producer, stale_minutes=30,
                              clock=clock)
        self.assertIn("the producer is not running", str(caught.exception))

    def test_the_deadline_fails_instead_of_sleeping(self):
        with tempfile.TemporaryDirectory() as root:
            clock = FakeClock()
            with self.assertRaises(SystemExit) as caught:
                wait_for.wait(os.path.join(root, "never.json"), minutes=1, clock=clock, poll_seconds=30)
        self.assertIn("refusing to sleep through the night", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
