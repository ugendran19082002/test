# File: auth.py

import requests
import urllib.parse
import webbrowser
from fastapi import FastAPI, Request
import uvicorn
from threading import Thread
from config import Config
import os
import time

app = FastAPI()
auth_code = None
auth_state = "secure_state"

@app.get("/")
async def callback(request: Request):
    global auth_code
    state = request.query_params.get("state")
    code = request.query_params.get("code")

    if state != auth_state:
        return {"error": "Invalid state parameter"}

    auth_code = code
    return {"message": "Login successful. You can close this window now."}

def run_server():
    uvicorn.run(app, host="127.0.0.1", port=5000, log_level="error")

def generate_auth_url():
    params = {
        "client_id": Config.CLIENT_ID,
        "redirect_uri": Config.REDIRECT_URI,
        "response_type": "code",
        "state": auth_state
    }
    return f"{Config.AUTH_URL}?{urllib.parse.urlencode(params)}"

def exchange_code_for_token(code):
    payload = {
        "code": code,
        "client_id": Config.CLIENT_ID,
        "client_secret": Config.CLIENT_SECRET,
        "redirect_uri": Config.REDIRECT_URI,
        "grant_type": "authorization_code"
    }

    headers = {
        "accept": "application/json",
        "Content-Type": "application/x-www-form-urlencoded"
    }

    response = requests.post(Config.TOKEN_URL, headers=headers, data=payload, timeout=10)

    if response.status_code != 200:
        raise Exception(f"Token exchange failed: {response.text}")

    return response.json()

def auto_login_and_get_token(timeout_seconds=120, force_refresh=False):
    global auth_code

    # Check for existing token in Config/env first
    existing_token = os.getenv("UPSTOX_ACCESS_TOKEN")
    if existing_token and existing_token != "your_token_here" and not force_refresh:
        print("Using existing access token found in .env")
        return existing_token

    print(f"Starting FastAPI authentication flow...")
    
    # Start FastAPI server in a background thread
    server_thread = Thread(target=run_server, daemon=True)
    server_thread.start()

    # Wait a bit for server to start
    time.sleep(1)

    print(f"Opening browser for login...")
    webbrowser.open(generate_auth_url())

    print("\n" + "="*50)
    print("ACTION REQUIRED:")
    print("1. Log in to Upstox in the browser window.")
    print(f"2. Your Redirect URI MUST be set to {Config.REDIRECT_URI}")
    print("="*50 + "\n")

    start_time = time.time()
    while auth_code is None:
        if time.time() - start_time > timeout_seconds:
            raise TimeoutError("Login timeout. User did not authenticate.")
        time.sleep(1)

    print("Authorization code received automatically. Exchanging for access token...")
    token_data = exchange_code_for_token(auth_code)

    access_token = token_data.get("access_token")
    if not access_token:
        raise Exception(f"Access token not found in response: {token_data}")

    save_token_to_env(access_token)
    print("Authentication successful and token saved to .env")
    return access_token

def save_token_to_env(token):
    env_path = ".env"
    lines = []

    if os.path.exists(env_path):
        with open(env_path, "r") as f:
            lines = f.readlines()

    updated = False
    for i, line in enumerate(lines):
        if line.startswith("UPSTOX_ACCESS_TOKEN="):
            lines[i] = f"UPSTOX_ACCESS_TOKEN={token}\n"
            updated = True

    if not updated:
        lines.append(f"UPSTOX_ACCESS_TOKEN={token}\n")

    with open(env_path, "w") as f:
        f.writelines(lines)
