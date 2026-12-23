"""LangChain agent = MCP tools (live system checks) + runbook search tool (knowledge)."""
import asyncio
import sys
from pathlib import Path

from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

from core import model, search_runbook

SERVER = Path(__file__).parent / "server.py"
SYSTEM = ("/no_think You are a DevOps assistant. Use the tools: memory_usage, disk_usage, check_port "
          "for live checks on this machine, and search_runbook for how-to / troubleshooting "
          "questions. Never guess numbers - call a tool. For any fix, cleanup or how-to question you MUST call search_runbook and give only the steps found there; never write commands from your own knowledge. search_runbook needs a topic: docker, kubernetes or linux. Quote numbers exactly as the tool returns them. Answer in 1-3 short sentences or steps.")


async def main():
    client = MultiServerMCPClient({"devops": {
        "transport": "stdio", "command": sys.executable, "args": [str(SERVER)]}})
    tools = await client.get_tools() + [search_runbook]
    agent = create_agent(model, tools=tools, system_prompt=SYSTEM)
    print("Tools:", [t.name for t in tools])
    print("Ask a DevOps question ('quit' to exit).")

    while (q := input("\nYou: ").strip()) != "quit":
        if not q:
            continue
        result = await agent.ainvoke({"messages": [("user", q)]},
                                     config={"recursion_limit": 10})
        for m in result["messages"]:
            for call in getattr(m, "tool_calls", None) or []:
                print(f"  [tool] {call['name']}({call['args']})")
        print("Bot:", result["messages"][-1].content.split("</think>")[-1].strip())


if __name__ == "__main__":
    asyncio.run(main())
