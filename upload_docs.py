import os
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

DOCS_DIR = Path("data/docs")
OUT_ID_FILE = Path("data/vector_store_id.txt")

def main():
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise SystemExit("OPENAI_API_KEY is not set. Put it in .env")

    if not DOCS_DIR.exists():
        raise SystemExit(f"Docs folder not found: {DOCS_DIR.resolve()}")

    files = sorted([p for p in DOCS_DIR.iterdir() if p.suffix.lower() == ".docx"])
    if not files:
        raise SystemExit(f"No .docx found in: {DOCS_DIR.resolve()}")

    client = OpenAI(api_key=api_key)

    vs_name = os.environ.get("VECTOR_STORE_NAME", "Razhman Urban Laws")

    # 1) Create vector store
    vector_store = client.vector_stores.create(name=vs_name)
    print("Vector store created:", vector_store.id)

    # 2) Upload files (purpose assistants is common for file_search)
    file_ids = []
    for p in files:
        print("Uploading:", p.name)
        with p.open("rb") as f:
            up = client.files.create(file=f, purpose="assistants")
            file_ids.append(up.id)

    # 3) Add files to vector store (and poll until processed)
    #    OpenAI will chunk + embed + index automatically :contentReference[oaicite:5]{index=5}
    batch = client.vector_stores.file_batches.create(
        vector_store_id=vector_store.id,
        file_ids=file_ids,
        # اگر خواستی بعداً chunking_strategy سفارشی هم می‌تونی بذاری (اختیاری) :contentReference[oaicite:6]{index=6}
    )
    print("File batch created:", batch.id)

    # Poll
    while True:
        b = client.vector_stores.file_batches.retrieve(vector_store_id=vector_store.id, batch_id=batch.id)
        print("Status:", b.status, " | counts:", b.file_counts)
        if b.status in ("completed", "failed", "cancelled"):
            break
        time.sleep(2)

    if b.status != "completed":
        raise SystemExit(f"Indexing not completed. Status={b.status}")

    OUT_ID_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_ID_FILE.write_text(vector_store.id, encoding="utf-8")
    print("Saved vector_store_id to:", OUT_ID_FILE.resolve())
    print("DONE ✅")

if __name__ == "__main__":
    main()