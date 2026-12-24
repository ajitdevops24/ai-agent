"""DevOps Assistant: the web page at /, live answers at /ask (Server-Sent Events)."""
import asyncio
import json
import logging
import os
import time
import uuid
from collections import defaultdict, deque
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from agent import OLLAMA_BASE_URL, ask_stream

HERE = Path(__file__).resolve().parent
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "180"))   # seconds per question
RATE_LIMIT = int(os.getenv("RATE_LIMIT", "10"))                # questions per minute per client

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("devops_assistant")
request_times = defaultdict(deque)

app = FastAPI(title="DevOps Assistant", version="1.0.0")
app.mount("/static", StaticFiles(directory=HERE / "frontend"), name="static")


def allowed(client_id: str) -> bool:
    now, times = time.time(), request_times[client_id]
    while times and now - times[0] > 60:
        times.popleft()
    if len(times) >= RATE_LIMIT:
        return False
    times.append(now)
    return True


@app.get("/")
async def home():
    return FileResponse(HERE / "frontend" / "index.html")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/ready")
async def ready():
    try:
        async with httpx.AsyncClient() as http:
            response = await http.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=2.0)
        return {"status": "ready" if response.status_code == 200 else "not_ready"}
    except Exception:
        return {"status": "not_ready"}


@app.get("/ask")
async def ask(request: Request, question: str):
    question = question.strip()
    if not 1 <= len(question) <= 500:
        raise HTTPException(status_code=400, detail="Question must be 1 to 500 characters.")
    if not allowed(request.client.host):
        logger.warning("rate_limit_exceeded client=%s", request.client.host)
        raise HTTPException(status_code=429, detail="Too many questions. Wait a minute and try again.")

    request_id = str(uuid.uuid4())

    async def stream():
        start, tools = time.perf_counter(), []
        logger.info("request_started request_id=%s", request_id)
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                async for event in ask_stream(question):
                    if event["type"] == "tool":
                        tools.append(event["tool"])
                    yield f"data: {json.dumps(event)}\n\n"
            logger.info("request_completed request_id=%s duration=%.1fs tools=%s",
                        request_id, time.perf_counter() - start, tools)
        except TimeoutError:
            logger.error("request_timeout request_id=%s", request_id)
            yield f"data: {json.dumps({'type': 'error', 'message': 'Timed out. Raise REQUEST_TIMEOUT or use a faster model.'})}\n\n"
        except Exception:
            logger.exception("agent_failed request_id=%s", request_id)
            yield f"data: {json.dumps({'type': 'error', 'message': 'The assistant failed. See the server logs.'})}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
