"""Wait for another run's marker - and FAIL when the producer is gone instead of sleeping through the night.

Why (owner, 05/12): a chain waited on `C:/ares/tmp/engine_vs_exploiter/verdict.json`, a file whose producer had been killed
an hour earlier. It would have slept until morning and reported nothing. A waiter without a timeout is a silent no-op of the
QUEUE: the pipeline looks alive, the log is quiet, and the work is lost. The same night a second chain waited on a verdict
from a run that was killed too, so the pattern was not a one-off.

A marker is accepted only when it is a valid JSON object with the expected keys - a half-written file or a different file at
the same path is not a verdict. When a producer log is given, an untouched log for `stale_minutes` means the producer is not
running, and the waiting stops immediately with a message that names both paths.

    from wait_for import wait
    verdict = wait("C:/ares/tmp/x/verdict.json", minutes=240, producer="C:/ares/tmp/x.log", keys=("verdict",))
"""
import json
import os
import time


def wait(path, minutes=120, producer="", stale_minutes=30, keys=("verdict",), poll_seconds=30, clock=time):
    """Return the parsed marker, or raise SystemExit with a diagnostic. Never returns an unvalidated file."""
    if minutes <= 0:
        raise SystemExit(f"wait_for: minutes must be positive, got {minutes}")
    deadline = clock.time() + minutes * 60
    while True:
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as handle:
                    blob = json.load(handle)
            except (OSError, ValueError) as error:
                # A file that exists but cannot be read as JSON is not a verdict; fail now rather than spin.
                raise SystemExit(f"wait_for: {path} exists but is not a valid JSON marker ({error})")
            missing = [key for key in keys if key not in blob]
            if missing:
                raise SystemExit(f"wait_for: {path} is missing {missing} - not a verdict of this design")
            return blob
        if producer and os.path.exists(producer):
            age = (clock.time() - os.path.getmtime(producer)) / 60.0
            if age > stale_minutes:
                raise SystemExit(
                    f"wait_for: no {path}, and {producer} has not been touched for {age:.0f} min "
                    f"(limit {stale_minutes}) - the producer is not running, so waiting is pointless")
        if clock.time() >= deadline:
            raise SystemExit(f"wait_for: no {path} after {minutes} min - refusing to sleep through the night; "
                             f"check the producer by hand")
        clock.sleep(poll_seconds)
