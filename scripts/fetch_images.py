"""One-time script: scrape IKEA product image URLs → frontend/public/furniture_images.json

Run with: uv run python scripts/fetch_images.py
"""

import json
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import kagglehub
import requests
from bs4 import BeautifulSoup
from kagglehub import KaggleDatasetAdapter

OUTPUT = Path("frontend/public/furniture_images.json")
TIMEOUT = 10
DELAY = 1.0

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}


def extract_image_url(html: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")

    og = soup.find("meta", property="og:image")
    if og and og.get("content"):
        return og["content"]

    for cls in ("product", "pip-media", "range-image"):
        container = soup.find(class_=lambda c: c and cls in c)
        if container:
            img = container.find("img")
            if img and img.get("src"):
                return img["src"]

    return None


def main():
    print("=== IKEA Image URL Scraper ===")

    # Idempotency check
    if OUTPUT.exists():
        try:
            existing = json.loads(OUTPUT.read_text(encoding="utf-8"))
            if len(existing) > 500:
                print(f"Already complete ({len(existing)} entries), skipping.")
                return
            else:
                print(f"Found incomplete output ({len(existing)} entries), re-running.")
        except Exception as e:
            print(f"Could not read existing output ({e}), re-running.")

    print("Loading IKEA dataset...")
    try:
        df = kagglehub.dataset_load(KaggleDatasetAdapter.PANDAS, "thedevastator/ikea-product", "ikea.csv")
    except Exception as e:
        print(f"ERROR loading dataset: {e}")
        sys.exit(1)

    df = df[df["sellable_online"] == True].drop_duplicates(subset="item_id").reset_index(drop=True)
    print(f"Loaded {len(df)} sellable unique items")
    print(f"Output → {OUTPUT.resolve()}\n")

    results: dict[str, str | None] = {}
    found = 0
    failed = 0

    for i, row in df.iterrows():
        name = str(row["name"])
        url = str(row["link"])
        idx = i + 1

        try:
            resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
            resp.raise_for_status()
            image_url = extract_image_url(resp.text)
            results[name] = image_url
            if image_url:
                found += 1
                status = "found"
            else:
                failed += 1
                status = "no image"
        except requests.exceptions.Timeout:
            results[name] = None
            failed += 1
            status = "TIMEOUT"
            print(f"  [WARN] [{idx}] {name} timed out")
        except requests.exceptions.HTTPError as e:
            results[name] = None
            failed += 1
            status = f"HTTP {e.response.status_code}"
            print(f"  [WARN] [{idx}] {name} → {status}")
        except Exception as e:
            results[name] = None
            failed += 1
            status = f"ERROR: {type(e).__name__}: {e}"
            print(f"  [WARN] [{idx}] {name} → {status}")

        if idx % 10 == 0 or idx == len(df):
            pct = round(found / idx * 100)
            print(f"[{idx}/{len(df)}] {name} → {status}  (found so far: {found}/{idx}, {pct}%)")
            sys.stdout.flush()

        time.sleep(DELAY)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    total = len(df)
    print(f"\n=== Done ===")
    print(f"Found:   {found}/{total} ({round(found/total*100)}%)")
    print(f"Failed:  {failed}/{total}")
    print(f"Saved to {OUTPUT.resolve()}")


if __name__ == "__main__":
    main()
