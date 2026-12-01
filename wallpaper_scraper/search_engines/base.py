"""
Base class for Reverse Image Search Engines.
"""

from abc import ABC, abstractmethod
from typing import List, Optional
import requests
from wallpaper_scraper.core.models import ImageCandidate


class BaseReverseEngine(ABC):
    """Abstract interface for all reverse image search providers."""

    name: str = "BaseEngine"

    def __init__(self, headers: Optional[dict] = None, timeout: int = 15):
        self.headers = headers or {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/*,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(self.headers)

    @abstractmethod
    def search(self, image_url: str) -> List[ImageCandidate]:
        """Performs a reverse image search given an image URL and returns candidate matches."""
        pass
