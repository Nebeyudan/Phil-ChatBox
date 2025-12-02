const chatbox = document.getElementById("chatbox");
const userInput = document.getElementById("userInput");
const sendBtn = document.getElementById("sendBtn");
const saveBtn = document.getElementById("saveBtn");
const clearBtn = document.getElementById("clearBtn");
const rememberChk = document.getElementById("remember");

const LS_KEY = "philo_chat_history";

// ---- Restore from localStorage on load ----
(function restore() {
  const saved = localStorage.getItem(LS_KEY);
  if (!saved) return;
  try {
    const history = JSON.parse(saved);
    history.forEach(turn => addMessage(turn.role, turn.content, false));
  } catch {}
})();

sendBtn.onclick = sendMessage;
userInput.addEventListener("keydown", e => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
});
saveBtn.onclick = exportChat;
clearBtn.onclick = clearConversation;

// ---- Typewriter effect ----
function typeWriter(el, text, speed = 12) {
  el.classList.remove("thinking");
  el.classList.add("typing");
  el.textContent = "";
  let i = 0;
  const timer = setInterval(() => {
    el.textContent += text[i++] || "";
    el.scrollIntoView({ behavior: "smooth", block: "end" });
    if (i >= text.length) {
      clearInterval(timer);
      el.classList.remove("typing");
      persistLocal();
    }
  }, speed);
}

async function sendMessage() {
  const message = userInput.value.trim();
  if (!message) return;

  addMessage("user", message);
  userInput.value = "";
  setDisabled(true);

  // placeholder bubble while waiting
  const botEl = addMessage("assistant", "philosopher is thinking...", false);
  botEl.classList.add("thinking");

  try {
    const res = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message,
        remember: rememberChk.checked
      })
    });
    const data = await res.json();
    const text = data.reply || "[No response]";
    typeWriter(botEl, text, 12);
  } catch (e) {
    botEl.classList.remove("thinking");
    botEl.textContent = "[Network error]";
  } finally {
    setDisabled(false);
  }
}

function addMessage(role, text, persist = true) {
  const div = document.createElement("div");
  div.className = role === "user" ? "user-msg" : "bot-msg";
  div.textContent = text;
  chatbox.appendChild(div);
  chatbox.scrollTop = chatbox.scrollHeight;
  if (persist) persistLocal();
  return div;
}

function setDisabled(disabled) {
  userInput.disabled = disabled;
  sendBtn.disabled = disabled;
}

function persistLocal() {
  const msgs = [...chatbox.children].map(el => ({
    role: el.classList.contains("user-msg") ? "user" : "assistant",
    content: el.textContent
  }));
  localStorage.setItem(LS_KEY, JSON.stringify(msgs));
}

async function exportChat() {
  const res = await fetch("/export");
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "philo_chat.json";
  a.click();
  URL.revokeObjectURL(url);
}

async function clearConversation() {
  chatbox.innerHTML = "";
  localStorage.removeItem(LS_KEY);
  await fetch("/reset", { method: "POST" });
}

// Fallback minimal styles if your CSS doesn't define them
if (!document.querySelector("style[data-inline-chat]")) {
  const s = document.createElement("style");
  s.setAttribute("data-inline-chat", "1");
  s.textContent = `
    #chatbox { width:60%;max-width:700px;margin:20px auto;background:white;border-radius:12px;
               padding:12px;height:420px;overflow-y:auto;box-shadow:0 2px 6px rgba(0,0,0,.1); }
    .user-msg { background:#d1e7ff;padding:8px 12px;margin:6px;border-radius:10px;max-width:80%;
                margin-left:auto; text-align:right; white-space:pre-wrap; }
    .bot-msg  { background:#eee;    padding:8px 12px;margin:6px;border-radius:10px;max-width:80%;
                margin-right:auto; text-align:left;  white-space:pre-wrap; }
    textarea { width:60%;max-width:700px;height:70px;display:block;margin:10px auto; }
    button { margin-right:6px; }
  `;
  document.head.appendChild(s);
}
