"""
Resilient image downloader.
"""

from pathlib import Path
from typing import Optional
import requests
from PIL import Image
import io

from wallpaper_scraper.core.models import ImageCandidate, VideoMetadata, DownloadResult
from wallpaper_scraper.core.image_utils import sanitize_filename, inspect_image_bytes


class ImageDownloader:
    """Handles downloading and saving image candidates to disk."""

    def __init__(self, headers: Optional[dict] = None, timeout: int = 20):
        self.headers = headers or {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
            "Referer": "https://www.youtube.com/",
        }
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(self.headers)

    def download(
        self,
        candidate: ImageCandidate,
        video: VideoMetadata,
        output_dir: Path,
        overwrite: bool = False
    ) -> DownloadResult:
        """Downloads the given image candidate and saves it to output_dir."""
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Determine base filename
        clean_title = sanitize_filename(video.title)
        res_tag = f"_{candidate.width}x{candidate.height}" if candidate.width and candidate.height else ""
        base_name = f"{video.video_id}_{clean_title}{res_tag}"
        
        # Fallback filename if too long
        if len(base_name) > 120:
            base_name = f"{video.video_id}_{clean_title[:80]}{res_tag}"

        try:
            # Custom referer if candidate has page_url
            req_headers = self.headers.copy()
            if candidate.page_url:
                req_headers["Referer"] = candidate.page_url

            r = self.session.get(candidate.url, headers=req_headers, timeout=self.timeout)
            if r.status_code != 200:
                return DownloadResult(
                    video_id=video.video_id,
                    video_title=video.title,
                    video_url=video.url,
                    success=False,
                    error_message=f"HTTP {r.status_code} while downloading {candidate.url}"
                )

            data = r.content
            # Verify and determine extension
            img_info = inspect_image_bytes(data)
            if not img_info:
                return DownloadResult(
                    video_id=video.video_id,
                    video_title=video.title,
                    video_url=video.url,
                    success=False,
                    error_message="Downloaded content is not a valid image"
                )

            width, height, fmt = img_info
            ext = fmt.lower()
            if ext == "jpeg":
                ext = "jpg"

            file_path = output_dir / f"{base_name}.{ext}"

            # Avoid overwrite if file exists and overwrite is False
            if file_path.exists() and not overwrite:
                return DownloadResult(
                    video_id=video.video_id,
                    video_title=video.title,
                    video_url=video.url,
                    success=True,
                    is_highres=candidate.source_type != "thumbnail_maxres",
                    source_name=candidate.source_name,
                    source_type=candidate.source_type,
                    image_url=candidate.url,
                    file_path=str(file_path),
                    width=width,
                    height=height,
                    resolution_label=candidate.resolution_label,
                    file_size_kb=round(file_path.stat().st_size / 1024, 2)
                )

            with open(file_path, "wb") as f:
                f.write(data)

            file_size_kb = round(len(data) / 1024, 2)

            return DownloadResult(
                video_id=video.video_id,
                video_title=video.title,
                video_url=video.url,
                success=True,
                is_highres=candidate.source_type != "thumbnail_maxres",
                source_name=candidate.source_name,
                source_type=candidate.source_type,
                image_url=candidate.url,
                file_path=str(file_path),
                width=width,
                height=height,
                resolution_label=candidate.resolution_label,
                file_size_kb=file_size_kb
            )

        except Exception as e:
            return DownloadResult(
                video_id=video.video_id,
                video_title=video.title,
                video_url=video.url,
                success=False,
                error_message=str(e)
            )
