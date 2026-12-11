"""CU-0.3 reading exercise: do not run this file before you write your prediction.

Read main() and write the lines it will log, in order, to predictions.txt (one event per line).
Then run the tests. The delays are chosen so that no two timers fire within 50 milliseconds of each other, so a slow machine
does not change the order.
"""
import asyncio

LOG = []


def log(event):
    LOG.append(event)


async def fetch(name, delay):
    log("start " + name)
    await asyncio.sleep(delay)
    log("done " + name)
    return name


async def main():
    log("main begins")
    background = asyncio.create_task(fetch("B", 0.20))
    log("task created")
    await fetch("A", 0.05)
    log("A returned")
    results = await asyncio.gather(fetch("C", 0.25), fetch("D", 0.05))
    log("gathered " + ",".join(results))
    await background
    log("main ends")


def run():
    del LOG[:]
    asyncio.run(main())
    return list(LOG)


if __name__ == "__main__":
    for line in run():
        print(line)
