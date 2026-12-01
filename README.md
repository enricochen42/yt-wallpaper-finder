# YouTube Wallpaper Finder

> **Note:** This project was entirely written by **Antigravity**.

A modular Python CLI tool to extract video thumbnails from any YouTube channel, playlist, or video, trace the original high-resolution artwork or photography (Full HD, 2K, 4K, 5K, 8K) via description link resolution and multi-engine reverse image search, and download the best match automatically.

---

## Key Features

1. **YouTube Channel & Playlist Extraction**
   - Supports channels (`/@ChannelName`), video tabs (`/@ChannelName/videos`), playlists (`?list=...`), and single videos.
   - Uses `yt-dlp` to quickly extract metadata, titles, descriptions, and thumbnails.

2. **Automatic Description Link Resolution**
   - Resolves direct artist/wallpaper links from video descriptions, including **Wallhaven**, **Unsplash** (4K), **Danbooru / Safebooru**, **DeviantArt / ArtStation** (via OpenGraph), and direct image URLs.

3. **4 Built-In Reverse Image Search Engines**
   - **Google Lens**: Visual search via web scraping or optional SerpApi key.
   - **Bing Visual Search**: Finds high-resolution visual matches across the web.
   - **SauceNAO**: Specialized for digital illustrations, anime, Pixiv, and ArtStation.
   - **Yandex Images**: Finds duplicates and higher-resolution sources.

4. **Smart Resolution & Aspect Ratio Ranking**
   - Inspects actual image dimensions (`width x height`).
   - Scores candidates by pixel count, desktop widescreen aspect ratio (16:9, 16:10, 21:9 ultrawide), and source confidence, then downloads the highest-resolution match.

5. **Resilient Fallback**
   - Falls back to YouTube's highest-resolution official thumbnail (`maxresdefault.jpg`) when no higher-resolution external source is found (can be disabled with `--no-fallback`).

6. **Rich CLI & Metadata Reports**
   - Live progress bars, color-coded summary table, and automatic `summary.json` and `summary.csv` reports.

---

## Installation

```bash
git clone https://github.com/enricochen42/yt-wallpaper-finder.git
cd yt-wallpaper-finder
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## Usage

### Basic (all engines enabled: Google Lens, Bing, Yandex, SauceNAO)
```bash
python main.py "https://www.youtube.com/@LofiGirl/videos"
```

### Limit the number of videos
```bash
python main.py "https://www.youtube.com/@LofiGirl/videos" --limit 5
```

### Use Google Lens with a SerpApi key
```bash
python main.py "https://www.youtube.com/@LofiGirl/videos" --google-key "YOUR_SERPAPI_KEY"
```

### Select specific search engines
```bash
python main.py "https://www.youtube.com/@LofiGirl/videos" --engines "google,bing"
```

### Custom output directory & minimum resolution
```bash
python main.py "https://www.youtube.com/@LofiGirl/videos" --output "./my_wallpapers" --min-width 1920 --min-height 1080
```

---

## CLI Options

| Argument | Description | Default |
| :--- | :--- | :--- |
| `url` | YouTube channel, playlist, or video URL | *(Optional / Prompt)* |
| `-o, --output` | Destination folder for downloaded wallpapers | `./wallpapers` |
| `-l, --limit` | Maximum number of videos to process | `None` (All) |
| `-w, --min-width` | Minimum image width in pixels | `1280` |
| `--min-height` | Minimum image height in pixels | `720` |
| `--engines` | Comma-separated reverse search engines | `bing,google,saucenao,yandex` |
| `--google-key` | Optional Google Lens / SerpApi API key | `None` |
| `--saucenao-key` | Optional SauceNAO API key | `None` |
| `--no-fallback` | Skip downloading YouTube thumbnail if no HD source is found | `False` |
| `--overwrite` | Overwrite existing files | `False` |

---

## Running Tests

```bash
python -m unittest discover -s tests -v
```

---

## Project Structure

```text
yt-wallpaper-finder/
├── main.py                          # CLI entry point
├── requirements.txt                 # Python dependencies
├── README.md                        # Documentation
├── tests/
│   └── test_wallpaper_scraper.py    # Unit tests
└── wallpaper_scraper/
    ├── __init__.py                  # Package metadata
    ├── cli.py                       # Rich CLI interface
    ├── core/
    │   ├── config.py                # Pydantic configuration
    │   ├── downloader.py            # Resilient image downloader
    │   ├── image_utils.py           # Dimension inspection, aspect ratio scoring, filename sanitization
    │   ├── models.py                # Pydantic data models
    │   └── pipeline.py              # Main scraping & search pipeline
    ├── extractors/
    │   ├── youtube.py               # yt-dlp YouTube extractor
    │   └── description_parser.py    # Description link resolver
    └── search_engines/
        ├── base.py                  # Base reverse search interface
        ├── google.py                # Google Lens engine
        ├── bing.py                  # Bing Visual Search engine
        ├── saucenao.py              # SauceNAO engine
        └── yandex.py                # Yandex Images engine
```
