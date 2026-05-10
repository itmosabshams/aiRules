import os, requests
from dotenv import load_dotenv

load_dotenv()
key = os.getenv("AVALAI_API_KEY")

r = requests.get(
    "https://api.avalai.ir/v1/models",
    headers={"Authorization": f"Bearer {key}"},
    timeout=30,
)

data = r.json()

print("=== EMBEDDING MODELS ===")
for m in data.get("data", []):
    mid = m.get("id", "")
    if "embed" in mid.lower():
        print(mid)