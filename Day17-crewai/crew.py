"""CrewAI: three agents work on one DevOps task, one after another."""
import asyncio
import os
from pathlib import Path

from crewai import LLM, Agent, Crew, Process, Task
from crewai.tools import tool
from dotenv import load_dotenv
from fastmcp import Client

load_dotenv()

SERVER = Path(__file__).resolve().parent / "server.py"

# One model for every agent, read from .env (BASE_URL ends in /v1 for the OpenAI API;
# CrewAI's Ollama connection wants the address without it).
OLLAMA_URL = os.getenv("BASE_URL", "http://localhost:11434/v1").removesuffix("/v1")
llm = LLM(model=f"ollama/{os.getenv('MODEL', 'qwen3:4b')}", base_url=OLLAMA_URL)


# ---------- MCP tools: thin wrappers around the MCP server ----------
def call_mcp(name, **arguments):
    async def run():
        async with Client(SERVER) as client:
            return (await client.call_tool(name, arguments)).content[0].text
    return asyncio.run(run())


@tool("memory_usage")
def memory_usage() -> str:
    """Return total and available RAM in MB."""
    return call_mcp("memory_usage")


@tool("disk_usage")
def disk_usage(path: str = "/") -> str:
    """Return total, used and free disk space in GB for a path."""
    return call_mcp("disk_usage", path=path)


# ---------- agents: only the checker has tools ----------
checker = Agent(
    role="System Checker",
    goal="Report this machine's real RAM and disk numbers using the tools.",
    backstory="You are a DevOps engineer. You report only numbers your tools return.",
    llm=llm, tools=[memory_usage, disk_usage], max_iter=5, verbose=True,
)

coder = Agent(
    role="Python Developer",
    goal="Write a short, correct Python monitoring script.",
    backstory="You write short Python scripts that use only the standard library.",
    llm=llm, max_iter=3, verbose=True,
)

reviewer = Agent(
    role="Code Reviewer",
    goal="Find real problems in the script.",
    backstory="You check that every function the script calls really exists.",
    llm=llm, max_iter=3, verbose=True,
)

# ---------- tasks: short outputs keep the model fast ----------
check_task = Task(
    description="Use the tools to get this machine's RAM usage and the disk usage of '/'.",
    expected_output="Two short lines: the RAM numbers and the disk numbers from the tools.",
    agent=checker,
)

code_task = Task(
    description=("Write a Python script, standard library only and under 25 lines, that "
                 "warns when available RAM is below 20 percent or disk usage is above "
                 "80 percent. Use the system numbers you were given as an example."),
    expected_output="One Python code block, then one sentence of explanation.",
    agent=coder, context=[check_task],
)

review_task = Task(
    description=("Review the script. List real problems only. "
                 "Check that every function it calls really exists."),
    expected_output="At most 3 bullet points, or 'No problems found'.",
    agent=reviewer, context=[code_task],
)

# Sequential: tasks run in order, with no manager model making extra calls.
crew = Crew(
    agents=[checker, coder, reviewer],
    tasks=[check_task, code_task, review_task],
    process=Process.sequential,
    verbose=True,
)
