from flask import Flask, render_template, request, jsonify, session, Response
import os, time, requests
from dotenv import load_dotenv
from secrets import token_hex

app = Flask(__name__)
load_dotenv(override=True)

# ---------- Flask session secret ----------
secret = (os.getenv("FLASK_SECRET_KEY") or "").strip().strip('"').strip("'")
if not secret:
    secret = token_hex(32)  # dev fallback so it runs locally
    print("⚠ FLASK_SECRET_KEY not set; using a generated dev key.")
app.secret_key = secret

# ---------- OpenRouter config ----------
OPENROUTER_API_KEY = (os.getenv("OPENROUTER_API_KEY") or "").strip()
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# A comma-separated model pool in .env; ordered by your preference
POOL_ENV = os.getenv(
    "OPENROUTER_MODEL_POOL",
    "mistralai/mistral-7b-instruct:free,"
    "qwen/qwen2.5-7b-instruct:free,"
    "gryphe/mythomax-l2-13b:free,"
    "undi95/toppy-m-7b:free,"
    "neversleep/noromaid-mixtral-8x7b-instruct:free"
).strip()
MODEL_POOL = [m.strip() for m in POOL_ENV.split(",") if m.strip()]

SYSTEM_PROMPT = (
    "You are a helpful, neutral philosophy tutor. Be rigorous, clear, and concise. "
    "Explain with balance across schools of thought (Socratic method, Stoicism, "
    "Kantian deontology, Utilitarianism, Existentialism, etc.). Ask brief clarifying "
    "questions when helpful. Avoid invented citations."
)

# ---------- OpenRouter helpers with fallback ----------
def _openrouter_request(messages, model):
    if not OPENROUTER_API_KEY:
        return {"error": "Missing OPENROUTER_API_KEY in environment."}

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        # Optional metadata helps OpenRouter dashboard grouping
        "HTTP-Referer": "http://localhost:5000",
        "X-Title": "Philosophy Chatbot",
    }
    body = {
        "model": model,
        "messages": messages,
        "max_tokens": 350,
        "temperature": 0.7,
    }

    try:
        r = requests.post(OPENROUTER_URL, headers=headers, json=body, timeout=60)
    except Exception as e:
        return {"error": f"Request failed: {e}"}

    # Successful JSON parsing or normalized error
    try:
        data = r.json()
    except Exception:
        return {"error": f"Non-JSON response (status {r.status_code})", "text": r.text}

    if r.status_code == 200 and "choices" in data and data["choices"]:
        return {"ok": True, "text": data["choices"][0]["message"]["content"]}

    # Normalize error fields we care about for fallback decisions
    err = data.get("error") or {}
    code = err.get("code") or r.status_code
    meta_raw = (err.get("metadata") or {}).get("raw", "")
    msg = err.get("message") or f"HTTP {r.status_code}"
    return {"error": msg, "code": code, "raw": meta_raw, "data": data}

def query_openrouter_with_fallback(messages):
    """Try each model in MODEL_POOL until one succeeds. Rotates on provider rate limits/overloads."""
    last_err = None
    for idx, model in enumerate(MODEL_POOL, start=1):
        resp = _openrouter_request(messages, model)
        if resp.get("ok"):
            if idx > 1:
                print(f"[fallback] succeeded with {model}")
            return resp

        # Decide if we should fall back to the next model
        err_code = str(resp.get("code", ""))
        err_raw = (resp.get("raw") or "").lower()
        err_msg = (resp.get("error") or "").lower()

        rate_limited_or_overloaded = (
            err_code == "429" or
            "rate-limited" in err_raw or
            "temporarily overloaded" in err_raw or
            "provider returned error" in err_msg
        )

        print(f"[fallback] {model} failed ({resp.get('error')}); "
              f"{'retrying next model' if idx < len(MODEL_POOL) else 'no models left'}.")

        # Small backoff to be polite when rotating
        if rate_limited_or_overloaded and idx < len(MODEL_POOL):
            time.sleep(0.25)

        last_err = resp
        # continue to next model

    # None succeeded
    return last_err or {"error": "All models in pool failed."}

# ---------- Routes ----------
@app.route("/")
def index():
    # Keep any existing chat; new sessions will initialize empty
    session.setdefault("chat_history", [])
    return render_template("index.html")

@app.route("/chat", methods=["POST"])
def chat():
    payload = request.json or {}
    user_msg = (payload.get("message") or "").strip()
    remember = bool(payload.get("remember", True))

    if not user_msg:
        return jsonify({"reply": "[Please enter a question]"})

    history = session.get("chat_history", [])

    # Build messages: system persona + (optional) prior turns + new user msg
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if remember:
        for turn in history:
            messages.append({"role": turn["role"], "content": turn["content"]})
    messages.append({"role": "user", "content": user_msg})

    result = query_openrouter_with_fallback(messages)
    bot_reply = result["text"].strip() if result and result.get("ok") else f"[Model error] {result.get('error')}"

    # Store the latest turn server-side (independent of remember flag)
    history.append({"role": "user", "content": user_msg})
    history.append({"role": "assistant", "content": bot_reply})
    session["chat_history"] = history

    return jsonify({"reply": bot_reply})

@app.route("/export", methods=["GET"])
def export_chat():
    data = {
        "title": "Philosophy Chat",
        "exported_at": int(time.time()),
        "history": session.get("chat_history", [])
    }
    import json
    body = json.dumps(data, ensure_ascii=False, indent=2)
    filename = f"philo_chat_{int(time.time())}.json"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    return Response(body, headers=headers, mimetype="application/json")

@app.route("/reset", methods=["POST"])
def reset_chat():
    session["chat_history"] = []
    return jsonify({"ok": True})

# ---------- Main ----------
if __name__ == "__main__":
    print("Model pool:", MODEL_POOL)
    print("OPENROUTER_API_KEY present?", bool(OPENROUTER_API_KEY))
    print("SECRET set?", bool(app.secret_key))
    app.run(debug=True)
