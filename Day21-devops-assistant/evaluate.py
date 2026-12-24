"""Does the assistant pick the right tool?   python evaluate.py   (exit code 1 if any case fails)"""
import asyncio
import sys
import time

from agent import MODEL_NAME, get_agent, tools_used

CASES = [   # (question, tool that must be used; None = no tool should be used)
    ("How much RAM is available on this machine?", "memory_usage"),
    ("How much free disk space is there on /?", "disk_usage"),
    ("Is port 11434 open on host.docker.internal?", "check_port"),
    ("My pod is in CrashLoopBackOff, what should I check?", "search_runbook"),
    ("How do I free up Docker disk space?", "search_runbook"),
    ("What is the capital of France?", None),
]


async def main():
    agent = await get_agent()
    print(f"Model: {MODEL_NAME}\n")
    passed = 0
    for question, expected in CASES:
        start = time.perf_counter()
        try:
            result = await agent.ainvoke({"messages": [("user", question)]},
                                         config={"recursion_limit": 10})
            used = tools_used(result)
        except Exception as exc:
            used = [f"error: {type(exc).__name__}"]
        ok = (expected in used) if expected else not used
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {time.perf_counter() - start:5.1f}s  "
              f"expected={expected or 'no tool':<15} used={used or 'no tool'}\n      {question}")
    print(f"\n{passed}/{len(CASES)} passed")
    sys.exit(0 if passed == len(CASES) else 1)


if __name__ == "__main__":
    asyncio.run(main())
