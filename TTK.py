import requests
from dotenv import load_dotenv

load_dotenv()
# Configuration
APIFY_TOKEN = "YOUR_APIFY_API_TOKEN"  # Replace with your Apify token
# We use a pre-built TikTok scraper actor on Apify
DATASET_URL = f"https://api.apify.com/v2/acts/apify~tiktok-scraper/run-sync-get-dataset-items?token={APIFY_TOKEN}"


def get_trending_tiktok():
    # Define what we want the scraper to look for
    json_payload = {
        "resultsPerPage": 10,
        "searchType": "video",
        "trendingResults": True,  # Target TikTok's trending feed
    }

    print("Fetching trending TikToks (this may take a few seconds to bypass anti-bot shields)...")
    response = requests.post(DATASET_URL, json=json_payload)

    if response.status_code == 201 or response.status_code == 200:
        videos = response.json()
        print("\n--- TOP TRENDING TIKTOKS OF THE DAY ---")
        for index, video in enumerate(videos, 1):
            author = video.get("author", {}).get("uniqueId", "Unknown")
            desc = video.get("text", "No description")
            play_count = video.get("playCount", 0)
            video_url = video.get("webVideoUrl", "")

            print(f"{index}. @{author} - {desc[:50]}...")
            print(f"   Views: {play_count:,}")
            print(f"   Link: {video_url}\n")
    else:
        print(f"Failed to fetch. Status code: {response.status_code}")
        print(response.text)


if __name__ == "__main__":
    get_trending_tiktok()