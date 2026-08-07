import sys
import os

# Add src to path
sys.path.append(os.path.abspath("src"))

from retrocode.git_utils import GitCredentialsManager, inject_git_creds
from retrocode import config

# Test inject_git_creds
url = "https://github.com/user/repo.git"
user = "myuser"
token = "mytoken"
expected = "https://myuser:mytoken@github.com/user/repo.git"
result = inject_git_creds(url, user, token)
print(f"URL Injection Test: {'Passed' if result == expected else 'Failed'}")
print(f"Result: {result}")

# Test Credentials Manager
config.GIT_CREDS_PATH = "test_creds.json"
if os.path.exists(config.GIT_CREDS_PATH):
    os.remove(config.GIT_CREDS_PATH)

GitCredentialsManager.save_credentials("testuser", "testtoken")
loaded = GitCredentialsManager.load_credentials()
print(f"Credentials Save/Load Test: {'Passed' if loaded and loaded['username'] == 'testuser' else 'Failed'}")

if os.path.exists(config.GIT_CREDS_PATH):
    os.remove(config.GIT_CREDS_PATH)
