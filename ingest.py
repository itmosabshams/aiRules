import os
import re
import uuid
from typing import List, Dict, Tuple

from docx import Document
import chromadb
from dotenv import load_dotenv

from local_embed import local_embed

load_dotenv()

DATA_DIR = "data/docs"
CHROMA_DIR = "chroma_db"
COLLECTION_NAME = "docs_fa"

MAX_CHARS = 1800
OVERLAP_CHARS = 200

def read_docx_paragraphs(path: str) -> List[Tuple[str, Dict]]:
    doc = Document(path)
    rows = []
    for i, p in enumerate(doc.paragraphs):
        text = (p.text or "").strip()
        if not text:
            continue
        text = re.sub(r"\s+", " ", text)
        rows.append((text, {"source_file": os.path.basename(path), "para_index": i}))
    return rows

def chunk_paragraphs(paragraphs, max_chars=MAX_CHARS, overlap_chars=OVERLAP_CHARS):
    chunks = []
    buf = ""
    meta_buf = []

    def flush():
        nonlocal buf, meta_buf
        if buf.strip():
            para_ids = [m["para_index"] for m in meta_buf]
            meta = {
                "source_file": meta_buf[0]["source_file"] if meta_buf else None,
                "para_start": min(para_ids) if para_ids else None,
                "para_end": max(para_ids) if para_ids else None,
            }
            chunks.append((buf.strip(), meta))
        buf, meta_buf = "", []

    for text, meta in paragraphs:
        if buf and (len(buf) + 1 + len(text) > max_chars):
            flush()
            buf, meta_buf = text, [meta]
        else:
            buf = (buf + "\n" + text) if buf else text
            meta_buf.append(meta)

    flush()

    if overlap_chars > 0 and len(chunks) > 1:
        overlapped = []
        for idx, (ch_text, ch_meta) in enumerate(chunks):
            if idx == 0:
                overlapped.append((ch_text, ch_meta))
                continue
            prev_text = overlapped[-1][0]
            overlap = prev_text[-overlap_chars:] if len(prev_text) > overlap_chars else prev_text
            overlapped.append((overlap + "\n" + ch_text, ch_meta))
        return overlapped

    return chunks

def main():
    client = chromadb.PersistentClient(path=CHROMA_DIR)

    class EF:
        def __call__(self, input: List[str]) -> List[List[float]]:
            return local_embed(input)

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=EF(),
        metadata={"hnsw:space": "cosine"},
    )

    if not os.path.isdir(DATA_DIR):
        raise RuntimeError(f"پوشه {DATA_DIR} وجود ندارد.")

    files = [f for f in os.listdir(DATA_DIR) if f.lower().endswith(".docx")]
    if not files:
        raise RuntimeError("هیچ فایل .docx داخل پوشه data/docs پیدا نشد.")

    total_added = 0

    for fname in files:
        fpath = os.path.join(DATA_DIR, fname)
        paragraphs = read_docx_paragraphs(fpath)
        chunks = chunk_paragraphs(paragraphs)

        ids, docs, metas = [], [], []
        for text, meta in chunks:
            ids.append(str(uuid.uuid4()))
            docs.append(text)
            metas.append(meta)

        collection.add(ids=ids, documents=docs, metadatas=metas)
        total_added += len(ids)
        print(f"✅ {fname}: {len(ids)} chunk اضافه شد.")

    print(f"\n🎉 DONE. total chunks = {total_added}")
    print(f"📦 DB: {CHROMA_DIR}/")

if __name__ == "__main__":
    main()