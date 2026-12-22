import unittest

from vehicle_counter.counter import CountingLine, Point


class CountingLineTest(unittest.TestCase):
    def setUp(self):
        self.line = CountingLine(
            Point(0, 100),
            Point(200, 100),
            positive_label="down",
            negative_label="up",
        )

    def test_positive_crossing_is_counted_once(self):
        self.assertIsNone(
            self.line.update(1, Point(50, 90), "car", 0, 0.0)
        )
        event = self.line.update(1, Point(50, 110), "car", 1, 0.04)

        self.assertIsNotNone(event)
        self.assertEqual(event.direction, CountingLine.POSITIVE)
        self.assertEqual(event.track_id, 1)
        self.assertEqual(event.class_name, "car")
        self.assertEqual(self.line.total_count, 1)
        self.assertEqual(self.line.direction_counts["positive"], 1)

        # The same tracked ID must not be counted again when moving back.
        self.line.update(1, Point(50, 90), "car", 2, 0.08)
        self.assertEqual(self.line.total_count, 1)

    def test_negative_crossing(self):
        self.line.update(2, Point(80, 120), "bus", 0, 0.0)
        event = self.line.update(2, Point(80, 80), "bus", 1, 0.04)

        self.assertIsNotNone(event)
        self.assertEqual(event.direction, CountingLine.NEGATIVE)
        self.assertEqual(self.line.direction_counts["negative"], 1)
        self.assertEqual(self.line.class_counts["bus"]["total"], 1)

    def test_crossing_outside_line_segment_is_ignored(self):
        self.line.update(3, Point(300, 90), "car", 0, 0.0)
        event = self.line.update(3, Point(300, 110), "car", 1, 0.04)

        self.assertIsNone(event)
        self.assertEqual(self.line.total_count, 0)

    def test_summary_contains_label_and_event(self):
        self.line.update(4, Point(60, 90), "truck", 0, 0.0)
        self.line.update(4, Point(60, 110), "truck", 1, 0.04)

        summary = self.line.summary()
        self.assertEqual(summary["total"], 1)
        self.assertEqual(summary["directions"]["positive"]["label"], "down")
        self.assertEqual(summary["by_class"]["truck"]["positive"], 1)
        self.assertEqual(len(summary["events"]), 1)


if __name__ == "__main__":
    unittest.main()
