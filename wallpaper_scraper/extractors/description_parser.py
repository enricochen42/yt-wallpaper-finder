"""
Parser and resolver for direct wallpaper/artist links found in video descriptions.
"""

import re
from typing import List, Optional
import requests
from bs4 import BeautifulSoup

from wallpaper_scraper.core.models import ImageCandidate
from wallpaper_scraper.core.image_utils import fetch_image_dimensions


class DescriptionLinkResolver:
    """Finds and resolves original high-resolution artwork links from descriptions."""

    def __init__(self, headers: Optional[dict] = None, timeout: int = 10):
        self.headers = headers or {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/*,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(self.headers)

    def extract_links_from_text(self, text: str) -> List[str]:
        """Extracts all HTTP/HTTPS links from a text block."""
        if not text:
            return []
        pattern = r'https?://[^\s<>"\',;()[\]]+'
        links = re.findall(pattern, text)
        # Deduplicate while preserving order
        seen = set()
        cleaned = []
        for l in links:
            l = l.rstrip(".)]>:\"'")
            if l not in seen:
                seen.add(l)
                cleaned.append(l)
        return cleaned

    def resolve_wallhaven(self, url: str) -> Optional[ImageCandidate]:
        """Resolves Wallhaven wallpaper links."""
        match = re.search(r'(?:wallhaven\.cc/w/|whvn\.cc/)([a-zA-Z0-9]+)', url)
        if not match:
            return None
        wall_id = match.group(1)
        page_url = f"https://wallhaven.cc/w/{wall_id}"
        try:
            r = self.session.get(page_url, timeout=self.timeout)
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, 'html.parser')
                img = soup.find('img', id='wallpaper')
                if img and img.get('src'):
                    src = img.get('src')
                    w = int(img.get('data-wallpaper-width', 0)) or None
                    h = int(img.get('data-wallpaper-height', 0)) or None
                    return ImageCandidate(
                        url=src,
                        source_name="Wallhaven",
                        source_type="description_direct",
                        page_url=page_url,
                        width=w,
                        height=h,
                        confidence_score=1.0
                    )
        except Exception:
            pass
        return None

    def resolve_danbooru_family(self, url: str) -> Optional[ImageCandidate]:
        """Resolves Danbooru / Safebooru / Yande.re posts."""
        # Safebooru
        if "safebooru.org" in url:
            match = re.search(r'id=(\d+)', url)
            if match:
                post_id = match.group(1)
                try:
                    r = self.session.get(
                        f"https://safebooru.org/index.php?page=dapi&s=post&q=index&id={post_id}&json=1",
                        timeout=self.timeout
                    )
                    if r.status_code == 200 and r.json():
                        item = r.json()[0]
                        file_url = f"https://safebooru.org/images/{item['directory']}/{item['image']}"
                        return ImageCandidate(
                            url=file_url,
                            source_name="Safebooru",
                            source_type="description_direct",
                            page_url=url,
                            width=item.get("width"),
                            height=item.get("height"),
                            confidence_score=0.95
                        )
                except Exception:
                    pass

        # Danbooru
        if "danbooru.donmai.us" in url:
            match = re.search(r'posts/(\d+)', url)
            if match:
                post_id = match.group(1)
                try:
                    r = self.session.get(f"https://danbooru.donmai.us/posts/{post_id}.json", timeout=self.timeout)
                    if r.status_code == 200:
                        data = r.json()
                        file_url = data.get("file_url") or data.get("large_file_url")
                        if file_url:
                            return ImageCandidate(
                                url=file_url,
                                source_name="Danbooru",
                                source_type="description_direct",
                                page_url=url,
                                width=data.get("image_width"),
                                height=data.get("image_height"),
                                confidence_score=0.95
                            )
                except Exception:
                    pass

        return None

    def resolve_unsplash(self, url: str) -> Optional[ImageCandidate]:
        """Resolves Unsplash photo links."""
        match = re.search(r'unsplash\.com/photos/([a-zA-Z0-9_-]+)', url)
        if not match:
            return None
        photo_id = match.group(1)
        # Construct 4K download / high-res URL
        direct_url = f"https://images.unsplash.com/photo-{photo_id}?q=100&w=3840&auto=format&fit=crop"
        return ImageCandidate(
            url=direct_url,
            source_name="Unsplash (4K)",
            source_type="description_direct",
            page_url=url,
            width=3840,
            confidence_score=0.9
        )

    def resolve_direct_image(self, url: str) -> Optional[ImageCandidate]:
        """Checks if a URL points directly to an image file (.png, .jpg, .webp)."""
        lower = url.lower().split("?")[0]
        if any(lower.endswith(ext) for ext in [".jpg", ".jpeg", ".png", ".webp"]):
            dim = fetch_image_dimensions(url, headers=self.headers, timeout=self.timeout)
            if dim:
                w, h, fmt, _ = dim
                return ImageCandidate(
                    url=url,
                    source_name="Direct Image Link",
                    source_type="description_direct",
                    page_url=url,
                    width=w,
                    height=h,
                    file_format=fmt,
                    confidence_score=0.9
                )
        return None

    def resolve_opengraph(self, url: str) -> Optional[ImageCandidate]:
        """Extracts OpenGraph / Twitter meta tags as fallback for pages like DeviantArt/Reddit/ArtStation."""
        try:
            r = self.session.get(url, timeout=self.timeout)
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, 'html.parser')
                og_img = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name": "og:image"})
                twitter_img = soup.find("meta", property="twitter:image") or soup.find("meta", attrs={"name": "twitter:image"})
                
                img_url = None
                if og_img and og_img.get("content"):
                    img_url = og_img.get("content")
                elif twitter_img and twitter_img.get("content"):
                    img_url = twitter_img.get("content")

                if img_url and img_url.startswith("http"):
                    # Check dimensions
                    dim = fetch_image_dimensions(img_url, headers=self.headers, timeout=self.timeout)
                    w, h = (dim[0], dim[1]) if dim else (None, None)
                    return ImageCandidate(
                        url=img_url,
                        source_name=f"Page Source ({url.split('/')[2]})",
                        source_type="description_direct",
                        page_url=url,
                        width=w,
                        height=h,
                        confidence_score=0.85
                    )
        except Exception:
            pass
        return None

    def resolve_description(self, description: str) -> List[ImageCandidate]:
        """
        Parses all links from a video description and returns high-resolution ImageCandidates.
        """
        candidates: List[ImageCandidate] = []
        links = self.extract_links_from_text(description)

        for link in links:
            # Check Wallhaven
            if "wallhaven.cc" in link or "whvn.cc" in link:
                cand = self.resolve_wallhaven(link)
                if cand:
                    candidates.append(cand)
                    continue

            # Check Booru
            if any(b in link for b in ["safebooru.org", "danbooru.donmai.us", "yande.re"]):
                cand = self.resolve_danbooru_family(link)
                if cand:
                    candidates.append(cand)
                    continue

            # Check Unsplash
            if "unsplash.com" in link:
                cand = self.resolve_unsplash(link)
                if cand:
                    candidates.append(cand)
                    continue

            # Check Direct image
            cand_direct = self.resolve_direct_image(link)
            if cand_direct:
                candidates.append(cand_direct)
                continue

            # Check ArtStation or DeviantArt
            if any(domain in link for domain in ["artstation.com", "deviantart.com", "reddit.com", "pinterest"]):
                cand_og = self.resolve_opengraph(link)
                if cand_og:
                    candidates.append(cand_og)

        return candidates
