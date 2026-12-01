"""
Bing Visual Search reverse image engine.
"""

import json
from typing import List, Optional
from bs4 import BeautifulSoup
import urllib.parse

from wallpaper_scraper.search_engines.base import BaseReverseEngine
from wallpaper_scraper.core.models import ImageCandidate
from wallpaper_scraper.core.image_utils import fetch_image_dimensions


class BingVisualEngine(BaseReverseEngine):
    """Searches for visual matches using Bing Visual Search."""

    name: str = "Bing Visual Search"

    def search(self, image_url: str) -> List[ImageCandidate]:
        candidates: List[ImageCandidate] = []
        encoded_url = urllib.parse.quote_plus(image_url)
        target_url = f"https://www.bing.com/images/search?view=detailv2&iss=sbi&FORM=SBIHMP&sbisrc=UrlPaste&q=imgurl:{encoded_url}"

        try:
            r = self.session.get(target_url, timeout=self.timeout)
            if r.status_code != 200:
                return candidates

            soup = BeautifulSoup(r.text, 'html.parser')
            iusc_tags = soup.find_all(class_="iusc")

            seen_urls = set()
            for tag in iusc_tags:
                m_attr = tag.get("m")
                if not m_attr:
                    continue

                try:
                    data = json.loads(m_attr)
                    murl = data.get("murl")
                    purl = data.get("purl")

                    if not murl or not murl.startswith("http") or murl in seen_urls:
                        continue
                    seen_urls.add(murl)

                    # Quick dimension check
                    dim = fetch_image_dimensions(murl, headers=self.headers, timeout=5)
                    w, h = (dim[0], dim[1]) if dim else (None, None)

                    candidates.append(
                        ImageCandidate(
                            url=murl,
                            source_name="Bing Visual Search",
                            source_type="reverse_search",
                            page_url=purl,
                            width=w,
                            height=h,
                            confidence_score=0.8
                        )
                    )
                except Exception:
                    continue

        except Exception:
            pass

        return candidates
