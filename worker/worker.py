"""
worker.py — polling задач у Controller-а и запуск парсинга.
"""

import logging
import os
import time

import requests

from parser import parse_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

CONTROLLER_URL = os.environ.get("CONTROLLER_URL", "http://controller:8000").rstrip("/")
POLL_INTERVAL = int(os.environ.get("POLL_INTERVAL", "5"))


def fetch_pending_task() -> dict | None:
    try:
        r = requests.get(f"{CONTROLLER_URL}/api/tasks/pending/", timeout=10)
        r.raise_for_status()
        return r.json().get("task")
    except Exception as e:
        logger.error("Failed to fetch pending task: %s", e)
        return None


def send_result(task_id: int, status: str, data: dict):
    payload = {"task_id": task_id, "status": status, **data}
    try:
        r = requests.post(f"{CONTROLLER_URL}/api/result/", json=payload, timeout=10)
        r.raise_for_status()
        logger.info("Result sent for task #%s: %s", task_id, status)
    except Exception as e:
        logger.error("Failed to send result for task #%s: %s", task_id, e)


def process_task(task: dict):
    task_id = task["id"]
    logger.info("Processing task #%s — router %s", task_id, task["router_ip"])

    try:
        result = parse_router(
            ip=task["router_ip"],
            login=task["router_login"],
            password=task["router_password"],
            router_type=task.get("router_type", "auto"),
        )
        send_result(task_id, "success", result)
    except Exception as e:
        logger.error("Task #%s failed: %s", task_id, e)
        send_result(task_id, "error", {"error_message": str(e)})


def main():
    logger.info("Worker started. Controller: %s, poll interval: %ss", CONTROLLER_URL, POLL_INTERVAL)
    while True:
        task = fetch_pending_task()
        if task:
            process_task(task)
        else:
            logger.debug("No pending tasks, sleeping %ss", POLL_INTERVAL)
            time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
