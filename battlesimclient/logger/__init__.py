import logging


def setup_logger(level=logging.INFO) -> None:
    logging.basicConfig(
        level=level,
        format='[%(asctime)s] %(levelname)s in %(module)s: %(message)s',
    )