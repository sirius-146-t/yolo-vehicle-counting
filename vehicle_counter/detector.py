"""YOLO-based vehicle detection and multi-object tracking wrapper."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence, Tuple

# COCO class IDs used by Ultralytics YOLO.
COCO_VEHICLE_CLASSES = {
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}


@dataclass(frozen=True)
class Detection:
    track_id: int
    class_id: int
    class_name: str
    confidence: float
    xyxy: Tuple[int, int, int, int]
    center: Tuple[int, int]
    bottom_center: Tuple[int, int]


class YoloVehicleTracker:
    """Detect vehicles and keep stable track IDs with YOLO built-in trackers."""

    def __init__(
        self,
        weights: str = "yolov8n.pt",
        confidence: float = 0.35,
        iou_threshold: float = 0.5,
        device: Optional[str] = None,
        tracker: str = "bytetrack.yaml",
        classes: Optional[Sequence[int]] = None,
    ) -> None:
        try:
            from ultralytics import YOLO
        except ImportError as exc:  # pragma: no cover - depends on environment
            raise ImportError(
                "Ultralytics is not installed. Run: pip install ultralytics"
            ) from exc

        self.weights = weights
        self.confidence = confidence
        self.iou_threshold = iou_threshold
        self.device = device
        self.tracker = tracker
        self.class_ids = list(classes) if classes is not None else list(COCO_VEHICLE_CLASSES)
        self.model = YOLO(weights)

    @staticmethod
    def normalize_class_names(names: Optional[Iterable[str]]) -> List[int]:
        """Convert CLI class names such as ``car,bus`` into COCO IDs."""

        if names is None:
            return list(COCO_VEHICLE_CLASSES)

        wanted = {name.strip().lower() for name in names if name.strip()}
        if not wanted:
            return list(COCO_VEHICLE_CLASSES)

        name_to_id = {name: class_id for class_id, name in COCO_VEHICLE_CLASSES.items()}
        unknown = sorted(name for name in wanted if name not in name_to_id)
        if unknown:
            raise ValueError(
                f"Unsupported vehicle classes: {', '.join(unknown)}. "
                f"Supported: {', '.join(name_to_id)}"
            )
        return [name_to_id[name] for name in wanted]

    def track(self, frame) -> List[Detection]:
        """Run tracking on one BGR frame and return vehicle detections."""

        results = self.model.track(
            frame,
            persist=True,
            conf=self.confidence,
            iou=self.iou_threshold,
            device=self.device,
            classes=self.class_ids,
            tracker=self.tracker,
            verbose=False,
        )

        if not results:
            return []

        result = results[0]
        boxes = getattr(result, "boxes", None)
        if boxes is None or getattr(boxes, "id", None) is None:
            return []

        track_ids = boxes.id.cpu().numpy().astype(int)
        class_ids = boxes.cls.cpu().numpy().astype(int)
        confidences = boxes.conf.cpu().numpy()
        xyxy_values = boxes.xyxy.cpu().numpy()
        names = result.names

        detections: List[Detection] = []
        for track_id, class_id, confidence, xyxy in zip(
            track_ids, class_ids, confidences, xyxy_values
        ):
            x1, y1, x2, y2 = (int(round(v)) for v in xyxy)
            center_x = int(round((x1 + x2) / 2))
            center_y = int(round((y1 + y2) / 2))
            bottom_y = y2
            class_name = self._class_name(names, int(class_id))

            detections.append(
                Detection(
                    track_id=int(track_id),
                    class_id=int(class_id),
                    class_name=class_name,
                    confidence=float(confidence),
                    xyxy=(x1, y1, x2, y2),
                    center=(center_x, center_y),
                    bottom_center=(center_x, bottom_y),
                )
            )

        return detections

    @staticmethod
    def _class_name(names, class_id: int) -> str:
        if isinstance(names, dict):
            return str(names.get(class_id, class_id))
        if names is not None and 0 <= class_id < len(names):
            return str(names[class_id])
        return str(class_id)
