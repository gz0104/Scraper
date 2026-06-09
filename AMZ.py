import os
import requests
from dotenv import load_dotenv

load_dotenv()

KEYAPI_TOKEN = os.getenv("KEYAPI_TOKEN")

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


if __name__ == "__main__":
    products = get_amazon_best_sellers("software")

    for product in products:
        print(
            f"#{product['rank']} - "
            f"{product['product_title']} "
            f"({product['product_price']})"
        )