"""Manager and chat loop: validate -> research -> code -> review -> save."""
from agents import create_state, research, review, write_code
from core import MAX_REVISIONS, logger, run_tool, validate_task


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
    task = validate_task(task)
    state = create_state(task)
    logger.info("Starting team for task: %s", task)

    while True:
        worker = next_worker(state)
        logger.info("Manager selected: %s", worker)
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
            logger.info("Review: %s - %s",
                        state["review"]["status"], state["review"]["feedback"])

        state["history"].append(worker)

    if state["review"] and state["review"]["status"] == "approved":
        state["saved_to"] = run_tool("manager", "save_code", task, state["code"])
        logger.info("Approved code saved to %s", state["saved_to"])
    else:
        logger.warning("Not approved after %d versions; nothing saved",
                       state["revision_count"])

    return state


def section(title, body):
    print("\n" + "=" * 50)
    print(f" {title}")
    print("=" * 50)
    print(body)


def main():
    print("=" * 50)
    print(" DEVOPS AGENT TEAM (production-ready)")
    print("=" * 50)

    while True:
        try:
            task = input("\nEnter a task (or quit): ")
        except (EOFError, KeyboardInterrupt):
            break
        if task.strip().lower() in ("quit", "exit"):
            break

        try:
            state = run_team(task)
        except ValueError as e:
            print(f"\nInvalid task: {e}")
            continue
        except RuntimeError as e:
            logger.error("Team stopped: %s", e)
            print("\nThe team could not reach the model. Is Ollama running?")
            print("Reason:", e)
            continue

        section("RESEARCH", state["research"])
        section("CODE", state["code"])
        result = state["review"] or {"status": "none", "feedback": ""}
        section("REVIEW", f"{result['status']}: {result['feedback']}")
        section("HISTORY", " -> ".join(state["history"]))
        section("SAVED", state["saved_to"] or "Not saved (code was not approved)")


if __name__ == "__main__":
    main()
