"""Background jobs (alert checker, prediction grader) with their last-run status, shown on the Automation card."""
import threading
import time
from datetime import datetime

from .market import IST

JOBS = {}  # name -> status dict


def run_every(name: str, label: str, fn, every_seconds: int):
    JOBS[name] = {"name": name, "label": label, "every_seconds": every_seconds,
                  "last_run": None, "last_ok": None, "error": None, "fn": fn, "lock": threading.Lock()}

    def loop():
        while True:
            run_now(name)
            time.sleep(every_seconds)
    threading.Thread(target=loop, daemon=True, name=name).start()


def run_now(name: str):
    j = JOBS[name]
    if not j["lock"].acquire(blocking=False):
        return  # already running
    try:
        j["fn"]()
        j["last_ok"], j["error"] = True, None
    except Exception as e:
        j["last_ok"], j["error"] = False, str(e)[:200]
    finally:
        j["last_run"] = datetime.now(IST)
        j["lock"].release()


def status():
    return [{"name": j["name"], "label": j["label"], "every_seconds": j["every_seconds"], "running": True,
             "last_run": j["last_run"].isoformat() if j["last_run"] else None,
             "last_ok": j["last_ok"], "error": j["error"]} for j in JOBS.values()]
