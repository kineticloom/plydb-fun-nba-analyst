#!/usr/bin/env python3
"""
Download NBA data from Kaggle and save to data/kaggle-nba/.

Dataset: https://www.kaggle.com/datasets/eoinamoore/historical-nba-data-and-player-box-scores

No third-party packages required — uses only Python stdlib (urllib, zipfile).

Files downloaded:
  data/kaggle-nba/PlayerStatistics.csv
  data/kaggle-nba/TeamStatistics.csv
  data/kaggle-nba/PlayerStatisticsExtended.csv
  data/kaggle-nba/TeamStatisticsExtended.csv
  data/kaggle-nba/PlaybyPlay.parquet
  data/kaggle-nba/Games.csv
  data/kaggle-nba/LeagueSchedule24_25.csv
  data/kaggle-nba/LeagueSchedule25_26.csv
  data/kaggle-nba/Players.csv
  data/kaggle-nba/TeamHistories.csv

Examples:
  # Download all files
  python scripts/download_nba_data.py

  # Download specific files only
  python scripts/download_nba_data.py --files PlayerStatistics.csv Games.csv Players.csv

  # Re-download files that already exist
  python scripts/download_nba_data.py --force

  # List available files without downloading
  python scripts/download_nba_data.py --list-files
"""

import argparse
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "kaggle-nba"

DATASET_SLUG = "eoinamoore/historical-nba-data-and-player-box-scores"
DATASET_URL = f"https://www.kaggle.com/api/v1/datasets/download/{DATASET_SLUG}"

ALL_FILES = [
    "PlayerStatistics.csv",
    "TeamStatistics.csv",
    "PlayerStatisticsExtended.csv",
    "TeamStatisticsExtended.csv",
    "PlayByPlay.parquet",
    "Games.csv",
    "LeagueSchedule24_25.csv",
    "LeagueSchedule25_26.csv",
    "Players.csv",
    "TeamHistories.csv",
]

FILE_DESCRIPTIONS = {
    "PlayerStatistics.csv":         "Traditional box scores per player per game (1947+). PTS, REB, AST, STL, BLK, FG%, 3P%, FT%, MIN, +/-.",
    "TeamStatistics.csv":           "Team-level traditional box scores for every game (1947+).",
    "PlayerStatisticsExtended.csv": "Advanced per-game stats per player (1996+). OFF_RATING, DEF_RATING, TS_PCT, USG_PCT, PACE, PIE, 100+ columns.",
    "TeamStatisticsExtended.csv":   "Advanced per-game stats at team level (1996+).",
    "PlayByPlay.parquet":           "Play-by-play events for nearly every game (1996+). One row per event.",
    "Games.csv":                    "One row per game: date, teams, scores, arena, attendance (1947+).",
    "LeagueSchedule24_25.csv":      "Full 2024-25 NBA season schedule with locations and tip-off times.",
    "LeagueSchedule25_26.csv":      "Full 2025-26 NBA season schedule with locations and tip-off times.",
    "Players.csv":                  "Biographical info for nearly every player: height, weight, position, draft info.",
    "TeamHistories.csv":            "Franchise history: name changes, relocations, founding year, arena.",
}


# ---------------------------------------------------------------------------
# Download helpers
# ---------------------------------------------------------------------------


def _fetch_zip(url: str, dest: Path) -> bool:
    """Download url to dest atomically via a temp file. Returns True on success."""
    tmp = dest.with_suffix(".tmp.zip")
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, 4):
        try:
            print(f"  Fetching {url} …", flush=True)
            urllib.request.urlretrieve(url, tmp)
            size_mb = tmp.stat().st_size // (1024 * 1024)
            tmp.rename(dest)
            print(f"  Downloaded {size_mb:,} MB → {dest.relative_to(ROOT)}")
            return True
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                print(f"  not found (404) — skipping")
                tmp.unlink(missing_ok=True)
                return False
            print(f"  HTTP {exc.code} (attempt {attempt}/3)")
        except Exception as exc:  # noqa: BLE001
            print(f"  error: {exc} (attempt {attempt}/3)")
        tmp.unlink(missing_ok=True)
        if attempt < 3:
            time.sleep(2 ** attempt)
    print(f"ERROR: failed after 3 attempts: {url}", file=sys.stderr)
    return False


def download_files(requested: list[str], force: bool) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    already_exist = [f for f in requested if (DATA_DIR / f).exists() and not force]
    to_extract = [f for f in requested if f not in [x for x in already_exist]]

    for f in already_exist:
        size_kb = (DATA_DIR / f).stat().st_size // 1024
        print(f"  [skip] {f} — already exists ({size_kb:,} KB)")

    if not to_extract:
        print("\nAll requested files already exist. Use --force to re-download.")
        return

    zip_path = DATA_DIR / "_dataset.zip"
    if not zip_path.exists():
        print(f"\nDownloading dataset zip from Kaggle …")
        if not _fetch_zip(DATASET_URL, zip_path):
            sys.exit(1)
    else:
        print(f"\n  [skip] {zip_path.relative_to(ROOT)} — already exists (use --force to re-download)")

    print(f"\nExtracting {len(to_extract)} file(s) …")
    with zipfile.ZipFile(zip_path) as zf:
        available = {Path(n).name: n for n in zf.namelist()}
        for f in to_extract:
            if f not in available:
                print(f"  [warn] {f} not found in zip — skipping")
                continue
            dest = DATA_DIR / f
            with zf.open(available[f]) as src, open(dest, "wb") as out:
                out.write(src.read())
            size_kb = dest.stat().st_size // 1024
            print(f"  {f}  ({size_kb:,} KB)")

    if not force:
        print(f"\n  Tip: the zip is kept at {zip_path.relative_to(ROOT)} to avoid re-downloading.")
        print(f"       Delete it once you've extracted everything you need.")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download NBA data from Kaggle (no login required).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--files",
        nargs="+",
        choices=ALL_FILES,
        metavar="FILE",
        default=ALL_FILES,
        help="File(s) to extract (default: all). The full zip is always downloaded.",
    )
    parser.add_argument(
        "--list-files",
        action="store_true",
        help="Print available files with descriptions and exit.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download the zip and re-extract files that already exist.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.list_files:
        print(f"\nFiles in dataset '{DATASET_SLUG}':\n")
        width = max(len(f) for f in ALL_FILES)
        for f in ALL_FILES:
            print(f"  {f:<{width}}  {FILE_DESCRIPTIONS[f]}")
        print()
        return

    download_files(args.files, args.force)
    print("\nDone.")


if __name__ == "__main__":
    main()
