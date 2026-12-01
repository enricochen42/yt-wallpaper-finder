"""
Configuration management for wallpaper-scraper.
"""

from pathlib import Path
from typing import List, Optional
from pydantic import BaseModel, Field


class ScraperConfig(BaseModel):
    """Configuration settings for scraping wallpapers."""
    output_dir: Path = Field(default_factory=lambda: Path("./wallpapers"))
    limit: Optional[int] = Field(default=None, description="Max number of videos to scrape")
    min_width: int = Field(default=1280, description="Minimum image width in pixels")
    min_height: int = Field(default=720, description="Minimum image height in pixels")
    allow_fallback: bool = Field(default=True, description="Fallback to YouTube maxres thumbnail if no high-res image found")
    save_metadata: bool = Field(default=True, description="Save a metadata.json summary file")
    enabled_engines: List[str] = Field(default_factory=lambda: ["bing", "google", "saucenao", "yandex"])
    google_api_key: Optional[str] = Field(default=None, description="Optional Google Lens / SerpApi API key")
    saucenao_api_key: Optional[str] = Field(default=None, description="Optional SauceNAO API key")
    request_timeout: int = Field(default=15, description="Timeout in seconds for web requests")
    max_workers: int = Field(default=4, description="Concurrency for searching / downloading")
    overwrite_existing: bool = Field(default=False, description="Overwrite existing image files")
    
    # Custom headers
    user_agent: str = Field(
        default="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    )
