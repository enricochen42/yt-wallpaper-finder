"""
Command-line interface (CLI) for Wallpaper Scraper with rich visual feedback.
"""

import sys
import argparse
from pathlib import Path

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.prompt import Prompt

from wallpaper_scraper import __version__
from wallpaper_scraper.core.config import ScraperConfig
from wallpaper_scraper.core.pipeline import WallpaperScraperPipeline
from wallpaper_scraper.core.models import DownloadResult

console = Console()


def print_banner():
    banner = f"""[bold cyan]╔════════════════════════════════════════════════════════════╗[/bold cyan]
[bold cyan]║[/bold cyan]   [bold white]WALLPAPER SCRAPER & REVERSE SEARCH[/bold white] [dim]v{__version__}[/dim]             [bold cyan]║[/bold cyan]
[bold cyan]║[/bold cyan]   [dim]Find and download original 4K/UHD wallpapers from YouTube[/dim] [bold cyan]║[/bold cyan]
[bold cyan]║[/bold cyan]   [dim]Engines: Google Lens, Bing Visual, Yandex, SauceNAO[/dim]       [bold cyan]║[/bold cyan]
[bold cyan]╚════════════════════════════════════════════════════════════╝[/bold cyan]"""
    console.print(banner)


def display_results_table(results: list[DownloadResult], output_dir: Path):
    table = Table(title="[bold green]Wallpaper Download Summary[/bold green]", show_lines=True)
    table.add_column("Status", justify="center", style="bold")
    table.add_column("Video Title", style="white", max_width=40, no_wrap=True)
    table.add_column("Resolution", justify="center", style="cyan")
    table.add_column("Source", justify="center", style="magenta")
    table.add_column("Saved File", style="dim", max_width=45)

    highres_count = 0
    success_count = 0

    for r in results:
        if r.success:
            success_count += 1
            if r.is_highres:
                highres_count += 1
                status = "[green]4K/UHD[/green]"
            else:
                status = "[yellow]Maxres[/yellow]"

            res_text = f"{r.width}x{r.height}" if r.width and r.height else (r.resolution_label or "HD")
            src_text = f"[bold]{r.source_name}[/bold]" if r.source_name else "N/A"
            file_name = Path(r.file_path).name if r.file_path else "N/A"
            table.add_row(status, r.video_title, res_text, src_text, file_name)
        else:
            table.add_row("[red]Failed[/red]", r.video_title, "N/A", "N/A", r.error_message or "Error")

    console.print("\n")
    console.print(table)

    summary_panel = Panel(
        f"[bold white]Total Videos Processed:[/bold white] {len(results)}\n"
        f"[bold green]Successfully Downloaded:[/bold green] {success_count}\n"
        f"[bold cyan]High-Resolution Images (Source / Reverse Search):[/bold cyan] {highres_count}\n"
        f"[bold yellow]Output Directory:[/bold yellow] [underline]{output_dir.resolve()}[/underline]\n"
        f"[dim]Metadata saved to summary.json and summary.csv[/dim]",
        title="[bold]Final Statistics[/bold]",
        border_style="green"
    )
    console.print(summary_panel)


def main():
    parser = argparse.ArgumentParser(
        description="YouTube Wallpaper Finder: Extract YouTube video thumbnails and search for original 4K/UHD wallpapers."
    )
    parser.add_argument("url", nargs="?", help="YouTube channel, playlist, or single video URL")
    parser.add_argument("-o", "--output", default="./wallpapers", help="Output directory (default: ./wallpapers)")
    parser.add_argument("-l", "--limit", type=int, default=None, help="Maximum number of videos to process")
    parser.add_argument("-w", "--min-width", type=int, default=1280, help="Minimum image width in px (default: 1280)")
    parser.add_argument("--min-height", type=int, default=720, help="Minimum image height in px (default: 720)")
    parser.add_argument("--no-fallback", action="store_true", help="Do not download the YouTube thumbnail if no high-res image is found")
    parser.add_argument("--engines", default="bing,google,saucenao,yandex", help="Comma-separated reverse search engines (bing, google, saucenao, yandex)")
    parser.add_argument("--google-key", "--serpapi-key", dest="google_key", default=None, help="Optional Google Lens / SerpApi API key")
    parser.add_argument("--saucenao-key", default=None, help="Optional SauceNAO API key")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing files")

    args = parser.parse_args()

    print_banner()

    target_url = args.url
    if not target_url:
        console.print("[yellow]No URL specified.[/yellow]")
        target_url = Prompt.ask("[bold cyan]Enter the YouTube channel, playlist, or video URL[/bold cyan]")
        if not target_url:
            console.print("[red]Invalid URL. Exiting...[/red]")
            sys.exit(1)

    out_path = Path(args.output)
    engines_list = [e.strip() for e in args.engines.split(",") if e.strip()]

    config = ScraperConfig(
        output_dir=out_path,
        limit=args.limit,
        min_width=args.min_width,
        min_height=args.min_height,
        allow_fallback=not args.no_fallback,
        enabled_engines=engines_list,
        google_api_key=args.google_key,
        saucenao_api_key=args.saucenao_key,
        overwrite_existing=args.overwrite,
    )

    pipeline = WallpaperScraperPipeline(config)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console
    ) as progress:
        status_task = progress.add_task("[cyan]Starting scraper...", total=None)

        def on_status(msg: str):
            progress.update(status_task, description=f"[cyan]{msg}")

        # Extract videos first
        on_status(f"Extracting video list from {target_url}...")
        try:
            videos = pipeline.yt_extractor.extract_videos(target_url, limit=config.limit)
        except Exception as e:
            console.print(f"[red]Error extracting videos: {e}[/red]")
            sys.exit(1)

        total_videos = len(videos)
        if total_videos == 0:
            console.print("[red]No videos found at the specified URL.[/red]")
            sys.exit(1)

        progress.remove_task(status_task)
        main_task = progress.add_task(f"[bold green]Processing {total_videos} videos...", total=total_videos)

        results: list[DownloadResult] = []
        for i, video in enumerate(videos, 1):
            progress.update(
                main_task,
                description=f"[bold green]({i}/{total_videos}) Searching: [white]{video.title[:35]}..."
            )
            res = pipeline.process_video(video)
            results.append(res)
            progress.advance(main_task)

        if config.save_metadata:
            pipeline._save_summary(results)

    display_results_table(results, out_path)


if __name__ == "__main__":
    main()
