"""
Yandex Images reverse search engine.
"""

import json
import urllib.parse
from typing import List, Optional
from bs4 import BeautifulSoup

from wallpaper_scraper.search_engines.base import BaseReverseEngine
from wallpaper_scraper.core.models import ImageCandidate
from wallpaper_scraper.core.image_utils import fetch_image_dimensions


class YandexReverseEngine(BaseReverseEngine):
    """Searches for visual duplicates and other resolutions on Yandex Images."""

    name: str = "Yandex Images"

    def search(self, image_url: str) -> List[ImageCandidate]:
        candidates: List[ImageCandidate] = []
        encoded_url = urllib.parse.quote_plus(image_url)
        target_url = f"https://yandex.com/images/search?rpt=imageview&url={encoded_url}"

        try:
            r = self.session.get(target_url, timeout=self.timeout)
            if r.status_code != 200:
                return candidates

            soup = BeautifulSoup(r.text, 'html.parser')
            # Extract from data-state attributes
            data_states = soup.find_all(attrs={"data-state": True})
            for ds in data_states:
                try:
                    data = json.loads(ds["data-state"])
                    init = data.get("initialState", {})
                    # Check other sizes
                    other_sizes = init.get("cbirOtherSizes", {}).get("items", {})
                    for group_name in ["large_dups", "medium_dups", "small_dups"]:
                        for item in other_sizes.get(group_name, []):
                            orig_url = item.get("originalUrl") or item.get("url")
                            w = item.get("width")
                            h = item.get("height")
                            if orig_url and orig_url.startswith("http"):
                                candidates.append(
                                    ImageCandidate(
                                        url=orig_url,
                                        source_name=f"Yandex ({group_name.replace('_dups', '')})",
                                        source_type="reverse_search",
                                        width=w,
                                        height=h,
                                        confidence_score=0.85
                                    )
                                )
                except Exception:
                    continue

        except Exception:
            pass

        return candidates
