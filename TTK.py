import os
import requests
from dotenv import load_dotenv

load_dotenv()
# Configuration
APIFY_TOKEN = "YOUR_APIFY_API_TOKEN"  # Replace with your Apify token
# We use a pre-built TikTok scraper actor on Apify
DATASET_URL = f"https://api.apify.com/v2/acts/apify~tiktok-scraper/run-sync-get-dataset-items?token={APIFY_TOKEN}"
KEYAPI_TOKEN= os.getenv("KEYAPI_TOKEN")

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

def get_trending_products(product_id,start_date,end_date,page_num=1,page_size=10):
    url = "https://api.keyapi.ai/v1/tiktok/product/trends/analytics"
    headers = {
        "Authorization": f"Bearer {KEYAPI_TOKEN}",
        "Accept": "application/json"
    }

    params = {
        "product_id": product_id,
        "start_date": start_date,
        "end_date": end_date,
        "page_num": page_num,
        "page_size": page_size,
    }

    try:
        response = requests.get(
            url,
            headers=headers,
            params=params,
            timeout=15
        )

        response.raise_for_status()

        data = response.json()

        if data.get("code") != 0:
            raise Exception(
                f"API Error: {data.get('message')}"
            )
        return data

    except requests.exceptions.Timeout:
        raise Exception("Request timed out")
    except requests.exceptions.RequestException as e:
        raise Exception(f"Request failed: {e}")


def get_product_list(region,page_num=1,page_size=10,**filters):
    url = 'https://api.keyapi.ai/v1/tiktok/product/list/analytics'

    headers = {
        "Authorization": f"Bearer {KEYAPI_TOKEN}",
        "Accept": "application/json"
    }

    params = {
        "region": region,
        "page_num": page_num,
        "page_size": page_size,
    }

    params.update(
        {k: v for k,v in filters.items() if v is not None}
    )

    try:
        response = requests.get(
            url,
            headers=headers,
            params=params,
            timeout=15
        )

        if not response.ok:
            print("status:", response.status_code)
            print("Response:",response.text)

        response.raise_for_status()

        data= response.json()
        if data.get("code") != 0:
            raise Exception(
                f"API Error: {data.get('message')}"
            )
        return data

    except requests.exceptions.Timeout:
        raise Exception("Request time out")

    except requests.exceptions.RequestException as e:
        raise Exception(f"Request failed: {e}")

if __name__ == "__main__":
    #get_trending_tiktok()

    # products = get_trending_products(
    #     product_id='1729649010208641832',
    #     start_date="2026-04-01",
    #     end_date="2026-05-01",
    # )
    #
    # for row in products["data"]:
    #     print(
    #         f"{row['dt']} | "
    #         f"Sales: {row['total_sale_cnt']} | "
    #         f"GMV: {row['total_sale_gmv_amt']}"
    #     )

    products = get_product_list(
        region="US",
        sales_trend_flag=1,
        min_total_sale_cnt=1000,
        max_total_sale_cnt=10000,
        max_total_ifl_cnt=20,
        max_total_video_cnt=50,
        product_sort_field=4,
        sort_type=1
    )

    for p in products["data"]:
        print(
            p['product_name'],
            p['total_sale_cnt']
        )