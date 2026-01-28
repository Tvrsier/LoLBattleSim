import os

import uvicorn
from dotenv import load_dotenv

load_dotenv()
log_level = os.getenv("LOG_LEVEL", "info")


if __name__ == "__main__":
    uvicorn.run(
        "app.server:app",
        reload=True,
        loop="asyncio",
        log_level=log_level
    )
