import json
import os
import urllib.request

from dotenv import load_dotenv

load_dotenv()


def configured():
    return bool(os.getenv("AZURE_OPENAI_ENDPOINT") and os.getenv("AZURE_OPENAI_API_KEY") and os.getenv("AZURE_OPENAI_DEPLOYMENT"))


def chat(system, user, max_tokens=900, temperature=0.2, as_json=False):
    if not configured():
        return None
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT").rstrip("/")
    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT")
    version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21")
    url = f"{endpoint}/openai/deployments/{deployment}/chat/completions?api-version={version}"
    payload = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
               "max_tokens": max_tokens, "temperature": temperature}
    if as_json:
        payload["response_format"] = {"type": "json_object"}
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "api-key": os.getenv("AZURE_OPENAI_API_KEY")})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())["choices"][0]["message"]["content"]
    except Exception as ex:
        return f"__error__ {ex}"
