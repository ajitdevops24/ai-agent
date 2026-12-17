"""Manager and chat loop: research -> code -> review -> revise -> finish."""
from agents import create_state, research, review, write_code

MAX_REVISIONS = 3   # at most 3 versions of the code


def next_worker(state):
    """The manager's rules, in plain Python (no model call needed)."""
    if not state["research"]:
        return "research"
    if not state["code"]:
        return "coding"
    if state["review"] is None:
        return "review"
    if state["review"]["status"] == "approved":
        return "finish"
    if state["revision_count"] >= MAX_REVISIONS:
        return "finish"
    return "coding"


def run_team(task):
    state = create_state(task)

    while True:
        worker = next_worker(state)
        print(f"\nManager selected: {worker}")
        if worker == "finish":
            break

        if worker == "research":
            state["research"] = research(task) or "No research available."
        elif worker == "coding":
            feedback = state["review"]["feedback"] if state["review"] else ""
            state["revision_count"] += 1
            state["code"] = write_code(task, state["research"], feedback) or "# no code produced"
            state["review"] = None
        elif worker == "review":
            state["review"] = review(task, state["code"])
            print(f"Review: {state['review']['status']} - {state['review']['feedback']}")

        state["history"].append(worker)

    return state


def section(title, body):
    print("\n" + "=" * 50)
    print(f" {title}")
    print("=" * 50)
    print(body)


def main():
    print("=" * 50)
    print(" DEVOPS MULTI-AGENT TEAM")
    print("=" * 50)

    while True:
        task = input("\nEnter a task (or quit): ").strip()
        if task.lower() in ("quit", "exit"):
            break
        if not task:
            continue

        state = run_team(task)

        section("RESEARCH", state["research"])
        section("CODE", state["code"])
        review_result = state["review"] or {"status": "none", "feedback": ""}
        section("REVIEW", f"{review_result['status']}: {review_result['feedback']}")
        section("HISTORY", " -> ".join(state["history"]))


if __name__ == "__main__":
    main()
