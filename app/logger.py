import logging
from pathlib import Path
from app.config import config


def setup_logging():
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.addHandler(console_handler)

    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.DEBUG if config.DEBUG else logging.WARNING
    )
    logging.getLogger("watchfiles").setLevel(logging.WARNING)
