import json
import os
import urllib.request
import ssl
from retrocode import config
from retrocode.utils import log_to_file

class GeminiConfigManager:
    @staticmethod
    def load_config():
        if hasattr(config, "GEMINI_CONFIG_PATH") and os.path.exists(config.GEMINI_CONFIG_PATH):
            try:
                with open(config.GEMINI_CONFIG_PATH, "r") as f:
                    return json.load(f)
            except Exception as e:
                log_to_file(f"AI Config Load Error: {e}")
                return {}
        return {"api_key": "", "model": "gemini-1.5-flash"}

    @staticmethod
    def load_api_key():
        config_data = GeminiConfigManager.load_config()
        return config_data.get("api_key")

    @staticmethod
    def save_config(api_key, model=None):
        if not hasattr(config, "GEMINI_CONFIG_PATH"):
            return False
        data = {"api_key": api_key, "model": model}
        try:
            with open(config.GEMINI_CONFIG_PATH, "w") as f:
                json.dump(data, f, indent=4)
            try:
                os.chmod(config.GEMINI_CONFIG_PATH, 0o600)
            except:
                pass
            return True
        except Exception as e:
            log_to_file(f"AI Config Save Error: {e}")
            return False

    @staticmethod
    def fetch_models(api_key):
        """Fetch available Gemini models from Google API using standard urllib."""
        api_key = api_key.strip()
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
        
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE

            req = urllib.request.Request(url, headers={'User-Agent': 'RetroCode/1.0'})
            
            with urllib.request.urlopen(req, timeout=10, context=ctx) as response:
                if response.status == 200:
                    models_data = json.loads(response.read().decode())
                    models = [
                        m["name"].replace("models/", "") 
                        for m in models_data.get("models", []) 
                        if "generateContent" in m.get("supportedGenerationMethods", [])
                    ]
                    return sorted(models)
                else:
                    log_to_file(f"Gemini API returned status {response.status}")
                    return []
        except Exception as e:
            log_to_file(f"Gemini API Fetch Error: {str(e)}")
            return []
