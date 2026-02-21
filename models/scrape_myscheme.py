import argparse
import csv
import re
import xml.etree.ElementTree as ET
from html import unescape
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen


SITEMAP_URL = "https://www.myscheme.gov.in/sitemap.xml"


def fetch_text(url, timeout=20):
    req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def parse_sitemap_urls(sitemap_xml):
    root = ET.fromstring(sitemap_xml)
    urls = []
    for loc in root.findall(".//{*}loc"):
        value = (loc.text or "").strip()
        if value:
            urls.append(value)
    return urls


def extract_slug(url):
    path = urlparse(url).path.strip("/")
    if not path:
        return ""
    return path.split("/")[-1]


def extract_title(html):
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html, flags=re.IGNORECASE | re.DOTALL)
    if not title_match:
        return ""
    title = re.sub(r"\s+", " ", unescape(title_match.group(1))).strip()
    return title


def extract_meta_description(html):
    match = re.search(
        r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']',
        html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not match:
        return ""
    text = re.sub(r"\s+", " ", unescape(match.group(1))).strip()
    return text


def main():
    parser = argparse.ArgumentParser(description="Scrape MyScheme scheme URLs into a local CSV.")
    parser.add_argument("--sitemap", default=SITEMAP_URL, help="Sitemap URL")
    parser.add_argument("--limit", type=int, default=200, help="Max number of scheme pages to fetch")
    parser.add_argument(
        "--out",
        default=str(Path(__file__).resolve().parent / "myscheme_scraped.csv"),
        help="Output CSV path",
    )
    args = parser.parse_args()

    print(f"Fetching sitemap: {args.sitemap}")
    try:
        sitemap_xml = fetch_text(args.sitemap)
    except Exception as exc:
        print(f"Unable to fetch sitemap. Check internet/DNS and retry. Error: {exc}")
        return
    all_urls = parse_sitemap_urls(sitemap_xml)
    scheme_urls = [u for u in all_urls if "/schemes/" in u]
    if args.limit > 0:
        scheme_urls = scheme_urls[: args.limit]

    print(f"Scheme URLs found: {len(scheme_urls)}")
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    rows = []
    for idx, url in enumerate(scheme_urls, start=1):
        try:
            html = fetch_text(url, timeout=15)
            rows.append(
                {
                    "source_url": url,
                    "slug": extract_slug(url),
                    "page_title": extract_title(html),
                    "meta_description": extract_meta_description(html),
                }
            )
            if idx % 25 == 0:
                print(f"Fetched {idx}/{len(scheme_urls)} pages")
        except Exception:
            rows.append({"source_url": url, "slug": extract_slug(url), "page_title": "", "meta_description": ""})

    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["source_url", "slug", "page_title", "meta_description"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"Saved scraped CSV: {out_path}")


if __name__ == "__main__":
    main()
