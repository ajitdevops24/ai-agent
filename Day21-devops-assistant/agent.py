"""The assistant: MCP tools (live checks) + runbook search (RAG), streamed to the web page."""
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.documents import Document
from langchain_core.tools import tool
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

load_dotenv()
HERE = Path(__file__).resolve().parent
MODEL_NAME = os.getenv("MODEL_NAME", "qwen3:4b")
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

SYSTEM = ("/no_think You are a DevOps assistant running inside a container; the Docker host is "
          "host.docker.internal. Live checks: memory_usage, disk_usage, check_port. For any fix, "
          "cleanup or how-to question you MUST call search_runbook (topic: docker, kubernetes or "
          "linux) and answer only from its result; never write commands from your own knowledge. "
          "Quote numbers exactly as a tool returns them. Answer in 1-3 short sentences or steps.")

model = ChatOllama(model=MODEL_NAME, base_url=OLLAMA_BASE_URL, temperature=0,
                   reasoning=False, num_predict=1024)
_agent, _lock = None, asyncio.Lock()


async def get_agent():
    """Build the agent on first use, so the web page starts even while Ollama is still down."""
    global _agent
    async with _lock:
        if _agent is None:
            docs = [Document(page_content=p.read_text(), metadata={"source": p.name})
                    for p in sorted((HERE / "knowledge").iterdir()) if p.suffix in (".txt", ".md")]
            chunks = RecursiveCharacterTextSplitter(
                chunk_size=600, chunk_overlap=100).split_documents(docs)
            store = await InMemoryVectorStore.afrom_documents(
                chunks, OllamaEmbeddings(model=EMBED_MODEL, base_url=OLLAMA_BASE_URL))

            @tool
            def search_runbook(topic: Literal["docker", "kubernetes", "linux"], question: str) -> str:
                """Search ONE runbook (topic = docker, kubernetes or linux) for troubleshooting steps."""
                found = store.similarity_search(
                    question, k=3, filter=lambda d: topic in d.metadata["source"].lower())
                return "\n\n".join(f"[{d.metadata['source']}] {d.page_content}" for d in found)

            client = MultiServerMCPClient({"devops": {
                "transport": "stdio", "command": sys.executable, "args": [str(HERE / "server.py")]}})
            tools = await client.get_tools() + [search_runbook]
            _agent = create_agent(model, tools=tools, system_prompt=SYSTEM)
    return _agent


def clean(text) -> str:
    """Drop thinking text that some qwen3 builds leak before </think>."""
    return str(text).split("</think>")[-1].strip()


def text_of(content) -> str:
    """MCP tools return a list of content blocks; plain tools return a string."""
    if isinstance(content, list):
        return " ".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)
    return str(content)


def tools_used(result) -> list[str]:
    """Names of the tools the agent called, in order."""
    return [c["name"] for m in result["messages"] for c in getattr(m, "tool_calls", None) or []]


async def ask_stream(question: str):
    """Yield events for the web page as the agent works: tool, tool_complete, then complete."""
    agent = await get_agent()
    answer = ""
    async for update in agent.astream({"messages": [("user", question)]},
                                      config={"recursion_limit": 10}, stream_mode="updates"):
        for data in update.values():
            for message in (data or {}).get("messages", []):
                for call in getattr(message, "tool_calls", None) or []:
                    args = json.dumps(call["args"])
                    yield {"type": "tool", "tool": call["name"],
                           "message": f"Using tool: {call['name']} {args}"}
                if message.type == "tool":
                    yield {"type": "tool_complete", "tool": message.name,
                           "message": f"{message.name}: " + " ".join(text_of(message.content).split())[:160]}
                elif message.type == "ai" and not message.tool_calls:
                    answer = clean(text_of(message.content))
    if answer:
        yield {"type": "complete", "report": answer}
    else:
        yield {"type": "error", "message": "The model returned no answer. Try again."}
