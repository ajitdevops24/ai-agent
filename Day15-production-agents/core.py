"""Production plumbing: config, logging, safe LLM calls, validation, permissions."""
import logging
import os
import re
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# ---------- config (all values can be changed in .env) ----------
MODEL = os.getenv("MODEL", "qwen3:4b")
BASE_URL = os.getenv("BASE_URL", "http://localhost:11434/v1")
API_KEY = os.getenv("API_KEY", "ollama")
MAX_REVISIONS = int(os.getenv("MAX_REVISIONS", "3"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
TIMEOUT = int(os.getenv("TIMEOUT", "60"))
MAX_TASK_LENGTH = 5000

HERE = Path(__file__).resolve().parent
OUTPUT_DIR = HERE / "output"

# ---------- logging: console and agent.log ----------
logger = logging.getLogger("agent")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    for handler in (logging.StreamHandler(), logging.FileHandler(HERE / "agent.log")):
        handler.setFormatter(formatter)
        logger.addHandler(handler)

# ---------- safe LLM call: timeout, retries, clean output ----------
# max_retries=0 because call_llm() does its own retrying
client = OpenAI(base_url=BASE_URL, api_key=API_KEY, timeout=TIMEOUT, max_retries=0)


def call_llm(prompt):
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            logger.info("LLM request, attempt %d", attempt)
            response = client.chat.completions.create(
                model=MODEL, messages=[{"role": "user", "content": prompt}]
            )
            text = response.choices[0].message.content or ""
            return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
        except Exception as e:
            logger.error("LLM request failed: %s", e)
            if attempt == MAX_RETRIES:
                raise RuntimeError(
                    f"LLM request failed after {MAX_RETRIES} attempts: {e}"
                ) from e
            wait = attempt * 2
            logger.info("Retrying in %d seconds", wait)
            time.sleep(wait)


# ---------- input validation ----------
def validate_task(task):
    task = (task or "").strip()    # strip first, so "   " counts as empty
    if not task:
        raise ValueError("Task cannot be empty.")
    if len(task) > MAX_TASK_LENGTH:
        raise ValueError(f"Task is too long (maximum {MAX_TASK_LENGTH} characters).")
    return task


# ---------- permissions: every tool call goes through run_tool() ----------
def save_code(task, code):
    """Save approved code to output/<name>.py. The name comes from the task."""
    slug = re.sub(r"[^a-z0-9]+", "_", task.lower()).strip("_")[:40] or "script"
    OUTPUT_DIR.mkdir(exist_ok=True)
    path = OUTPUT_DIR / f"{slug}.py"
    path.write_text(code + "\n")
    return path


TOOLS = {"save_code": save_code}

PERMISSIONS = {
    "research": set(),
    "coding": set(),
    "review": set(),
    "manager": {"save_code"},
}


def run_tool(agent, tool, *args):
    if tool not in PERMISSIONS.get(agent, set()):
        logger.warning("DENIED: %s may not use %s", agent, tool)
        raise PermissionError(f"{agent} is not allowed to use {tool}")
    logger.info("ALLOWED: %s uses %s", agent, tool)
    return TOOLS[tool](*args)
