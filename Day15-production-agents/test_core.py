"""Offline self-test (no Ollama needed). Run: python3 test_core.py
Live model check:                         python3 test_core.py live
"""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import core
import team


def fake_client(replies):
    """A client whose answers are taken from `replies` (exceptions are raised)."""
    items = iter(replies)

    def create(**kwargs):
        item = next(items)
        if isinstance(item, Exception):
            raise item
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=item))]
        )

    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


def raises(exception, function, *args):
    try:
        function(*args)
    except exception:
        return True
    return False


def test_validation():
    assert core.validate_task("  check disk  ") == "check disk"
    assert raises(ValueError, core.validate_task, "")
    assert raises(ValueError, core.validate_task, "   ")
    assert raises(ValueError, core.validate_task, "x" * 5001)
    print("PASS validation: trims, rejects empty, whitespace and too long")


def test_retry():
    core.time.sleep = lambda seconds: None          # do not really wait
    core.client = fake_client([ConnectionError("down"), "<think>x</think>hello"])
    assert core.call_llm("hi") == "hello"
    core.client = fake_client([ConnectionError("down")] * core.MAX_RETRIES)
    assert raises(RuntimeError, core.call_llm, "hi")
    print("PASS retry: recovers after one failure, raises after the limit")


def test_permissions():
    core.OUTPUT_DIR = Path(tempfile.mkdtemp())
    assert raises(PermissionError, core.run_tool, "coding", "save_code", "t", "x=1")
    assert raises(PermissionError, core.run_tool, "research", "save_code", "t", "x=1")
    assert raises(PermissionError, core.run_tool, "stranger", "save_code", "t", "x=1")
    path = core.run_tool("manager", "save_code", "../../Check Disk!!", "x = 1")
    assert path.parent == core.OUTPUT_DIR and path.name == "check_disk.py"
    print("PASS permissions: only the manager saves, file name is sanitized")


def test_manager_and_team():
    s = team.create_state("t")
    assert team.next_worker(s) == "research"
    s["research"] = "r"
    assert team.next_worker(s) == "coding"
    s["code"] = "x = 1"
    assert team.next_worker(s) == "review"
    s["review"] = {"status": "needs_revision", "feedback": "f"}
    assert team.next_worker(s) == "coding"
    s["revision_count"] = core.MAX_REVISIONS
    assert team.next_worker(s) == "finish"
    s["review"] = {"status": "approved", "feedback": ""}
    assert team.next_worker(s) == "finish"

    core.OUTPUT_DIR = Path(tempfile.mkdtemp())
    versions = iter(["import os\nos.disk_usage('/')", "import shutil\nshutil.disk_usage('/')"])
    team.research = lambda task: "notes"
    team.write_code = lambda task, notes, feedback="": next(versions)
    team.review = lambda task, code: (
        {"status": "needs_revision", "feedback": "bad"} if "os." in code
        else {"status": "approved", "feedback": "good"}
    )
    state = team.run_team("  disk check  ")
    assert state["history"] == ["research", "coding", "review", "coding", "review"]
    assert state["saved_to"].read_text().startswith("import shutil")

    team.review = lambda task, code: {"status": "needs_revision", "feedback": "bad"}
    versions = iter(["x = 1"] * 10)
    state = team.run_team("never approved")
    assert state["revision_count"] == core.MAX_REVISIONS and state["saved_to"] is None
    assert raises(ValueError, team.run_team, "   ")
    print("PASS manager and team: revise, save only approved code, stop at the limit")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "live":
        try:
            print(core.call_llm("Explain in one sentence what an AI agent is."))
        except RuntimeError as e:
            print("Agent could not contact the LLM.")
            print("Reason:", e)
    else:
        test_validation()
        test_retry()
        test_permissions()
        test_manager_and_team()
        print("\nAll offline tests passed.")
