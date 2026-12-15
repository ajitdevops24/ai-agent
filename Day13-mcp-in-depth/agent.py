"""Multi-server MCP agent: registry + resources + multi-step loop in one file."""
import asyncio
import json
import os
import re
from contextlib import AsyncExitStack
from pathlib import Path

from dotenv import load_dotenv
from fastmcp import Client
from openai import OpenAI

load_dotenv()

HERE = Path(__file__).resolve().parent
SERVERS = [
    str(HERE / "system_server.py"),   # stdio: started by the client
    "http://127.0.0.1:8000/mcp",      # HTTP: start ops_server.py first
]
MAX_STEPS = 3

llm = OpenAI(base_url=os.getenv("BASE_URL"), api_key=os.getenv("API_KEY"))
MODEL = os.getenv("MODEL")


def ask(prompt: str) -> str:
    r = llm.chat.completions.create(
        model=MODEL, messages=[{"role": "user", "content": prompt}]
    )
    text = r.choices[0].message.content or ""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()


def parse_json(text: str):
    """Pull the first JSON object out of the reply (handles fences/prose)."""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    try:
        return json.loads(match.group())
    except json.JSONDecodeError:
        return None


def result_to_text(result) -> str:
    content = getattr(result, "content", None)
    if content:
        return content[0].text
    return str(result)


async def connect_all(stack):
    """Connect to every server; return tool registry and resource text."""
    registry, resources = {}, []
    for server in SERVERS:
        client = await stack.enter_async_context(Client(server))
        for tool in await client.list_tools():
            registry[tool.name] = (client, tool)
        for res in await client.list_resources():
            for item in await client.read_resource(res.uri):
                resources.append(getattr(item, "text", str(item)))
    return registry, "\n".join(resources)


def describe(registry) -> str:
    lines = []
    for name, (_, tool) in registry.items():
        props = tool.inputSchema.get("properties", {})
        lines.append(f"- {name}: {(tool.description or '').strip()} args={props}")
    return "\n".join(lines)


async def run(request, registry, context):
    tools = describe(registry)
    history = []   # list of (name, args, observation)

    for _ in range(MAX_STEPS):
        done = "\n".join(f"{n}({a}) -> {o}" for n, a, o in history) or "none"
        plan = parse_json(ask(f"""You are a DevOps agent planner.
Request: {request}

Reference notes:
{context}

Tools:
{tools}

Already done:
{done}

Pick ONE next tool, or FINISH if the request is fully answered.
Never repeat a call already done. Reply with JSON only:
{{"tool": "name", "arguments": {{}}}}  or  {{"tool": "FINISH", "arguments": {{}}}}"""))

        if not plan or plan.get("tool") in (None, "FINISH", "null"):
            break
        name, args = plan["tool"], plan.get("arguments") or {}
        print("Planner selected:", name, args)

        if name not in registry:
            history.append((name, args, "error: unknown tool"))
            continue
        if any(n == name and a == args for n, a, _ in history):
            break

        client, _ = registry[name]
        try:
            obs = result_to_text(await client.call_tool(name, args))
        except Exception as e:  # feed errors back so the planner can adapt
            obs = f"error: {e}"
        history.append((name, args, obs))

    results = "\n".join(f"{n}({a}) -> {o}" for n, a, o in history) or "no tools used"
    return ask(f"""User asked: {request}
Tool results:
{results}
Reference notes:
{context}

Answer the user naturally and briefly. Do not mention tools or planning.""")


async def main():
    async with AsyncExitStack() as stack:
        registry, context = await connect_all(stack)
        print("\nAvailable tools:", ", ".join(registry))
        while True:
            request = input("\nUser: ").strip()
            if request.lower() in ("quit", "exit"):
                break
            if request:
                print("\nAnswer:", await run(request, registry, context))


if __name__ == "__main__":
    asyncio.run(main())
