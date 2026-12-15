from pathlib import Path

from analyze_and_plot import analyze_all
from build_website import build_website
from fetch_data import fetch_all

CACHE_DIR = Path("cache")
OUTPUT_DIR = Path("output")


def main() -> None:
    fetch_all(cache_dir=CACHE_DIR, output_dir=OUTPUT_DIR)
    results = analyze_all(cache_dir=CACHE_DIR, output_dir=OUTPUT_DIR)
    build_website(results=results, output_dir=OUTPUT_DIR)


if __name__ == "__main__":
    main()
