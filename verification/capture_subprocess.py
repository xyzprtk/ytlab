"""Capture the yt-dlp subprocess commands used for comments and frame sampling.

Runs with no network: subprocess.run is replaced by a recorder. Confirms that
--cookies is present when YTLAB_COOKIES is set, and absent when it is not.
The cookie value is never printed, only its presence.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ytlab import classify  # noqa: E402
from ytlab import core  # noqa: E402

CAPTURED: dict[str, list] = {}


class FakeProcess:
    returncode = 1
    stdout = ""
    stderr = "not really run"


def fake_run(command, **kwargs):
    module = "comments" if "--write-comments" in command else "frames"
    CAPTURED[module] = command
    return FakeProcess()


def main() -> None:
    cookies = "/tmp/opencode/fake-cookies.txt"
    os.environ["YTLAB_COOKIES"] = cookies
    core.subprocess.run = fake_run
    classify.subprocess.run = fake_run

    client = core.Ytlab(cache_dir="/tmp/opencode/ytlab-subprocess-check")
    classifier = classify.Classifier(client)

    for label, call in (
        ("comments", lambda: client.get_video_comments("dQw4w9WgXcQ", limit=5)),
        ("frames", lambda: classifier.frame_stats("dQw4w9WgXcQ", seconds=2)),
    ):
        try:
            call()
        except Exception as exc:  # noqa: BLE001 - expected: subprocess is faked
            print(f"{label}: call raised {type(exc).__name__} (expected, subprocess faked)")
        command = CAPTURED.get(module(label), [])
        flags = [part for part in command if part in ("--cookies",)]
        value = command[command.index("--cookies") + 1] if "--cookies" in command else None
        print(f"{label}: --cookies present={bool(flags)} value_matches_env={value == cookies}")
        if not flags:
            print(f"{label}: command was {command}")

    # Now unset and confirm --cookies is absent.
    del os.environ["YTLAB_COOKIES"]
    client2 = core.Ytlab(cache_dir="/tmp/opencode/ytlab-subprocess-check")
    classifier2 = classify.Classifier(client2)
    CAPTURED.clear()
    for label, call in (
        ("comments", lambda: client2.get_video_comments("dQw4w9WgXcQ", limit=5)),
        ("frames", lambda: classifier2.frame_stats("dQw4w9WgXcQ", seconds=2)),
    ):
        try:
            call()
        except Exception as exc:  # noqa: BLE001 - expected: subprocess is faked
            print(f"{label}: call raised {type(exc).__name__} (expected, subprocess faked)")
        command = CAPTURED.get(module(label), [])
        print(f"{label} (no YTLAB_COOKIES): --cookies present={'--cookies' in command}")


def module(label: str) -> str:
    return label


if __name__ == "__main__":
    main()
