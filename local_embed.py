# local_embed.py
import os
from functools import lru_cache
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

load_dotenv()

# مدل پیشنهادی (سبک، چندزبانه، مناسب فارسی)
DEFAULT_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
EMBED_MODEL = os.getenv("LOCAL_EMBED_MODEL", DEFAULT_MODEL)

@lru_cache(maxsize=1)
def _get_model():
    # روی CPU هم خوب کار می‌کند
    return SentenceTransformer(EMBED_MODEL)

def local_embed(texts: list[str]) -> list[list[float]]:
    model = _get_model()
    # normalize_embeddings=True باعث بهتر شدن cosine می‌شود
    emb = model.encode(
        texts,
        batch_size=32,
        show_progress_bar=False,
        normalize_embeddings=True,
    )
    return emb.tolist()