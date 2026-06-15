import os
import google_auth_oauthlib.flow

def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    client_secret_file = os.path.join(script_dir, "youtube_oauth_client.json")
    token_file = os.path.join(script_dir, "youtube_oauth_token.json")
    
    if not os.path.exists(client_secret_file):
        print(f"Error: {client_secret_file} not found.")
        return

    scopes = ["https://www.googleapis.com/auth/youtube.upload"]
    
    flow = google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file(
        client_secret_file, scopes
    )
    
    print("Opening browser for YouTube authentication...")
    credentials = flow.run_local_server(port=0)
    
    with open(token_file, "w") as f:
        f.write(credentials.to_json())
        
    print(f"Success! Token saved to {token_file}")

if __name__ == "__main__":
    main()
