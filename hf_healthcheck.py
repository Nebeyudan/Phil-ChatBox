import os, requests
from dotenv import load_dotenv
load_dotenv(override=True)

k = (os.getenv("HF_API_KEY") or "").strip()
u = (os.getenv("HF_API_URL") or "https://api-inference.huggingface.co/models").rstrip("/")
m = (os.getenv("HF_MODEL_NAME") or "HuggingFaceH4/zephyr-7b-beta").strip()
url = f"{u}/{m}"

print("URL =", url)
print("Key starts:", k[:5], "ends:", k[-6:], "len:", len(k))
r = requests.post(url, headers={"Authorization": f"Bearer {k}", "Content-Type": "application/json"},
                  json={"inputs":"Say hello politely."}, timeout=60)
print("Status:", r.status_code)
print("Body:", r.text[:400])
