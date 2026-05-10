const messages = document.getElementById("messages");
const question = document.getElementById("question");
const sendBtn = document.getElementById("sendBtn");
const statusEl = document.getElementById("status");

function addMsg(role, text) {
  const wrap = document.createElement("div");
  wrap.className = `msg ${role}`;
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;
  wrap.appendChild(bubble);
  messages.appendChild(wrap);
  messages.scrollTop = messages.scrollHeight;
}

function addSources(sources) {
  if (!sources || !sources.length) return;

  const wrap = document.createElement("div");
  wrap.className = "msg bot";

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = "منابع مرتبط:\n";
  bubble.style.whiteSpace = "pre-wrap";

  sources.slice(0, 5).forEach((s, i) => {
    const fn = s.filename || "file";
    const sc = (s.score !== undefined && s.score !== null) ? ` | score: ${Number(s.score).toFixed(3)}` : "";
    bubble.textContent += `\n${i+1}) ${fn}${sc}\n${(s.text || "").slice(0, 300)}\n`;
  });

  wrap.appendChild(bubble);
  messages.appendChild(wrap);
  messages.scrollTop = messages.scrollHeight;
}

async function send() {
  const q = (question.value || "").trim();
  if (!q) return;

  addMsg("user", q);
  question.value = "";
  statusEl.textContent = "در حال پردازش…";
  sendBtn.disabled = true;

  try {
    const r = await fetch("/api/ask", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({question: q})
    });

    const data = await r.json();
    if (!r.ok) {
      addMsg("bot", data.error || "خطا");
      statusEl.textContent = "";
      return;
    }

    addMsg("bot", data.answer || "(پاسخی دریافت نشد)");
    addSources(data.sources);

    statusEl.textContent = "";
  } catch (e) {
    addMsg("bot", "خطای اتصال به سرور");
    statusEl.textContent = "";
  } finally {
    sendBtn.disabled = false;
    question.focus();
  }
}

sendBtn?.addEventListener("click", send);

question?.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    send();
  }
});