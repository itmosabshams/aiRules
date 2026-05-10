import os
import requests
from dotenv import load_dotenv

load_dotenv()

AVALAI_API_KEY = os.getenv("AVALAI_API_KEY")
AVALAI_EMBED_URL = "https://api.avalai.ir/v1/embeddings"

EMBED_MODEL = os.getenv("AVALAI_EMBED_MODEL", "cohere.embed-multilingual-v3")

def avalai_embed(texts: list[str]) -> list[list[float]]:
    if not AVALAI_API_KEY:
        raise RuntimeError("AVALAI_API_KEY در فایل .env پیدا نشد")

    r = requests.post(
        AVALAI_EMBED_URL,
        headers={
            "Authorization": f"Bearer {AVALAI_API_KEY}",
            "Content-Type": "application/json",
        },
        json={"model": EMBED_MODEL, "input": texts},
        timeout=60,
    )

    if r.status_code != 200:
        raise RuntimeError(f"Embeddings error: {r.status_code} | {r.text}")

    data = r.json()
    return [item["embedding"] for item in data["data"]]