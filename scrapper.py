import os
import re
import time
import json
import csv
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from datetime import datetime

BASE_URL = "https://www.grainsa.co.za"
START_PATH = "/farmer-development"

# Months to scrape
MONTHS = ["January", "February", "March", "April", "May", "June"]
YEAR = "2025"

# -------------------------------
# Helper functions
# -------------------------------

def fetch(url):
    print("Fetching:", url)
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    return r.text

def slugify(text):
    text = re.sub(r'%[0-9A-Fa-f]{2}', '-', text)
    return re.sub(r'[^0-9a-zA-Z\-]+', '-', text).strip('-').lower()

def format_date(date_str):
    """Convert 'July 2025' → '2025-07-01'"""
    try:
        date_obj = datetime.strptime(date_str, "%B %Y")
        return date_obj.strftime("%Y-%m-%d")
    except ValueError:
        return date_str

# -------------------------------
# Main scraper loop per month
# -------------------------------
for TARGET_MONTH in MONTHS:
    TARGET_SLUG = f"{TARGET_MONTH[:3]}-{YEAR}"  # e.g. "Jan-2025"
    OUT_DIR = f"export_{TARGET_MONTH.lower()}_articles"

    os.makedirs(OUT_DIR, exist_ok=True)
    IMAGES_DIR = os.path.join(OUT_DIR, "images")
    os.makedirs(IMAGES_DIR, exist_ok=True)

    print("=" * 60)
    print(f"🔍 Scraping {TARGET_MONTH} {YEAR}")
    print("=" * 60)

    # Step 1: Get all article links for this month
    html = fetch(urljoin(BASE_URL, START_PATH))
    soup = BeautifulSoup(html, "html.parser")
    article_links = []

    # Find accordion section for this month
    panel_selector = f"#section-{TARGET_SLUG} .list-group"
    month_panel = soup.select_one(panel_selector)

    if month_panel:
        for a in month_panel.select("a.list-group-item"):
            href = a.get("href")
            if href:
                full_url = urljoin(BASE_URL, href)
                if full_url not in article_links:
                    article_links.append(full_url)

    print(f"Found {len(article_links)} {TARGET_MONTH} {YEAR} articles")

    all_articles = []

    # Step 2: Scrape each article
    for url in article_links:
        try:
            html = fetch(url)
            soup = BeautifulSoup(html, "html.parser")

            # Title
            title_tag = soup.select_one("h1, h2")
            title = title_tag.get_text(strip=True) if title_tag else "Untitled"

            # Content
            content_div = None
            candidates = soup.select("div.min-height.padding-top-5.position-rel")
            for c in candidates:
                if len(c.find_all(["p", "img", "h1", "h2", "h3"])) > 2:
                    content_div = c
                    break
            if not content_div:
                content_div = soup.select_one("div.article-content, article, div.main-content")
            if not content_div:
                content_div = soup.body

            # Remove share links
            for share in content_div.select("ul.share-links"):
                share.decompose()

            # Date
            date_text = f"{TARGET_MONTH} {YEAR}"
            formatted_date = format_date(date_text)

            img_urls = []
            content_html = ""
            content_text = ""

            if content_div:
                # Fix image URLs + download images
                for img in content_div.select("img"):
                    img_url = img.get("src") or img.get("data-src")
                    if img_url:
                        full_img_url = urljoin(BASE_URL, img_url)
                        img_urls.append(full_img_url)
                        img["src"] = full_img_url

                        # Download images
                        fname = slugify(os.path.basename(urlparse(img_url).path))
                        path = os.path.join(IMAGES_DIR, fname)
                        if not os.path.exists(path):
                            for attempt in range(3):
                                try:
                                    with open(path, "wb") as f:
                                        f.write(requests.get(full_img_url, timeout=30).content)
                                    break
                                except Exception as e:
                                    print(f"Attempt {attempt+1} failed for image:", img_url, e)
                                    time.sleep(2)

                # Convert h2/h3 to h4
                for tag in content_div.find_all(["h2", "h3"]):
                    tag.name = "h4"

                content_html = str(content_div)
                content_text = content_div.get_text(" ", strip=True)

            article = {
                "title": title,
                "url": url,
                "date": formatted_date,
                "content_text": content_text,
                "content_html": content_html,
                "images": img_urls,
            }

            all_articles.append(article)
            print("✅ Fetched article:", title)
            time.sleep(1)

        except Exception as e:
            print("Error fetching", url, e)

    # Step 3: Save JSON
    json_path = os.path.join(OUT_DIR, f"{TARGET_MONTH.lower()}_articles.json")
    with open(json_path, "w", encoding="utf8") as f:
        json.dump(all_articles, f, indent=2, ensure_ascii=False)

    # Step 4: Save CSV
    csv_path = os.path.join(OUT_DIR, f"{TARGET_MONTH.lower()}_articles.csv")
    with open(csv_path, "w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=["title", "url", "date", "content_text", "images"])
        writer.writeheader()
        for art in all_articles:
            writer.writerow({
                "title": art["title"],
                "url": art["url"],
                "date": art["date"],
                "content_text": art["content_text"],
                "images": ", ".join(art["images"]),
            })

    print(f"✅ Done! Saved {len(all_articles)} {TARGET_MONTH} {YEAR} articles.")
    print(f"JSON: {json_path}")
    print(f"CSV: {csv_path}")
    print(f"Images folder: {IMAGES_DIR}\n")

print("🎉 ALL DONE — Scraped January to June 2025!")
