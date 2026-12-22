"""A small autonomous research agent that verifies findings before writing a report."""
import os
import sys

from dotenv import load_dotenv
from ollama import chat

from tools import (
    add_research_note,
    get_research_notes,
    get_verified_research_notes,
    read_webpage,
    search_web,
    verify_finding,
)

load_dotenv()

MODEL = os.getenv("MODEL", "qwen3:1.7b")

AVAILABLE_TOOLS = {
    "search_web": search_web,
    "read_webpage": read_webpage,
    "add_research_note": add_research_note,
    "get_research_notes": get_research_notes,
    "verify_finding": verify_finding,
}

TOOLS = [
    search_web,
    read_webpage,
    add_research_note,
    get_research_notes,
    verify_finding,
]


def create_research_plan(user_request):
    """Create a short ordered plan for the research request."""
    response = chat(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "Create a concise ordered research plan. "
                    "Return only numbered research steps."
                ),
            },
            {"role": "user", "content": user_request},
        ],
    )
    return response.message.content


def research_agent(user_request, max_steps=100):
    """Collect and verify evidence until the agent has enough findings."""
    plan = create_research_plan(user_request)
    print("\n" + "=" * 60)
    print("RESEARCH PLAN")
    print("=" * 60)
    print(plan)

    messages = [
        {
            "role": "system",
            "content": (
                "You are a research agent. Investigate the request with the "
                "available tools. Search for sources, read useful pages, store "
                "important findings with add_research_note, and verify each "
                "finding with verify_finding. Do not finish with zero verified "
                "findings. Do not invent sources or evidence."
            ),
        },
        {
            "role": "user",
            "content": f"Research request:\n{user_request}\n\nResearch plan:\n{plan}",
        },
    ]

    for step in range(max_steps):
        print(f"\n--- Agent Step {step + 1} ---")
        response = chat(model=MODEL, messages=messages, tools=TOOLS)
        messages.append(response.message)

        if not response.message.tool_calls:
            verified_notes = get_verified_research_notes()
            if verified_notes:
                print("\nResearch complete.")
                print("Verified findings collected:", len(verified_notes))
                return response.message.content

            print("\nAgent attempted to finish without verified findings.")
            print("Continuing research...")
            messages.append(
                {
                    "role": "user",
                    "content": (
                        "You attempted to finish without verified evidence. "
                        "Call a tool now. Search for a source, read a source, "
                        "store a finding, or verify a stored finding."
                    ),
                }
            )
            continue

        for tool_call in response.message.tool_calls:
            tool_name = tool_call.function.name
            arguments = tool_call.function.arguments
            print(f"\nCalling tool: {tool_name}")
            print(f"Arguments: {arguments}")

            tool_function = AVAILABLE_TOOLS.get(tool_name)
            if tool_function is None:
                result = f"Unknown tool: {tool_name}"
            else:
                try:
                    result = tool_function(**arguments)
                except (TypeError, ValueError, KeyError) as error:
                    result = {
                        "status": "error",
                        "tool": tool_name,
                        "error": str(error),
                    }
                    print(f"Tool error: {error}")

            messages.append(
                {
                    "role": "tool",
                    "content": str(result),
                    "tool_name": tool_name,
                }
            )

    return "The agent reached its maximum number of steps before completing."


def generate_report(user_request, verified_notes):
    """Generate a report from verified findings only."""
    research_text = "\n\n".join(
        (
            f"Source: {note['source']}\n"
            f"Finding: {note['finding']}\n"
            f"Evidence: {note['evidence']}"
        )
        for note in verified_notes
    )

    response = chat(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "Write a professional research report using only the "
                    "supplied verified findings. Do not invent facts or sources."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Research request:\n{user_request}\n\n"
                    f"Verified research findings:\n{research_text}\n\n"
                    "Create sections: Executive Summary, Introduction, "
                    "Key Findings, Analysis, Limitations, Conclusion and Sources."
                ),
            },
        ],
    )
    return response.message.content


def run(request, max_steps=100):
    """Run research, verify findings, and generate the final report."""
    research_agent(request, max_steps=max_steps)
    verified_notes = get_verified_research_notes()

    if not verified_notes:
        print("\nNo verified research findings were collected.")
        return None

    print("\nVerified findings:", len(verified_notes))
    report = generate_report(request, verified_notes)
    print("\n" + "=" * 60)
    print("FINAL RESEARCH REPORT")
    print("=" * 60)
    print(report)
    return report


def main():
    request = " ".join(sys.argv[1:]).strip()
    if not request:
        try:
            request = input("Research request: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return

    if not request:
        print("A research request is required.")
        return

    run(request)


if __name__ == "__main__":
    main()
