import urllib.parse
from config import Config
import requests

def get_authorization_url():
    """Generates the URL for user to authorize the app."""
    params = {
        "client_id": Config.CLIENT_ID,
        "redirect_uri": Config.REDIRECT_URI,
        "response_type": "code",
        "state": "random_state_string" # Using a placeholder for state
    }
    url = f"{Config.AUTH_URL}?{urllib.parse.urlencode(params)}"
    return url

def get_access_token(code):
    """Exchanges the authorization code for an access token."""
    url = Config.TOKEN_URL
    headers = {
        'accept': 'application/json',
        'Content-Type': 'application/x-www-form-urlencoded',
    }
    data = {
        'code': code,
        'client_id': Config.CLIENT_ID,
        'client_secret': Config.CLIENT_SECRET,
        'redirect_uri': Config.REDIRECT_URI,
        'grant_type': 'authorization_code',
    }
    
    response = requests.post(url, headers=headers, data=data)
    return response.json()

def initiate_indie_token_request():
    """Initiates V3 Token Request (User approves via Mobile/WhatsApp)."""
    url = f"{Config.INDIE_TOKEN_REQUEST_URL}/{Config.CLIENT_ID}"
    headers = {
        'accept': 'application/json',
        'Content-Type': 'application/json',
    }
    data = {
        'client_secret': Config.CLIENT_SECRET
    }
    
    response = requests.post(url, headers=headers, json=data)
    return response.json()

def logout(access_token):
    """Invalidates the current session."""
    url = Config.LOGOUT_URL
    headers = {
        'Accept': 'application/json',
        'Authorization': f'Bearer {access_token}'
    }
    
    response = requests.delete(url, headers=headers)
    return response.json()

if __name__ == "__main__":
    print("--- Upstox V3 Auth Helper ---")
    print("Choose your authentication flow:")
    print("1. Standard OAuth (URL -> Browser -> Code -> Token)")
    print("2. Indie User Request (Approval via Mobile/WhatsApp -> Webhook)")
    print("3. Logout (Invalidate existing token)")
    
    choice = input("\nEnter choice (1, 2, or 3): ").strip()
    
    if choice == "1":
        # ... standard flow ...
        auth_url = get_authorization_url()
        print(f"\n1. Open this URL in your browser:\n{auth_url}")
        print("\n2. After logging in, copy the 'code' from the URL bar.")
        code = input("Paste the 'code' here: ").strip()
        
        if code:
            print("\nExchanging code for Access Token...")
            token_data = get_access_token(code)
            print("Response:", token_data)
            
    elif choice == "2":
        # ... indie flow ...
        print("\nInitiating Indie User Token Request...")
        response = initiate_indie_token_request()
        print("Response:", response)
        
    elif choice == "3":
        token = input("\nEnter access_token to logout: ").strip()
        if token:
            print("\nLogging out...")
            response = logout(token)
            print("Response:", response)
    else:
        print("Invalid choice.")
