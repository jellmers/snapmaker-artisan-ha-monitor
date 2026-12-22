import logging
import sys
import runpy
from pathlib import Path
from logging.handlers import RotatingFileHandler

BASE_DIR = Path(__file__).resolve().parent
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

logger = logging.getLogger("artisan")
logger.setLevel(logging.INFO)
logger.propagate = False

handler = RotatingFileHandler(
    LOG_DIR / "artisan.log",
    maxBytes=5 * 1024 * 1024,
    backupCount=4,
    encoding="utf-8"
)

handler.setFormatter(logging.Formatter(
    "%(asctime)s | %(levelname)s | %(message)s"
))

logger.addHandler(handler)


class LogStream:

    def __init__(self, level):
        self.level = level

    def write(self, message):
        if message.strip():
            logger.log(self.level, message.strip())
        return len(message)

    def flush(self):
        handler.flush()

    def isatty(self):
        return False


sys.stdout = LogStream(logging.INFO)
sys.stderr = LogStream(logging.ERROR)

logger.info("Artisan monitoring service starting")

try:
    runpy.run_path(
        str(BASE_DIR / "artisan_mqtt.py"),
        run_name="__main__"
    )

except Exception:
    logger.exception("Monitoring service failed")
    raise

finally:
    logger.info("Artisan monitoring service stopped")
    logging.shutdown()
