"""
SauceNAO reverse image engine (Digital Art, Anime, Pixiv, ArtStation).
"""

from typing import List, Optional
import urllib.parse
from wallpaper_scraper.search_engines.base import BaseReverseEngine
from wallpaper_scraper.core.models import ImageCandidate
from wallpaper_scraper.core.image_utils import fetch_image_dimensions


class SauceNaoEngine(BaseReverseEngine):
    """Searches for artwork sources using SauceNAO."""

    name: str = "SauceNAO"

    def __init__(self, api_key: Optional[str] = None, headers: Optional[dict] = None, timeout: int = 15):
        super().__init__(headers=headers, timeout=timeout)
        self.api_key = api_key

    def search(self, image_url: str) -> List[ImageCandidate]:
        candidates: List[ImageCandidate] = []
        params = {
            "db": 999,
            "output_type": 2,
            "testmode": 1,
            "numres": 5,
            "url": image_url,
        }
        if self.api_key:
            params["api_key"] = self.api_key

        api_url = f"https://saucenao.com/search.php?{urllib.parse.urlencode(params)}"

        try:
            r = self.session.get(api_url, timeout=self.timeout)
            if r.status_code != 200:
                return candidates

            data = r.json()
            results = data.get("results", [])
            for res in results:
                header = res.get("header", {})
                similarity = float(header.get("similarity", 0))
                # Only keep high similarity matches (> 70%)
                if similarity < 70.0:
                    continue

                data_info = res.get("data", {})
                ext_urls = data_info.get("ext_urls", [])
                thumb_url = header.get("thumbnail")
                title = data_info.get("title") or data_info.get("source") or "Artwork"

                # Check if we have direct URLs or source pages
                for ext in ext_urls:
                    # If Booru, we might get image link
                    if "safebooru" in ext or "danbooru" in ext:
                        candidates.append(
                            ImageCandidate(
                                url=ext,
                                source_name=f"SauceNAO ({title})",
                                source_type="reverse_search",
                                page_url=ext,
                                confidence_score=similarity / 100.0
                            )
                        )
                    else:
                        candidates.append(
                            ImageCandidate(
                                url=thumb_url or ext,
                                source_name=f"SauceNAO ({title})",
                                source_type="reverse_search",
                                page_url=ext,
                                confidence_score=similarity / 100.0
                            )
                        )
        except Exception:
            pass

        return candidates
