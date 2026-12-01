"""
Data models for the wallpaper scraper.
"""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class VideoMetadata(BaseModel):
    """Metadata extracted for a video."""
    video_id: str
    title: str
    url: str
    channel_name: Optional[str] = None
    channel_url: Optional[str] = None
    description: Optional[str] = None
    upload_date: Optional[str] = None
    thumbnail_url: Optional[str] = None
    maxres_thumbnail_url: Optional[str] = None
    duration: Optional[int] = None
    view_count: Optional[int] = None


class ImageCandidate(BaseModel):
    """Candidate image found for a video."""
    url: str
    source_name: str  # e.g., 'ArtStation (Description)', 'Wallhaven', 'Bing Visual Search', 'YouTube Maxres'
    source_type: str  # 'description_direct', 'reverse_search', 'thumbnail_maxres'
    page_url: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    file_format: Optional[str] = None
    file_size_bytes: Optional[int] = None
    confidence_score: float = 1.0

    @property
    def total_pixels(self) -> int:
        """Total pixel count for resolution comparison."""
        if self.width and self.height:
            return self.width * self.height
        return 0

    @property
    def resolution_label(self) -> str:
        """Human-readable resolution label."""
        if not self.width or not self.height:
            return "Unknown"
        w, h = self.width, self.height
        if w >= 7680 or h >= 4320:
            return f"{w}x{h} (8K UHD)"
        elif w >= 5120 or h >= 2880:
            return f"{w}x{h} (5K)"
        elif w >= 3840 or h >= 2160:
            return f"{w}x{h} (4K UHD)"
        elif w >= 2560 or h >= 1440:
            return f"{w}x{h} (2K QHD)"
        elif w >= 1920 or h >= 1080:
            return f"{w}x{h} (Full HD)"
        elif w >= 1280 or h >= 720:
            return f"{w}x{h} (HD)"
        return f"{w}x{h}"


class DownloadResult(BaseModel):
    """Result of attempting to download the highest resolution wallpaper for a video."""
    video_id: str
    video_title: str
    video_url: str
    success: bool
    is_highres: bool = False
    source_name: Optional[str] = None
    source_type: Optional[str] = None
    image_url: Optional[str] = None
    file_path: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    resolution_label: Optional[str] = None
    file_size_kb: Optional[float] = None
    error_message: Optional[str] = None
    found_candidates_count: int = 0
