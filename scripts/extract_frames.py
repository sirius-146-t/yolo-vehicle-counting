"""Extract representative frames from a video for line calibration and reports."""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--output-dir", default="outputs/frames")
    parser.add_argument("--count", type=int, default=6)
    parser.add_argument("--frames", default="", help="Comma-separated frame indices to extract.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    source = Path(args.source)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    capture = cv2.VideoCapture(str(source))
    if not capture.isOpened():
        raise RuntimeError(f"Cannot open {source}")

    total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"frames={total}, fps={fps:.2f}, size={width}x{height}")

    if args.frames.strip():
        indexes = [int(value.strip()) for value in args.frames.split(",") if value.strip()]
    else:
        indexes = [int(i * max(0, total - 1) / max(1, args.count - 1)) for i in range(args.count)]
    saved = []
    for index in indexes:
        capture.set(cv2.CAP_PROP_POS_FRAMES, index)
        ok, frame = capture.read()
        if not ok:
            continue
        path = output_dir / f"frame_{index:05d}.jpg"
        cv2.imwrite(str(path), frame)
        saved.append(path)
        print(path)

    capture.release()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
