import os
import requests
from dotenv import load_dotenv
from apify_client import ApifyClient
import pandas as pd

load_dotenv()

KEYAPI_TOKEN = os.getenv("KEYAPI_TOKEN")
APIFY_TOKEN = os.getenv("APIFY_TOKEN")

client = ApifyClient(os.getenv("APIFY_TOKEN"))


"""
This function uses keyapi
"""
def get_amazon_best_sellers(
    category,
    seller_type="BEST_SELLERS",
    page=1,
    country="US"
):
    url = "https://api.keyapi.ai/v1/amazon/best-sellers"

    headers = {
        "Authorization": f"Bearer {KEYAPI_TOKEN}",
        "Accept": "application/json"
    }

    params = {
        "category": category,
        "type": seller_type,
        "page": page,
        "country": country
    }

    try:
        response = requests.get(
            url,
            headers=headers,
            params=params,
            timeout=30
        )

        response.raise_for_status()

        data = response.json()

        if data.get("code") != 0:
            raise Exception(
                f"API Error: {data.get('message')}"
            )

        return data["data"]["best_sellers"]

    except requests.exceptions.Timeout:
        raise Exception("Request timed out")

    except requests.exceptions.RequestException as e:
        raise Exception(f"Request failed: {e}")

"""
This function uses ApifyClient
Need to add in category urls 
"""
def amazon_best_sellers(max_item=15):
    run_input = {
        "categoryUrls": [
            "https://www.amazon.com/Best-Sellers-Electronics/zgbs/electronics/"
        ],
        "max_item": max_item,
        "proxyConfiguration": {
            "useApifyProxy": True
        }
    }
    try:
        run = client.actor("iHaiR8VIUt13olbXg").call(run_input=run_input)
        print("Run completed")
        print("Dataset ID:", run.default_dataset_id)
        results = []
        for item in client.dataset(
            run.default_dataset_id
        ).iterate_items():
            results.append(item)

        print(f"Retrieved {len(results)} results")

        for bproduct in results[:5]:
            print(bproduct)

        df = pd.DataFrame(results)
        df.to_csv(
            "amazon_best_seller.csv",
            index=False,
        )

        print(df.head())
    except Exception as e:
        print("Error:", e)

def get_movers_shakers():
    target_urls = [
        "https://www.amazon.com/gp/movers-and-shakers",
        "https://www.amazon.com/gp/movers-and-shakers/beauty",
    ]

    run_input = {
        "tcategoryUrls": target_urls,
        "marketPlace": "US",
        "maxItems": 20
    }

    try:
        run = client.actor("automation-lab/amazon-bestsellers-scraper").call(run_input=run_input)

        dataset_items = client.dataset(run.default_dataset_id).list_items().items
        print(f"Run completed: {len(dataset_items)} datasets")

        for item in dataset_items:
            category = item.get("CategoryName", "Unknown Category")
            rank = item.get("rank")
            name = item.get("name")

            print(f"[{category}] #{rank} - {name[:75]}")

        df = pd.DataFrame(dataset_items)
        df.to_csv(
            "amazon_movers&shakers.csv",
            index=False,
        )

        print(df.head())

    except Exception as e:
        print("Error:", e)


if __name__ == "__main__":
    # products = get_amazon_best_sellers("software")
    #
    # for product in products:
    #     print(
    #         f"#{product['rank']} - "
    #         f"{product['product_title']} "
    #         f"({product['product_price']})"
    #     )

    #amazon_best_sellers()
    get_movers_shakers()

