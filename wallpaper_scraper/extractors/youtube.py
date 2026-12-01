"""
YouTube video and channel metadata extractor using yt-dlp.
"""

from typing import List, Optional, Generator
import yt_dlp
from wallpaper_scraper.core.models import VideoMetadata


class YouTubeExtractor:
    """Extracts metadata from YouTube channels, playlists, or individual videos."""

    def __init__(self, request_timeout: int = 15):
        self.request_timeout = request_timeout
        self.ydl_opts_base = {
            'skip_download': True,
            'quiet': True,
            'no_warnings': True,
            'ignoreerrors': True,
            'extract_flat': 'in_playlist',
        }

    def _normalize_thumbnail(self, video_id: str, raw_thumbnail: Optional[str]) -> tuple[str, str]:
        """
        Returns (standard_thumbnail_url, maxres_thumbnail_url)
        """
        maxres = f"https://i.ytimg.com/vi/{video_id}/maxresdefault.jpg"
        hq = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
        standard = raw_thumbnail or hq
        return standard, maxres

    def extract_single_video(self, url: str) -> Optional[VideoMetadata]:
        """Extracts metadata for a single video."""
        opts = {
            'skip_download': True,
            'quiet': True,
            'no_warnings': True,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            try:
                info = ydl.extract_info(url, download=False)
                if not info:
                    return None
                vid_id = info.get("id")
                standard_thumb, maxres_thumb = self._normalize_thumbnail(vid_id, info.get("thumbnail"))
                return VideoMetadata(
                    video_id=vid_id,
                    title=info.get("title", f"Video {vid_id}"),
                    url=f"https://www.youtube.com/watch?v=vid_id" if not url.startswith("http") else url,
                    channel_name=info.get("uploader") or info.get("channel"),
                    channel_url=info.get("uploader_url") or info.get("channel_url"),
                    description=info.get("description", ""),
                    upload_date=info.get("upload_date"),
                    thumbnail_url=standard_thumb,
                    maxres_thumbnail_url=maxres_thumb,
                    duration=info.get("duration"),
                    view_count=info.get("view_count"),
                )
            except Exception as e:
                return None

    def extract_videos(
        self,
        target_url: str,
        limit: Optional[int] = None
    ) -> List[VideoMetadata]:
        """
        Extracts a list of VideoMetadata from a channel, playlist, or single video URL.
        """
        # If it's a channel URL without /videos, append /videos for faster extraction
        url = target_url.strip()
        if "/@" in url and not url.endswith("/videos") and not "/playlist" in url and not "/watch" in url:
            url = url.rstrip("/") + "/videos"

        videos: List[VideoMetadata] = []
        with yt_dlp.YoutubeDL(self.ydl_opts_base) as ydl:
            try:
                info = ydl.extract_info(url, download=False)
                if not info:
                    return []

                # Single video result
                if "_type" not in info or info.get("_type") == "video":
                    single = self.extract_single_video(url)
                    return [single] if single else []

                # Playlist or Channel results
                entries = info.get("entries") or []
                count = 0
                for entry in entries:
                    if not entry:
                        continue
                    if limit and count >= limit:
                        break

                    vid_id = entry.get("id")
                    if not vid_id:
                        continue

                    # Retrieve full description if needed
                    webpage_url = entry.get("url") or entry.get("webpage_url") or f"https://www.youtube.com/watch?v={vid_id}"
                    
                    standard_thumb, maxres_thumb = self._normalize_thumbnail(vid_id, entry.get("thumbnail"))
                    
                    # For flat playlist, description might be absent, so we fetch detailed video info if possible
                    desc = entry.get("description")
                    if desc is None:
                        # Fetch full video metadata
                        full_meta = self.extract_single_video(webpage_url)
                        if full_meta:
                            videos.append(full_meta)
                            count += 1
                            continue

                    videos.append(
                        VideoMetadata(
                            video_id=vid_id,
                            title=entry.get("title", f"Video {vid_id}"),
                            url=webpage_url,
                            channel_name=entry.get("uploader") or info.get("title") or info.get("uploader"),
                            channel_url=info.get("webpage_url") or info.get("channel_url"),
                            description=desc or "",
                            thumbnail_url=standard_thumb,
                            maxres_thumbnail_url=maxres_thumb,
                            duration=entry.get("duration"),
                            view_count=entry.get("view_count"),
                        )
                    )
                    count += 1

            except Exception as e:
                # If flat extraction failed, try single video extraction
                single = self.extract_single_video(target_url)
                if single:
                    return [single]
                raise e

        return videos
