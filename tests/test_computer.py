import unittest

from jarvis.computer import map_screenshot_point


class ScreenshotCoordinateTests(unittest.TestCase):
    def test_maps_scaled_screenshot_coordinates_to_physical_screen(self):
        self.assertEqual(
            map_screenshot_point(800, 450, (1600, 900), (1920, 1080)),
            (960, 540),
        )

    def test_keeps_coordinates_when_screenshot_is_full_size(self):
        self.assertEqual(
            map_screenshot_point(400, 300, (800, 600), (800, 600)),
            (400, 300),
        )

    def test_rejects_coordinates_outside_screenshot(self):
        with self.assertRaises(ValueError):
            map_screenshot_point(1600, 900, (1600, 900), (1920, 1080))


if __name__ == "__main__":
    unittest.main()
