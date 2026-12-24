import os
import time

import requests

# pyrefly: ignore[missing-import]
from fastapi import FastAPI, HTTPException, Request

# pyrefly: ignore[missing-import]
from prometheus_client import Counter, Histogram, make_asgi_app

app = FastAPI(title="capstone-api")
REQS = Counter("http_requests_total", "Requetes HTTP", ["method", "path", "status"])
LAT = Histogram("http_request_duration_seconds", "Latence HTTP", ["path"])
LLM_TOKENS = Counter("llm_tokens_total", "Tokens LLM consommes", ["type"])

# TP6 & TP11 : Configuration via variables d'environnement
APP_ENV = os.getenv("APP_ENV", "development")
LOG_LEVEL = os.getenv("LOG_LEVEL", "info")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:1b")
OLLAMA_NUM_PREDICT = int(os.getenv("OLLAMA_NUM_PREDICT", "64"))


@app.middleware("http")
async def metrics_mw(request: Request, call_next):
    t0 = time.time()
    resp = await call_next(request)
    REQS.labels(request.method, request.url.path, str(resp.status_code)).inc()
    LAT.labels(request.url.path).observe(time.time() - t0)
    return resp


@app.get("/health")
def health():
    return {"status": "ok", "env": APP_ENV}


@app.get("/ready")
def ready():
    return {"ready": True}


@app.get("/config")
def config():
    return {"environment": APP_ENV, "log_level": LOG_LEVEL}


@app.get("/predict")
def predict(x: float = 0.0):
    return {"input": x, "label": "positive" if x >= 0 else "negative"}


@app.get("/error")
def error():
    raise HTTPException(status_code=500, detail="erreur simulee (TP 9)")


@app.post("/ask")
def ask(prompt: str = "bonjour"):
    """Interroge Ollama (ou Plan B local si indisponible) et retourne latence + tokens."""
    t0 = time.perf_counter()
    use_fallback = os.getenv("USE_LOCAL_FALLBACK", "0") == "1"

    if not use_fallback:
        try:
            resp = requests.post(
                OLLAMA_URL,
                json={
                    "model": OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"num_predict": OLLAMA_NUM_PREDICT},
                },
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()
            latency_s = round(time.perf_counter() - t0, 4)
            tokens_in = int(data.get("prompt_eval_count", len(prompt.split())))
            tokens_out = int(data.get("eval_count", len(data.get("response", "").split())))
            LLM_TOKENS.labels("input").inc(tokens_in)
            LLM_TOKENS.labels("output").inc(tokens_out)
            return {
                "model": OLLAMA_MODEL,
                "mode": "ollama",
                "prompt": prompt,
                "response": data.get("response", ""),
                "latency_s": latency_s,
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "total_tokens": tokens_in + tokens_out,
            }
        except requests.RequestException:
            pass

    # Plan B : repli local leger si Ollama est indisponible ou desactive
    answer = f"[plan-b] Reponse locale pour: {prompt}"
    latency_s = round(time.perf_counter() - t0, 4)
    tokens_in = len(prompt.split())
    tokens_out = len(answer.split())
    LLM_TOKENS.labels("input").inc(tokens_in)
    LLM_TOKENS.labels("output").inc(tokens_out)
    return {
        "model": "sklearn-plan-b",
        "mode": "plan-b",
        "prompt": prompt,
        "response": answer,
        "latency_s": latency_s,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "total_tokens": tokens_in + tokens_out,
    }


app.mount("/metrics", make_asgi_app())
