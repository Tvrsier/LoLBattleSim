import logging

from app.client import main
from logger import setup_logger
import asyncio
from dotenv import load_dotenv
import os

load_dotenv()
level = logging.INFO if not bool(os.getenv("DEBUG", "False")) else logging.DEBUG
setup_logger(level)


if __name__ == "__main__":
    asyncio.run(main())
