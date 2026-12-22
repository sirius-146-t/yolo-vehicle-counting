"""OpenCV visualization for detections, counting line, and count panel."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Optional

import cv2
import numpy as np

from .counter import CountingLine, Point


_COLOR_LINE = (0, 255, 255)
_COLOR_BOX = (0, 200, 0)
_COLOR_POINT = (255, 0, 255)
_COLOR_TEXT = (255, 255, 255)
_COLOR_PANEL = (32, 32, 32)
_COLOR_FLASH = (0, 0, 255)


def draw_overlay(
    frame,
    line: CountingLine,
    detections,
    current_frame: int,
    anchor: str = "bottom_center",
    flash_frames: int = 20,
) -> "object":
    """Draw tracking boxes, the virtual line, crossing flashes, and statistics."""

    annotated = frame.copy()
    height, width = annotated.shape[:2]

    start = line.start.as_int_tuple()
    end = line.end.as_int_tuple()
    cv2.line(annotated, start, end, _COLOR_LINE, 3, cv2.LINE_AA)
    cv2.circle(annotated, start, 6, _COLOR_LINE, -1)
    cv2.circle(annotated, end, 6, _COLOR_LINE, -1)

    for detection in detections:
        x1, y1, x2, y2 = detection.xyxy
        cv2.rectangle(annotated, (x1, y1), (x2, y2), _COLOR_BOX, 2, cv2.LINE_AA)

        label = f"ID {detection.track_id} {detection.class_name} {detection.confidence:.2f}"
        _draw_label(annotated, label, x1, max(20, y1 - 8))

        point = (
            detection.bottom_center
            if anchor == "bottom_center"
            else detection.center
        )
        cv2.circle(annotated, point, 4, _COLOR_POINT, -1)

    for event in line.events:
        age = current_frame - event.frame_index
        if 0 <= age <= flash_frames:
            radius = 8 + int(10 * (1 - age / flash_frames))
            cv2.circle(annotated, (event.x, event.y), radius, _COLOR_FLASH, 3)

    _draw_panel(annotated, line, width, height)
    return annotated


def _draw_label(image, text: str, x: int, y: int) -> None:
    font = cv2.FONT_HERSHEY_SIMPLEX
    scale = 0.55
    thickness = 2
    (text_w, text_h), baseline = cv2.getTextSize(text, font, scale, thickness)
    x2 = min(image.shape[1] - 2, x + text_w + 8)
    y1 = max(0, y - text_h - baseline - 6)
    cv2.rectangle(image, (x, y1), (x2, y), _COLOR_BOX, -1)
    cv2.putText(
        image,
        text,
        (x + 4, y - 4),
        font,
        scale,
        (0, 0, 0),
        thickness,
        cv2.LINE_AA,
    )


def _draw_panel(image, line: CountingLine, width: int, height: int) -> None:
    positive = line.direction_counts[CountingLine.POSITIVE]
    negative = line.direction_counts[CountingLine.NEGATIVE]
    class_text = ", ".join(
        f"{name}:{stats['total']}" for name, stats in line.class_counts.items()
    )
    if not class_text:
        class_text = "vehicles:0"

    lines = [
        f"Total: {line.total_count}",
        f"{line.positive_label}: {positive}",
        f"{line.negative_label}: {negative}",
        class_text,
    ]

    font = cv2.FONT_HERSHEY_SIMPLEX
    scale = 0.62
    thickness = 2
    padding = 12
    line_height = 28
    panel_w = min(width - 20, 430)
    panel_h = padding * 2 + line_height * len(lines)

    cv2.rectangle(
        image,
        (10, 10),
        (10 + panel_w, 10 + panel_h),
        _COLOR_PANEL,
        -1,
    )
    cv2.rectangle(
        image,
        (10, 10),
        (10 + panel_w, 10 + panel_h),
        _COLOR_LINE,
        1,
    )

    y = 10 + padding + 4
    if any(ord(char) > 127 for text in lines for char in text):
        if _draw_texts_with_pil(image, lines, 10 + padding, y, line_height):
            return

    for index, text in enumerate(lines):
        color = _COLOR_LINE if index == 0 else _COLOR_TEXT
        cv2.putText(
            image,
            text[:70],
            (10 + padding, y + 16 + index * line_height),
            font,
            scale,
            color,
            thickness,
            cv2.LINE_AA,
        )


def _find_cjk_font() -> Optional[str]:
    candidates = [
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    ]
    for path in candidates:
        if Path(path).exists():
            return path
    return None


def _draw_texts_with_pil(
    image,
    lines,
    x: int,
    y: int,
    line_height: int,
) -> bool:
    font_path = _find_cjk_font()
    if font_path is None:
        return False

    try:
        from PIL import Image, ImageDraw, ImageFont

        pil_image = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(pil_image)
        font = ImageFont.truetype(font_path, 21)

        for index, text in enumerate(lines):
            bgr_color = _COLOR_LINE if index == 0 else _COLOR_TEXT
            rgb_color = (bgr_color[2], bgr_color[1], bgr_color[0])
            draw.text(
                (x, y + index * line_height),
                text[:70],
                font=font,
                fill=rgb_color,
            )

        image[:] = cv2.cvtColor(np.asarray(pil_image), cv2.COLOR_RGB2BGR)
        return True
    except Exception:
        return False
