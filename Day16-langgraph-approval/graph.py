"""LangGraph agent: plan -> human approval -> run tool -> plan ... -> answer."""
import json
import operator
import os
import re
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from openai import OpenAI

load_dotenv()

llm = OpenAI(base_url=os.getenv("BASE_URL"), api_key=os.getenv("API_KEY"))
MAX_STEPS = 5


class AgentState(TypedDict):
    request: str
    action: dict                                   # {"tool": ..., "arguments": {...}}
    steps: int
    observations: Annotated[list, operator.add]    # nodes add to this list
    answer: str


def ask(prompt):
    response = llm.chat.completions.create(
        model=os.getenv("MODEL"), messages=[{"role": "user", "content": prompt}]
    )
    text = response.choices[0].message.content or ""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()


def parse_json(text):
    """Pull the first JSON object out of a reply (handles fences and prose)."""
    try:
        return json.loads(re.search(r"\{.*\}", text, re.S).group())
    except (AttributeError, json.JSONDecodeError):
        return None


def history(observations):
    return "\n".join(
        f"{o['tool']}({o['arguments']}) -> {o['result']}" for o in observations
    ) or "none"


def build_graph(tools, client):
    tool_text = "\n".join(
        f"- {t.name}: {t.description} args="
        f"{(getattr(t, 'input_schema', None) or t.inputSchema).get('properties', {})}"
        for t in tools
    )

    def planner_node(state: AgentState):
        plan = None
        if state["steps"] < MAX_STEPS:
            plan = parse_json(ask(f"""You are a DevOps agent planner.
Request: {state["request"]}

Tools:
{tool_text}

Already done (a rejected call was not run; do not propose that tool again):
{history(state["observations"])}

Pick ONE next tool, or FINISH if the request is fully answered.
Never repeat a call already done. Reply with JSON only:
{{"tool": "name", "arguments": {{}}}}  or  {{"tool": "FINISH", "arguments": {{}}}}"""))

        if not plan or plan.get("tool") in (None, "FINISH", "null"):
            return Command(goto="answer")

        action = {"tool": plan["tool"], "arguments": plan.get("arguments") or {}}
        print("\nPlanner selected:", action["tool"], action["arguments"])
        if any(o["tool"] == action["tool"] and o["result"].startswith("rejected")
               for o in state["observations"]):
            return Command(goto="answer")    # you already said no to this tool
        return Command(update={"action": action}, goto="approval")

    def approval_node(state: AgentState):
        action = state["action"]
        # The graph pauses here until main.py resumes it with your decision.
        decision = interrupt({"tool": action["tool"], "arguments": action["arguments"]})
        if str(decision).strip().lower() in ("y", "yes"):
            return Command(goto="tool")
        return Command(
            update={"steps": state["steps"] + 1,
                    "observations": [{**action, "result": "rejected by the user, not run"}]},
            goto="planner",
        )

    async def tool_node(state: AgentState):
        action = state["action"]
        try:
            result = await client.call_tool(action["tool"], action["arguments"])
            text = result.content[0].text
        except Exception as e:     # includes an unknown tool name; the planner sees it
            text = f"error: {e}"
        print("Tool result:", text)
        return {"steps": state["steps"] + 1,
                "observations": [{**action, "result": text}]}

    def answer_node(state: AgentState):
        return {"answer": ask(f"""User asked: {state["request"]}
Tool results:
{history(state["observations"])}

Answer the user naturally and briefly. If a call was rejected, say it was not run
and that you do not know its result. Never guess the result of a call that was not run.
Do not mention tools or planning.""")}

    builder = StateGraph(AgentState)
    builder.add_node("planner", planner_node)
    builder.add_node("approval", approval_node)
    builder.add_node("tool", tool_node)
    builder.add_node("answer", answer_node)
    builder.add_edge(START, "planner")      # the other moves are Command(goto=...)
    builder.add_edge("tool", "planner")
    builder.add_edge("answer", END)
    return builder.compile(checkpointer=InMemorySaver())
