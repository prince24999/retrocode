import json
import os
from urllib.parse import urlparse, urlunparse
from retrocode import config

class GitCredentialsManager:
    @staticmethod
    def load_credentials():
        if os.path.exists(config.GIT_CREDS_PATH):
            try:
                with open(config.GIT_CREDS_PATH, "r") as f:
                    return json.load(f)
            except Exception:
                return None
        return None

    @staticmethod
    def save_credentials(username, token):
        data = {"username": username, "token": token}
        try:
            with open(config.GIT_CREDS_PATH, "w") as f:
                json.dump(data, f)
            # Restrict permissions: read/write for owner only
            os.chmod(config.GIT_CREDS_PATH, 0o600)
            return True
        except Exception:
            return False

def inject_git_creds(url, username, token):
    """
    Injects username and token into an HTTPS Git URL.
    Example: https://github.com/user/repo.git -> https://username:token@github.com/user/repo.git
    """
    parsed = urlparse(url)
    if parsed.scheme != "https":
        return url
    
    # Reconstruct netloc with credentials
    new_netloc = f"{username}:{token}@{parsed.hostname}"
    if parsed.port:
        new_netloc += f":{parsed.port}"
        
    new_parts = list(parsed)
    new_parts[1] = new_netloc
    return urlunparse(new_parts)
