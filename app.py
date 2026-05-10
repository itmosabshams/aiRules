import os
import re
import requests
import chromadb
from dotenv import load_dotenv
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from local_embed import local_embed

load_dotenv()

# -------------------- کلاس Embedding Function برای ChromaDB نسخه جدید --------------------
class EF:
    """
    کلاس wrapper برای chromadb - مطابق با استاندارد جدید
    """
    def __call__(self, input):
        """
        متد مورد نیاز chromadb (input: list of strings)
        """
        return local_embed(input)

# -------------------- Lifespan برای استارتاپ --------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        local_embed(["warmup"])
    except Exception:
        pass
    yield

# -------------------- FastAPI --------------------
app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# -------------------- AvalAI Chat Config --------------------
AVALAI_API_KEY = os.getenv("AVALAI_API_KEY")
if not AVALAI_API_KEY:
    raise RuntimeError("AVALAI_API_KEY در فایل .env پیدا نشد")

AVALAI_CHAT_URL = "https://api.avalai.ir/v1/chat/completions"
CHAT_MODEL = os.getenv("AVALAI_CHAT_MODEL", "gpt-5.2-chat")

session = requests.Session()

# -------------------- Chroma Config --------------------
CHROMA_DIR = "chroma_db"
COLLECTION_NAME = "docs_fa"

client = chromadb.PersistentClient(path=CHROMA_DIR)

# ایجاد شیء از کلاس EF
embedding_function = EF()

collection = client.get_or_create_collection(
    name=COLLECTION_NAME,
    embedding_function=embedding_function,
    metadata={"hnsw:space": "cosine"},
)

TOP_K = 7
MAX_CONTEXT_CHARS = 9000

# -------------------- Helpers --------------------
FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
EN_DIGITS = "0123456789"
TRANS_TO_EN = str.maketrans(FA_DIGITS, EN_DIGITS)

def normalize_query(text: str) -> str:
    t = (text or "").strip()
    t = t.translate(TRANS_TO_EN)
    t = re.sub(r"\s+", " ", t)
    return t

def call_chat(messages, timeout=45) -> str:
    r = session.post(
        AVALAI_CHAT_URL,
        headers={
            "Authorization": f"Bearer {AVALAI_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": CHAT_MODEL,
            "messages": messages,
        },
        timeout=timeout,
    )
    if r.status_code != 200:
        raise RuntimeError(r.text)
    data = r.json()
    return (data.get("choices", [{}])[0].get("message", {}).get("content") or "").strip()

def build_context_strong_fast(question: str, top_k: int = TOP_K) -> str:
    q0 = normalize_query(question)
    queries = [q0]
    
    if any(k in q0 for k in ["تبصره", "ماده", "بند"]):
        queries.append("متن کامل " + q0)
    
    if any(k in q0 for k in ["الحاق", "اصلاح", "مصوب"]):
        queries.append(q0 + " متن")
    
    merged = []
    seen = set()
    per_query = max(4, top_k // 2)
    
    for q in queries:
        try:
            res = collection.query(query_texts=[q], n_results=per_query)
            docs = (res.get("documents") or [[]])[0]
            metas = (res.get("metadatas") or [[]])[0]
            
            for d, m in zip(docs, metas):
                if not d:
                    continue
                key = (m.get("source_file"), m.get("para_start"), m.get("para_end"), d[:160])
                if key in seen:
                    continue
                seen.add(key)
                merged.append(d)
        except Exception as e:
            print(f"Error in query: {e}")
            continue
        
        if len(merged) >= top_k:
            break
    
    if not merged:
        return ""
    
    parts = []
    total_chars = 0
    
    for d in merged[:top_k]:
        block = d.strip()
        if total_chars + len(block) > MAX_CONTEXT_CHARS:
            break
        parts.append(block)
        total_chars += len(block)
    
    return "\n\n---\n\n".join(parts)

def rag_answer(question: str) -> dict:
    context = build_context_strong_fast(question, top_k=TOP_K)
    
    if not context.strip():
        return {"answer": "برای این سؤال، اطلاعات کافی در مستندات موجود نیست."}
    
    system_prompt = (
        "تو یک دستیار متخصص قوانین و مقررات شهرسازی ایران هستی. "
        "فقط و فقط بر اساس CONTEXT پاسخ بده و چیزی خارج از آن حدس نزن. "
        "اگر برای بخشی از سوال اطلاعات کافی در CONTEXT نیست، همان بخش را با جمله "
        "«برای این بخش، اطلاعات کافی در مستندات موجود نیست.» مشخص کن.\n\n"
        "پاسخ را ساختاریافته بده:\n"
        "1) جمع‌بندی کوتاه\n"
        "2) تحلیل مرحله‌ای (گام 1، گام 2، ...)\n"
        "3) اقدام پیشنهادی/رویه عملی (چک‌لیست)\n"
        "4) نکات/استثناها\n"
    )
    
    user_prompt = f"CONTEXT:\n{context}\n\nQUESTION:\n{question}"
    
    try:
        answer = call_chat(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            timeout=45,
        )
        return {"answer": answer or "پاسخی دریافت نشد"}
    except RuntimeError as e:
        return {"error": str(e)}

# -------------------- Routes --------------------
@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    try:
        with open("templates/index.html", "r", encoding="utf-8") as f:
            html_content = f.read()
        return HTMLResponse(content=html_content)
    except Exception as e:
        return HTMLResponse(content=f"<h2>خطا در بارگذاری صفحه:</h2><pre>{str(e)}</pre>", status_code=500)

@app.get("/login", response_class=HTMLResponse)
def login(request: Request):
    try:
        with open("templates/login.html", "r", encoding="utf-8") as f:
            html_content = f.read()
        return HTMLResponse(content=html_content)
    except Exception:
        return HTMLResponse(content="<h2>صفحه ورود - در حال ساخت</h2>")

@app.post("/api/ask")
async def ask(request: Request):
    body = await request.json()
    question = (body.get("question") or "").strip()
    
    if not question:
        return JSONResponse({"error": "سوال خالی است"}, status_code=400)
    
    result = rag_answer(question)
    
    if "error" in result:
        return JSONResponse(result, status_code=500)
    
    return result