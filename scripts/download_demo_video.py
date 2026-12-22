"""Download a small public traffic video used by the default demo command."""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

URL = (
    "https://github.com/SiddharthUchil/Vehicle-Counting-YOLOv8-DeepSORT/"
    "raw/HEAD/test.mp4"
)
OUTPUT = Path(__file__).resolve().parents[1] / "data" / "videos" / "traffic.mp4"


def main() -> int:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    if OUTPUT.exists() and OUTPUT.stat().st_size > 100_000:
        print(f"Already exists: {OUTPUT}")
        return 0

    print(f"Downloading: {URL}")
    print(f"Saving to: {OUTPUT}")
    try:
        urllib.request.urlretrieve(URL, OUTPUT)
    except Exception as exc:
        print(f"Download failed: {exc}", file=sys.stderr)
        return 1

    print(f"Done, size: {OUTPUT.stat().st_size / 1024 / 1024:.2f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
