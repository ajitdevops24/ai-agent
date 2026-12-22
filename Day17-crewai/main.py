"""Run the crew:  python3 main.py   |   memory demo:  python3 main.py memory"""
import os
import sys

from crewai import Agent, Crew, Memory, Task

from crew import OLLAMA_URL, crew, llm


def run_crew():
    result = crew.kickoff()
    for title, output in zip(("CHECK", "CODE", "REVIEW"), result.tasks_output):
        print(f"\n{'=' * 50}\n {title}\n{'=' * 50}\n{output.raw}")


def run_memory_demo():
    # The memory needs our own model; its default is an OpenAI model name.
    memory = Memory(llm=llm, embedder={
        "provider": "ollama",
        "config": {"model_name": os.getenv("EMBED_MODEL", "nomic-embed-text"),
                   "url": f"{OLLAMA_URL}/api/embeddings"},
    })
    memory.remember("The production database host is db-prod-01 and it listens on port 5432.")
    memory.read_only = True      # the crew below only recalls; it makes no extra save calls

    assistant = Agent(
        role="DevOps Assistant", goal="Answer briefly.",
        backstory="You are a DevOps assistant. You use what you remember.",
        llm=llm, verbose=True,
    )
    task = Task(description="What is the production database host and port?",
                expected_output="One short sentence.", agent=assistant)
    answer = Crew(agents=[assistant], tasks=[task], memory=memory, verbose=True).kickoff()
    print(f"\nANSWER: {answer.raw}")


if __name__ == "__main__":
    run_memory_demo() if sys.argv[1:] == ["memory"] else run_crew()
