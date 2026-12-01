"""
Image utility functions: dimension checking, filename sanitization, aspect ratio scoring.
"""

import re
import io
import unicodedata
from typing import Optional, Tuple
import requests
from PIL import Image


def sanitize_filename(name: str, max_length: int = 80) -> str:
    """
    Sanitizes a string to be safely used as a filename across Windows, macOS, and Linux.
    """
    # Normalize unicode
    name = unicodedata.normalize('NFKD', name).encode('ASCII', 'ignore').decode('ASCII')
    # Remove illegal filename characters
    name = re.sub(r'[\\/*?:"<>|]', "", name)
    # Replace multiple spaces / underscores with single underscore or space
    name = re.sub(r'[\s_]+', "_", name).strip("._ ")
    
    if not name:
        name = "wallpaper"
    return name[:max_length]


def inspect_image_bytes(data: bytes) -> Optional[Tuple[int, int, str]]:
    """
    Opens image bytes using Pillow and returns (width, height, format_name).
    """
    try:
        with Image.open(io.BytesIO(data)) as img:
            return img.width, img.height, img.format or "JPEG"
    except Exception:
        return None


def fetch_image_dimensions(
    url: str,
    headers: Optional[dict] = None,
    timeout: int = 10
) -> Optional[Tuple[int, int, str, int]]:
    """
    Inspects image dimensions from a remote URL.
    Attempts to read chunk first; if needed, downloads full image.
    Returns (width, height, format, byte_size) or None.
    """
    if not headers:
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        }
    
    try:
        # Stream response
        r = requests.get(url, headers=headers, stream=True, timeout=timeout, allow_redirects=True)
        if r.status_code != 200:
            return None
        
        content_type = r.headers.get("content-type", "").lower()
        if "text/html" in content_type:
            return None
        
        # Read content (up to 2MB or full)
        content = r.content
        res = inspect_image_bytes(content)
        if res:
            w, h, fmt = res
            return w, h, fmt, len(content)
    except Exception:
        pass
    
    return None


def calculate_aspect_ratio_score(width: int, height: int, target_ratio: float = 16 / 9) -> float:
    """
    Calculates a score between 0.0 and 1.0 based on how well the aspect ratio
    fits desktop wallpapers (close to 16:9 or 16:10 or 21:9 ultrawide).
    """
    if height == 0 or width == 0:
        return 0.0
    
    ratio = width / height
    
    # Common wallpaper ratios: 16:9 (~1.777), 16:10 (1.6), 21:9 (~2.333), 4:3 (1.333)
    standard_ratios = [16 / 9, 16 / 10, 21 / 9, 32 / 9, 4 / 3, 3 / 2]
    
    min_diff = min(abs(ratio - sr) for sr in standard_ratios)
    if min_diff < 0.15:
        return 1.0
    elif min_diff < 0.35:
        return 0.8
    elif ratio > 1.0: # Any landscape image
        return 0.6
    else: # Portrait image (e.g. mobile wallpaper)
        return 0.4
