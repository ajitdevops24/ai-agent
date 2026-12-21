"""Chat loop: runs the graph and asks you to approve each tool call."""
import asyncio
import uuid
from pathlib import Path

from fastmcp import Client
from langgraph.types import Command

from graph import build_graph

SERVER = Path(__file__).resolve().parent / "server.py"


async def main():
    async with Client(SERVER) as client:
        tools = await client.list_tools()
        print("Available tools:", ", ".join(t.name for t in tools))
        graph = build_graph(tools, client)

        while True:
            request = input("\nUser: ").strip()
            if request.lower() in ("quit", "exit"):
                break
            if not request:
                continue

            # A new thread id per request, so one request never inherits another's state.
            config = {"configurable": {"thread_id": str(uuid.uuid4())}}
            result = await graph.ainvoke(
                {"request": request, "steps": 0, "observations": []}, config
            )
            while "__interrupt__" in result:     # the graph is paused, waiting for you
                info = result["__interrupt__"][0].value
                print(f"\nAPPROVAL NEEDED: {info['tool']} {info['arguments']}")
                result = await graph.ainvoke(Command(resume=input("Approve? (yes/no): ")), config)
            print("\nAnswer:", result["answer"])


if __name__ == "__main__":
    asyncio.run(main())
