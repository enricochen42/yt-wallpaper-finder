"""
Unit tests for YouTube Wallpaper Finder core utilities, models, config, and link parsing.
"""

import io
import unittest
from pathlib import Path
from PIL import Image

from wallpaper_scraper.core.config import ScraperConfig
from wallpaper_scraper.core.models import ImageCandidate
from wallpaper_scraper.core.image_utils import (
    sanitize_filename,
    inspect_image_bytes,
    calculate_aspect_ratio_score,
)
from wallpaper_scraper.extractors.description_parser import DescriptionLinkResolver


class TestImageUtils(unittest.TestCase):
    def test_sanitize_filename_removes_illegal_chars_and_normalizes(self):
        raw = 'Lofi Girl: Chill Beats / 24/7? <Café> "Live"!'
        sanitized = sanitize_filename(raw)
        self.assertNotIn("/", sanitized)
        self.assertNotIn(":", sanitized)
        self.assertNotIn("?", sanitized)
        self.assertIn("Cafe", sanitized)

    def test_sanitize_filename_empty_fallback(self):
        self.assertEqual(sanitize_filename("///???***"), "wallpaper")

    def test_sanitize_filename_truncates_to_max_length(self):
        long_name = "a" * 120
        self.assertEqual(len(sanitize_filename(long_name, max_length=50)), 50)

    def test_inspect_image_bytes_valid_png(self):
        buf = io.BytesIO()
        Image.new("RGB", (320, 180), color="navy").save(buf, format="PNG")
        result = inspect_image_bytes(buf.getvalue())
        self.assertEqual(result, (320, 180, "PNG"))

    def test_inspect_image_bytes_invalid(self):
        self.assertIsNone(inspect_image_bytes(b"not an image"))

    def test_calculate_aspect_ratio_score(self):
        self.assertEqual(calculate_aspect_ratio_score(3840, 2160), 1.0)  # 16:9
        self.assertEqual(calculate_aspect_ratio_score(2560, 1600), 1.0)  # 16:10
        self.assertEqual(calculate_aspect_ratio_score(3440, 1440), 1.0)  # 21:9
        self.assertEqual(calculate_aspect_ratio_score(1080, 1920), 0.4)  # Portrait
        self.assertEqual(calculate_aspect_ratio_score(0, 1080), 0.0)     # Zero width


class TestModelsAndConfig(unittest.TestCase):
    def test_image_candidate_pixels_and_labels(self):
        c4k = ImageCandidate(
            url="https://example.com/4k.png",
            source_name="Test",
            source_type="reverse_search",
            width=3840,
            height=2160,
        )
        self.assertEqual(c4k.total_pixels, 3840 * 2160)
        self.assertEqual(c4k.resolution_label, "3840x2160 (4K UHD)")

        c8k = ImageCandidate(
            url="https://example.com/8k.png",
            source_name="Test",
            source_type="reverse_search",
            width=7680,
            height=4320,
        )
        self.assertEqual(c8k.resolution_label, "7680x4320 (8K UHD)")

        c_unknown = ImageCandidate(
            url="https://example.com/unknown.png",
            source_name="Test",
            source_type="reverse_search",
        )
        self.assertEqual(c_unknown.total_pixels, 0)
        self.assertEqual(c_unknown.resolution_label, "Unknown")

    def test_scraper_config_defaults(self):
        cfg = ScraperConfig()
        self.assertEqual(cfg.output_dir, Path("./wallpapers"))
        self.assertEqual(cfg.min_width, 1280)
        self.assertEqual(cfg.min_height, 720)
        self.assertTrue(cfg.allow_fallback)
        self.assertEqual(cfg.enabled_engines, ["bing", "google", "saucenao", "yandex"])


class TestDescriptionLinkResolver(unittest.TestCase):
    def setUp(self):
        self.resolver = DescriptionLinkResolver()

    def test_extract_links_deduplicates_and_strips_punctuation(self):
        text = (
            "Artwork: https://wallhaven.cc/w/abc123). "
            "Mirror: https://wallhaven.cc/w/abc123 "
            "Photo: https://unsplash.com/photos/xyz-789,"
        )
        links = self.resolver.extract_links_from_text(text)
        self.assertEqual(
            links,
            [
                "https://wallhaven.cc/w/abc123",
                "https://unsplash.com/photos/xyz-789",
            ],
        )

    def test_extract_links_empty(self):
        self.assertEqual(self.resolver.extract_links_from_text(""), [])

    def test_resolve_unsplash(self):
        candidate = self.resolver.resolve_unsplash("https://unsplash.com/photos/my_photo-123")
        self.assertIsNotNone(candidate)
        self.assertEqual(
            candidate.url,
            "https://images.unsplash.com/photo-my_photo-123?q=100&w=3840&auto=format&fit=crop",
        )
        self.assertEqual(candidate.width, 3840)


if __name__ == "__main__":
    unittest.main()
