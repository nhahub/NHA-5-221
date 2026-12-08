import sys
import time


def log(message):
    print(time.strftime("%H:%M:%S") + " " + message, flush=True)


def run_step(label, action):
    started = time.perf_counter()
    result = action()
    log(f"{label} finished in {time.perf_counter() - started:.1f}s")
    return result


def silent_step(label, action):
    return action()


def error(message):
    print(message, file=sys.stderr, flush=True)
