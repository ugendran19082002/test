import requests
import json

access_token = "eyJ0eXAiOiJKV1QiLCJrZXlfaWQiOiJza192MS4wIiwiYWxnIjoiSFMyNTYifQ.eyJzdWIiOiI2RUJYSzMiLCJqdGkiOiI2OTk2MGMzMThmNzk2ZTVkODhhMWQ5MmIiLCJpc011bHRpQ2xpZW50IjpmYWxzZSwiaXNQbHVzUGxhbiI6ZmFsc2UsImlhdCI6MTc3MTQ0MTIwMSwiaXNzIjoidWRhcGktZ2F0ZXdheS1zZXJ2aWNlIiwiZXhwIjoxNzcxNDUyMDAwfQ.IwggDiMGWbHLsXzpz6GypVqAHPaQ4n0_O38R53kRGXY"
instrument_key = "MCX_FO|467013"
url = f"https://api.upstox.com/v3/historical-candle/intraday/{instrument_key}/minutes/15"

headers = {
    "Accept": "application/json",
    "Authorization": f"Bearer {access_token}"
}

print(f"Requesting URL: {url}")
response = requests.get(url, headers=headers)

print(f"Status Code: {response.status_code}")
try:
    data = response.json()
    print("Response JSON:")
    print(json.dumps(data, indent=2))
except Exception as e:
    print(f"Error parsing JSON: {e}")
    print(f"Raw Response: {response.text}")
