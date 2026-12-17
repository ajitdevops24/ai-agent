"""Three specialist agents (research, coding, review) and the shared state."""
import ast
import importlib
import json
import os
import re
import sys

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(base_url=os.getenv("BASE_URL"), api_key=os.getenv("API_KEY"))
MODEL = os.getenv("MODEL")


def ask(prompt):
    response = client.chat.completions.create(
        model=MODEL, messages=[{"role": "user", "content": prompt}]
    )
    text = response.choices[0].message.content or ""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()


def create_state(task):
    return {
        "task": task,
        "research": "",
        "code": "",
        "review": None,     # {"status": ..., "feedback": ...}
        "history": [],
        "revision_count": 0,
    }


def extract_code(text):
    """Return the code inside the first ``` block, or the text itself."""
    match = re.search(r"```(?:python)?\s*\n(.*?)```", text, re.S)
    return match.group(1).strip() if match else text.strip()


def parse_json(text):
    """Pull the first JSON object out of a reply (handles fences and prose)."""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    try:
        return json.loads(match.group())
    except json.JSONDecodeError:
        return None


def missing_attributes(tree):
    """Find module.name uses where a standard-library module has no such name."""
    skip = {"antigravity", "this"}   # importing these has side effects
    modules = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if (alias.name in sys.stdlib_module_names
                        and alias.name not in skip):
                    modules[alias.asname or alias.name] = alias.name

    problems = set()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id in modules):
            module = importlib.import_module(modules[node.value.id])
            if not hasattr(module, node.attr):
                problems.add(f"{modules[node.value.id]}.{node.attr}")
    return sorted(problems)


def research(task):
    """Research agent: concepts and facts for the coding agent."""
    return ask(f"""You are a DevOps Research Agent.

Task:
{task}

Give, briefly:
1. Important concepts
2. Key facts
3. A relevant example

Keep it concise and useful for a coding agent.""")


def write_code(task, research_notes, feedback=""):
    """Coding agent: write or revise Python code."""
    reply = ask(f"""You are a Python Coding Agent for DevOps tasks.

Task:
{task}

Research:
{research_notes}

Previous reviewer feedback:
{feedback or "none"}

The research notes may contain mistakes. If the reviewer says a function
does not exist, do not use it; use a different real standard-library function.
If there is feedback, fix every problem it names.
Return ONLY one complete Python program in a ```python code block.""")
    return extract_code(reply)


def review(task, code):
    """Reviewer agent: a real syntax check first, then a model review."""
    try:
        tree = ast.parse(code)   # parses only, never runs the code
    except SyntaxError as e:
        return {
            "status": "needs_revision",
            "feedback": f"Syntax error on line {e.lineno}: {e.msg}",
        }

    missing = missing_attributes(tree)
    if missing:
        return {
            "status": "needs_revision",
            "feedback": ("These do not exist in the standard library: "
                         + ", ".join(missing)
                         + ". Use only functions that really exist."),
        }

    result = parse_json(ask(f"""You are a Reviewer Agent.

Task:
{task}

Python solution:
{code}

Check correctness, logic and missing cases.
Reply with JSON only:
{{"status": "approved", "feedback": "short reason"}}
or
{{"status": "needs_revision", "feedback": "what must change"}}

Use "approved" only if the solution does the task."""))

    if not result or result.get("status") not in ("approved", "needs_revision"):
        return {
            "status": "needs_revision",
            "feedback": "The review could not be read; re-check the code carefully.",
        }
    return {"status": result["status"], "feedback": result.get("feedback", "")}
