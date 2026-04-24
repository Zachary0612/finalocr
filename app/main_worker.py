import asyncio
import logging
import threading
import time

from config import MQ_BROKER_URL
from app.infrastructure.metrics import start_worker_metrics_server
from app.infrastructure.queue.archive_worker import run_archive_worker
from app.infrastructure.queue.rabbitmq_consumer import run_command_consumer


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

logger = logging.getLogger(__name__)

RECONNECT_DELAY_SECONDS = 5
MAX_RECONNECT_DELAY_SECONDS = 60


def _run_archive_worker_sync() -> None:
    """Run archive worker with automatic reconnection on broker failures."""
    delay = RECONNECT_DELAY_SECONDS
    while True:
        try:
            asyncio.run(run_archive_worker(MQ_BROKER_URL))
            logger.warning("Archive worker exited normally; restarting in %ds…", delay)
        except KeyboardInterrupt:
            logger.info("Archive worker interrupted; stopping.")
            break
        except Exception:
            logger.exception("Archive worker crashed; restarting in %ds…", delay)
        time.sleep(delay)
        delay = min(delay * 2, MAX_RECONNECT_DELAY_SECONDS)


def start_background_archive_worker() -> threading.Thread:
    thread = threading.Thread(
        target=_run_archive_worker_sync,
        name="archive-workflow-consumer",
        daemon=True,
    )
    thread.start()
    logger.info("Archive workflow consumer thread started.")
    return thread


def main() -> None:
    start_worker_metrics_server()
    start_background_archive_worker()

    delay = RECONNECT_DELAY_SECONDS
    while True:
        try:
            run_command_consumer()
            logger.warning("Command consumer exited normally; restarting in %ds…", delay)
        except KeyboardInterrupt:
            logger.info("Command consumer interrupted; shutting down.")
            break
        except Exception:
            logger.exception("Command consumer crashed; restarting in %ds…", delay)
        time.sleep(delay)
        delay = min(delay * 2, MAX_RECONNECT_DELAY_SECONDS)


if __name__ == "__main__":
    main()
