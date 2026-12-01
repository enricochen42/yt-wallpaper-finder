"""
Main pipeline orchestrator for scraping, reverse searching, and downloading wallpapers.
"""

import json
import csv
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable
import time

from wallpaper_scraper.core.config import ScraperConfig
from wallpaper_scraper.core.models import VideoMetadata, ImageCandidate, DownloadResult
from wallpaper_scraper.core.downloader import ImageDownloader
from wallpaper_scraper.core.image_utils import (
    fetch_image_dimensions,
    calculate_aspect_ratio_score,
)
from wallpaper_scraper.extractors.youtube import YouTubeExtractor
from wallpaper_scraper.extractors.description_parser import DescriptionLinkResolver
from wallpaper_scraper.search_engines.base import BaseReverseEngine
from wallpaper_scraper.search_engines.bing import BingVisualEngine
from wallpaper_scraper.search_engines.saucenao import SauceNaoEngine
from wallpaper_scraper.search_engines.yandex import YandexReverseEngine
from wallpaper_scraper.search_engines.google import GoogleLensEngine


class WallpaperScraperPipeline:
    """Orchestrates metadata extraction, reverse searching, ranking, and downloading."""

    def __init__(self, config: Optional[ScraperConfig] = None):
        self.config = config or ScraperConfig()
        self.yt_extractor = YouTubeExtractor(request_timeout=self.config.request_timeout)
        self.desc_resolver = DescriptionLinkResolver(
            timeout=self.config.request_timeout
        )
        self.downloader = ImageDownloader(timeout=self.config.request_timeout)
        self.engines: List[BaseReverseEngine] = self._init_engines()

    def _init_engines(self) -> List[BaseReverseEngine]:
        engines: List[BaseReverseEngine] = []
        enabled = [e.lower() for e in self.config.enabled_engines]
        
        if "bing" in enabled:
            engines.append(BingVisualEngine(timeout=self.config.request_timeout))
        if "google" in enabled or "lens" in enabled:
            engines.append(
                GoogleLensEngine(
                    api_key=self.config.google_api_key,
                    timeout=self.config.request_timeout
                )
            )
        if "saucenao" in enabled:
            engines.append(
                SauceNaoEngine(
                    api_key=self.config.saucenao_api_key,
                    timeout=self.config.request_timeout
                )
            )
        if "yandex" in enabled:
            engines.append(YandexReverseEngine(timeout=self.config.request_timeout))
            
        return engines

    def find_best_candidates(self, video: VideoMetadata) -> List[ImageCandidate]:
        """Gathers and ranks all possible high-resolution image candidates for a video."""
        candidates: List[ImageCandidate] = []

        # 1. Check description links (Direct high-res artwork sources)
        if video.description:
            try:
                desc_cands = self.desc_resolver.resolve_description(video.description)
                candidates.extend(desc_cands)
            except Exception:
                pass

        # 2. Reverse search engines on the video thumbnail
        thumb_url = video.maxres_thumbnail_url or video.thumbnail_url
        if thumb_url:
            for engine in self.engines:
                try:
                    res_cands = engine.search(thumb_url)
                    candidates.extend(res_cands)
                except Exception:
                    continue

        # 3. Always include YouTube Maxres and Standard Thumbnails as candidates / fallback
        if video.maxres_thumbnail_url:
            candidates.append(
                ImageCandidate(
                    url=video.maxres_thumbnail_url,
                    source_name="YouTube Maxres Thumbnail",
                    source_type="thumbnail_maxres",
                    page_url=video.url,
                    width=1280,
                    height=720,
                    confidence_score=0.7
                )
            )
        if video.thumbnail_url and video.thumbnail_url != video.maxres_thumbnail_url:
            candidates.append(
                ImageCandidate(
                    url=video.thumbnail_url,
                    source_name="YouTube Standard Thumbnail",
                    source_type="thumbnail_maxres",
                    page_url=video.url,
                    confidence_score=0.5
                )
            )

        # 4. Fill in missing dimensions for candidates & deduplicate
        unique_candidates: List[ImageCandidate] = []
        seen_urls = set()

        for cand in candidates:
            if not cand.url or cand.url in seen_urls:
                continue
            seen_urls.add(cand.url)

            if cand.width is None or cand.height is None:
                dim = fetch_image_dimensions(cand.url, timeout=5)
                if dim:
                    cand.width, cand.height, cand.file_format, _ = dim

            unique_candidates.append(cand)

        # 5. Score & rank candidates
        def candidate_score(c: ImageCandidate) -> float:
            pixels = c.total_pixels
            source_multiplier = 1.0
            if c.source_type == "description_direct":
                source_multiplier = 1.4  # Highest priority for direct original source
            elif c.source_type == "reverse_search":
                source_multiplier = 1.1

            aspect_score = 1.0
            if c.width and c.height:
                aspect_score = calculate_aspect_ratio_score(c.width, c.height)

            return (pixels or 500000) * source_multiplier * aspect_score * c.confidence_score

        unique_candidates.sort(key=candidate_score, reverse=True)
        return unique_candidates

    def process_video(
        self,
        video: VideoMetadata,
        on_progress: Optional[Callable[[str], None]] = None
    ) -> DownloadResult:
        """Processes a single video: finds candidates and downloads the highest resolution candidate with fallback."""
        if on_progress:
            on_progress(f"Searching high-res wallpapers for '{video.title[:40]}...'")

        candidates = self.find_best_candidates(video)
        if not candidates:
            return DownloadResult(
                video_id=video.video_id,
                video_title=video.title,
                video_url=video.url,
                success=False,
                error_message="No candidates found"
            )

        # Filter and prioritize candidates that meet min constraints
        valid_candidates = []
        fallback_candidates = []

        for cand in candidates:
            if cand.width and cand.height:
                if cand.width >= self.config.min_width and cand.height >= self.config.min_height:
                    valid_candidates.append(cand)
                else:
                    fallback_candidates.append(cand)
            else:
                fallback_candidates.append(cand)

        download_queue = valid_candidates if valid_candidates else (fallback_candidates if self.config.allow_fallback else [])

        if not download_queue:
            return DownloadResult(
                video_id=video.video_id,
                video_title=video.title,
                video_url=video.url,
                success=False,
                found_candidates_count=len(candidates),
                error_message=f"No candidates satisfied minimum {self.config.min_width}x{self.config.min_height}"
            )

        # Attempt downloading candidates in priority order until one succeeds
        last_error = None
        for cand in download_queue:
            if on_progress:
                res_str = f"{cand.width}x{cand.height}" if cand.width else "HD"
                on_progress(f"Downloading [{res_str}] from {cand.source_name}...")

            result = self.downloader.download(
                candidate=cand,
                video=video,
                output_dir=self.config.output_dir,
                overwrite=self.config.overwrite_existing
            )
            if result.success:
                result.found_candidates_count = len(candidates)
                return result
            else:
                last_error = result.error_message

        return DownloadResult(
            video_id=video.video_id,
            video_title=video.title,
            video_url=video.url,
            success=False,
            found_candidates_count=len(candidates),
            error_message=last_error or "Failed to download candidates"
        )

    def run(
        self,
        url: str,
        on_status: Optional[Callable[[str], None]] = None,
        on_video_done: Optional[Callable[[DownloadResult, int, int], None]] = None
    ) -> List[DownloadResult]:
        """
        Runs the full extraction & download pipeline on a YouTube URL.
        """
        if on_status:
            on_status(f"Extracting video list from: {url}")

        videos = self.yt_extractor.extract_videos(url, limit=self.config.limit)
        total_videos = len(videos)

        if on_status:
            on_status(f"Found {total_videos} videos to process.")

        results: List[DownloadResult] = []
        for i, video in enumerate(videos, 1):
            res = self.process_video(video, on_progress=on_status)
            results.append(res)
            if on_video_done:
                on_video_done(res, i, total_videos)

        if self.config.save_metadata:
            self._save_summary(results)

        return results

    def _save_summary(self, results: List[DownloadResult]):
        """Saves summary.json and summary.csv in the output directory."""
        out_dir = self.config.output_dir
        out_dir.mkdir(parents=True, exist_ok=True)

        json_path = out_dir / "summary.json"
        csv_path = out_dir / "summary.csv"

        data = [r.model_dump() for r in results]
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Video ID", "Title", "Success", "High-Res Found", "Resolution",
                "Source", "Source Type", "File Path", "Size (KB)", "URL"
            ])
            for r in results:
                writer.writerow([
                    r.video_id,
                    r.video_title,
                    "Yes" if r.success else "No",
                    "Yes" if r.is_highres else "No",
                    f"{r.width}x{r.height}" if r.width and r.height else (r.resolution_label or "N/A"),
                    r.source_name or "N/A",
                    r.source_type or "N/A",
                    r.file_path or "N/A",
                    r.file_size_kb or 0,
                    r.video_url
                ])
