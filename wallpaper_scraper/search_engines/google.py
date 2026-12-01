"""
Google Lens & Google Images reverse search engine.
Supports both web scraping and SerpApi Google Lens API (if API key provided).
"""

import os
import re
import json
import urllib.parse
from typing import List, Optional
import requests
from bs4 import BeautifulSoup

from wallpaper_scraper.search_engines.base import BaseReverseEngine
from wallpaper_scraper.core.models import ImageCandidate
from wallpaper_scraper.core.image_utils import fetch_image_dimensions


class GoogleLensEngine(BaseReverseEngine):
    """Searches for visual matches and original image sources using Google Lens."""

    name: str = "Google Lens"

    def __init__(
        self,
        api_key: Optional[str] = None,
        headers: Optional[dict] = None,
        timeout: int = 15
    ):
        super().__init__(headers=headers, timeout=timeout)
        self.api_key = api_key or os.environ.get("SERPAPI_API_KEY") or os.environ.get("GOOGLE_LENS_KEY")
        # Ensure Google consent cookie is present to avoid EU consent redirection
        self.session.cookies.set("SOCS", "CAESEwgDEgk2OTQ0NTgyNDYaAnJvIAEaBgiA_LyaBg", domain=".google.com")

    def _search_api(self, image_url: str) -> List[ImageCandidate]:
        """Searches Google Lens using SerpApi (if API key available)."""
        candidates: List[ImageCandidate] = []
        params = {
            "engine": "google_lens",
            "url": image_url,
            "api_key": self.api_key,
            "hl": "en",
        }
        try:
            r = self.session.get("https://serpapi.com/search.json", params=params, timeout=self.timeout)
            if r.status_code == 200:
                data = r.json()
                matches = data.get("visual_matches", [])
                for m in matches:
                    orig_url = m.get("original") or m.get("thumbnail")
                    link = m.get("link")
                    title = m.get("title") or "Google Lens Match"
                    w = m.get("original_width")
                    h = m.get("original_height")
                    source = m.get("source", "Google Lens")

                    if orig_url and orig_url.startswith("http"):
                        candidates.append(
                            ImageCandidate(
                                url=orig_url,
                                source_name=f"Google Lens ({source})",
                                source_type="reverse_search",
                                page_url=link,
                                width=w,
                                height=h,
                                confidence_score=0.9
                            )
                        )
        except Exception:
            pass
        return candidates

    def _search_web(self, image_url: str) -> List[ImageCandidate]:
        """Searches Google Lens via direct web query."""
        candidates: List[ImageCandidate] = []
        encoded = urllib.parse.quote_plus(image_url)
        lens_url = f"https://lens.google.com/uploadbyurl?url={encoded}&hl=en"

        try:
            r = self.session.get(lens_url, timeout=self.timeout)
            if r.status_code != 200:
                return candidates

            soup = BeautifulSoup(r.text, 'html.parser')

            # Search for visual matches in scripts or page
            all_text = r.text
            img_urls = re.findall(r'https?://[^"\'\s<>\\]+\.(?:jpg|jpeg|png|webp)', all_text, re.IGNORECASE)

            seen = set()
            for u in img_urls:
                # Filter out Google internal static assets
                if any(ignored in u for ignored in ["gstatic.com", "google.com/images", "googleusercontent.com/gadgets"]):
                    continue
                if u in seen:
                    continue
                seen.add(u)

                dim = fetch_image_dimensions(u, headers=self.headers, timeout=5)
                w, h = (dim[0], dim[1]) if dim else (None, None)

                candidates.append(
                    ImageCandidate(
                        url=u,
                        source_name="Google Lens (Web)",
                        source_type="reverse_search",
                        width=w,
                        height=h,
                        confidence_score=0.8
                    )
                )
        except Exception:
            pass

        return candidates

    def search(self, image_url: str) -> List[ImageCandidate]:
        """Executes Google Lens search using API (if key present) or Web Scraping."""
        if self.api_key:
            api_results = self._search_api(image_url)
            if api_results:
                return api_results

        return self._search_web(image_url)
