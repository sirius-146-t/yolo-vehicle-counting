"""Command-line entry point for the YOLO vehicle counting system."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import List, Optional

import cv2

from .counter import CountingLine, Point
from .detector import YoloVehicleTracker
from .visualization import draw_overlay


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Vehicle directional counting system based on YOLO tracking."
    )
    parser.add_argument(
        "--source",
        required=True,
        help="Video file path, RTSP/HTTP stream, or webcam index such as 0.",
    )
    parser.add_argument(
        "--weights",
        default="yolov8n.pt",
        help="YOLO weights, for example yolov8n.pt, yolov8s.pt, or a custom .pt.",
    )
    parser.add_argument(
        "--line",
        default="0.05,0.65,0.95,0.65",
        help="Counting line x1,y1,x2,y2. Normalized [0,1] by default.",
    )
    parser.add_argument(
        "--pixel-coordinates",
        action="store_true",
        help="Treat --line coordinates as pixel coordinates instead of normalized.",
    )
    parser.add_argument("--conf", type=float, default=0.35, help="Detection confidence threshold.")
    parser.add_argument("--iou", type=float, default=0.5, help="NMS IoU threshold.")
    parser.add_argument("--device", default=None, help="CPU/GPU device, for example cpu or 0.")
    parser.add_argument("--tracker", default="bytetrack.yaml", help="YOLO tracker config.")
    parser.add_argument(
        "--classes",
        default="car,motorcycle,bus,truck",
        help="Comma-separated COCO vehicle classes to count.",
    )
    parser.add_argument(
        "--anchor",
        choices=("bottom_center", "center"),
        default="bottom_center",
        help="Track point used for line crossing.",
    )
    parser.add_argument("--max-frames", type=int, default=0, help="Process only first N frames; 0 means all.")
    parser.add_argument("--output", default="outputs/count_result.mp4", help="Annotated output video.")
    parser.add_argument("--csv", default="outputs/events.csv", help="Crossing event CSV path.")
    parser.add_argument("--json", default="outputs/summary.json", help="Final summary JSON path.")
    parser.add_argument("--no-video", action="store_true", help="Do not save annotated video.")
    parser.add_argument("--display", action="store_true", help="Show a live OpenCV window.")
    parser.add_argument("--positive-label", default="positive", help="Display label for positive crossing direction.")
    parser.add_argument("--negative-label", default="negative", help="Display label for negative crossing direction.")
    return parser.parse_args(argv)


def parse_line(
    line_text: str,
    width: int,
    height: int,
    normalized: bool,
) -> tuple[Point, Point]:
    try:
        values = [float(value.strip()) for value in line_text.split(",")]
    except ValueError as exc:
        raise ValueError("--line must contain four comma-separated numbers.") from exc

    if len(values) != 4:
        raise ValueError("--line must be x1,y1,x2,y2.")

    x1, y1, x2, y2 = values
    if normalized:
        if not all(0.0 <= value <= 1.0 for value in values):
            raise ValueError("Normalized line coordinates must be in [0, 1]. Use --pixel-coordinates for pixels.")
        x1 *= width
        x2 *= width
        y1 *= height
        y2 *= height

    return Point(x1, y1), Point(x2, y2)


def open_capture(source: str):
    try:
        source_value = int(source)
    except ValueError:
        source_value = source
        if not str(source).startswith(("rtsp://", "http://", "https://")) and not Path(source).exists():
            raise FileNotFoundError(f"Video source does not exist: {source}")

    capture = cv2.VideoCapture(source_value)
    if not capture.isOpened():
        raise RuntimeError(f"Cannot open video source: {source}")
    return capture


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)

    capture = open_capture(args.source)
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = capture.get(cv2.CAP_PROP_FPS)
    if not fps or fps != fps or fps <= 0:
        fps = 25.0

    start, end = parse_line(
        args.line,
        width,
        height,
        normalized=not args.pixel_coordinates,
    )
    counting_line = CountingLine(
        start=start,
        end=end,
        positive_label=args.positive_label,
        negative_label=args.negative_label,
    )

    class_names = [name.strip() for name in args.classes.split(",") if name.strip()]
    class_ids = YoloVehicleTracker.normalize_class_names(class_names)
    tracker = YoloVehicleTracker(
        weights=args.weights,
        confidence=args.conf,
        iou_threshold=args.iou,
        device=args.device,
        tracker=args.tracker,
        classes=class_ids,
    )

    csv_path = Path(args.csv)
    json_path = Path(args.json)
    output_path = Path(args.output)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)

    video_writer = None
    if not args.no_video:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        codec = "mp4v" if output_path.suffix.lower() == ".mp4" else "XVID"
        fourcc = cv2.VideoWriter_fourcc(*codec)
        video_writer = cv2.VideoWriter(
            str(output_path), fourcc, fps, (width, height)
        )
        if not video_writer.isOpened():
            raise RuntimeError(f"Cannot create output video: {output_path}")

    csv_file = csv_path.open("w", newline="", encoding="utf-8-sig")
    csv_writer = csv.DictWriter(
        csv_file,
        fieldnames=[
            "time_sec",
            "frame_index",
            "track_id",
            "class_name",
            "direction",
            "direction_label",
            "x",
            "y",
        ],
    )
    csv_writer.writeheader()

    frame_index = 0
    processed_frames = 0

    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if args.max_frames and frame_index >= args.max_frames:
                break

            timestamp_sec = frame_index / fps
            detections = tracker.track(frame)

            for detection in detections:
                point = (
                    detection.bottom_center
                    if args.anchor == "bottom_center"
                    else detection.center
                )
                event = counting_line.update(
                    track_id=detection.track_id,
                    point=Point(*point),
                    class_name=detection.class_name,
                    frame_index=frame_index,
                    timestamp_sec=timestamp_sec,
                )
                if event is not None:
                    csv_writer.writerow(
                        {
                            "time_sec": event.timestamp_sec,
                            "frame_index": event.frame_index,
                            "track_id": event.track_id,
                            "class_name": event.class_name,
                            "direction": event.direction,
                            "direction_label": counting_line.direction_label(event.direction),
                            "x": event.x,
                            "y": event.y,
                        }
                    )
                    csv_file.flush()

            annotated = draw_overlay(
                frame,
                counting_line,
                detections,
                current_frame=frame_index,
                anchor=args.anchor,
            )

            if video_writer is not None:
                video_writer.write(annotated)

            if args.display:
                cv2.imshow("YOLO Vehicle Counter", annotated)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

            processed_frames += 1
            frame_index += 1
            if processed_frames % 100 == 0:
                print(
                    f"Processed {processed_frames} frames, "
                    f"counted {counting_line.total_count} vehicles."
                )
    finally:
        capture.release()
        if video_writer is not None:
            video_writer.release()
        csv_file.close()
        if args.display:
            cv2.destroyAllWindows()

    summary = counting_line.summary()
    summary.update(
        {
            "source": str(args.source),
            "weights": args.weights,
            "frames_processed": processed_frames,
            "fps": fps,
            "width": width,
            "height": height,
            "anchor": args.anchor,
            "csv_path": str(csv_path),
            "annotated_video": None if args.no_video else str(output_path),
        }
    )
    json_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"Done. Total counted: {counting_line.total_count}")
    print(f"Event CSV: {csv_path}")
    print(f"Summary JSON: {json_path}")
    if not args.no_video:
        print(f"Annotated video: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
