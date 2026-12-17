"""Sequential vs parallel: three independent checks, simulated with sleep."""
import asyncio
import time

CHECKS = [("Disk check", 3), ("Port check", 2), ("Memory check", 4)]


async def check(name, seconds):
    print(f"{name} started")
    await asyncio.sleep(seconds)    # stands in for slow work
    print(f"{name} finished")
    return f"{name}: OK"


async def sequential():
    return [await check(name, seconds) for name, seconds in CHECKS]


async def parallel():
    return await asyncio.gather(*(check(name, seconds) for name, seconds in CHECKS))


async def main():
    for label, runner in (("SEQUENTIAL", sequential), ("PARALLEL", parallel)):
        print("\n" + "=" * 50)
        print(label)
        print("=" * 50)
        start = time.perf_counter()
        results = await runner()
        print("\nResults:", results)
        print(f"{label.capitalize()} time: {time.perf_counter() - start:.2f} seconds")


if __name__ == "__main__":
    asyncio.run(main())
