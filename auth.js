const form = document.getElementById("loginForm");
const email = document.getElementById("email");
const password = document.getElementById("password");
const statusEl = document.getElementById("loginStatus");

function setStatus(t) {
  statusEl.textContent = t || "";
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  setStatus("در حال بررسی...");

  try {
    const res = await fetch("/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: (email.value || "").trim(),
        password: (password.value || "").trim()
      })
    });

    const data = await res.json();
    if (data.ok) {
      setStatus("ورود موفق (نمایشی) ✅ در حال انتقال...");
      setTimeout(() => (window.location.href = "/"), 700);
    } else {
      setStatus(data.message || "ورود ناموفق.");
    }
  } catch (err) {
    setStatus("خطا در ارتباط با سرور.");
  }
});