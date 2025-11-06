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
OUT_DIR = "export_october_articles"

# Create output directories
os.makedirs(OUT_DIR, exist_ok=True)
IMAGES_DIR = os.path.join(OUT_DIR, "images")
os.makedirs(IMAGES_DIR, exist_ok=True)

def fetch(url):
    print("Fetching:", url)
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    return r.text

def slugify(text):
    text = re.sub(r'%[0-9A-Fa-f]{2}', '-', text)  # remove URL encoded chars
    return re.sub(r'[^0-9a-zA-Z\-]+', '-', text).strip('-').lower()

def format_date(date_str):
    """
    Convert 'October 2025' → '2025-10-01' (ISO format for WPForms)
    """
    try:
        date_obj = datetime.strptime(date_str, "%B %Y")
        return date_obj.strftime("%Y-%m-%d")
    except ValueError:
        return date_str  # fallback if it doesn't match pattern

# Step 1: Get all October 2025 article links
html = fetch(urljoin(BASE_URL, START_PATH))
soup = BeautifulSoup(html, "html.parser")

article_links = []

# Find accordion for Oct 2025
oct_panel = soup.select_one("#section-Oct-2025 .list-group")
if oct_panel:
    for a in oct_panel.select("a.list-group-item"):
        href = a.get("href")
        if href:
            full_url = urljoin(BASE_URL, href)
            if full_url not in article_links:
                article_links.append(full_url)

print(f"Found {len(article_links)} October 2025 articles")

all_articles = []

# Step 2: Scrape each article
for url in article_links:
    try:
        html = fetch(url)
        soup = BeautifulSoup(html, "html.parser")

        # Title
        title_tag = soup.select_one("h1, h2")
        title = title_tag.get_text(strip=True) if title_tag else "Untitled"

        # --- Improved content extraction ---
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

        # Remove share links if present
        for share in content_div.select("ul.share-links"):
            share.decompose()

        # Date
        date_text = "October 2025"
        formatted_date = format_date(date_text)

        img_urls = []
        content_html = ""
        content_text = ""

        if content_div:
            # --- Update only content_html img URLs ---
            for img in content_div.select("img"):
                img_url = img.get("src") or img.get("data-src")
                if img_url:
                    # Convert relative URL to absolute URL first
                    if img_url.startswith("/"):
                        img_url = urljoin(BASE_URL, img_url)

                    # Rewrite to new website for content_html
                    new_img_url = img_url.replace(
                        "https://www.grainsa.co.za/upload/images/",
                        "https://grainsa-co-za.stylistichosting.co.uk/wp-content/uploads/2025/11/"
                    )
                    img['src'] = new_img_url  # Only updates content_html

            # --- Convert all h2 and h3 tags to h4 ---
            for tag in content_div.find_all(["h2", "h3"]):
                tag.name = "h4"

            # Convert to HTML and plain text
            content_html = str(content_div)
            content_text = content_div.get_text(" ", strip=True)

            # --- Keep images array unchanged ---
            for img in content_div.select("img"):
                img_url = img.get("src") or img.get("data-src")
                if img_url:
                    # Optional: collect original image URLs, leave as-is
                    img_urls.append(img_url)

        article = {
            "title": title,
            "url": url,
            "date": formatted_date,  # ✅ now in YYYY-MM-DD format
            "content_text": content_text,
            "content_html": content_html,
            "images": img_urls,  # kept as-is
        }
        all_articles.append(article)
        print("✅ Fetched article:", title)

        time.sleep(1)  # polite delay
    except Exception as e:
        print("Error fetching", url, e)

# Step 3: Save JSON
json_path = os.path.join(OUT_DIR, "october_articles.json")
with open(json_path, "w", encoding="utf8") as f:
    json.dump(all_articles, f, indent=2, ensure_ascii=False)

# Step 4: Save CSV
csv_path = os.path.join(OUT_DIR, "october_articles.csv")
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

print(f"✅ Done! Saved {len(all_articles)} articles.")
print(f"JSON: {json_path}")
print(f"CSV: {csv_path}")
print(f"Images folder: {IMAGES_DIR}")
