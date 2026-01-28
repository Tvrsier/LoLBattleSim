from __future__ import annotations

import asyncio
import logging
from typing import Optional

from prompt_toolkit import PromptSession
from prompt_toolkit.output.win32 import NoConsoleScreenBufferError

logger = logging.getLogger("battlesim.client.input")


class AsyncInput:
    def __init__(self) -> None:
        self._session: Optional[PromptSession] = None

        try:
            self._session = PromptSession()
            logger.debug("prompt_toolkit enabled")
        except NoConsoleScreenBufferError:
            logger.warning(
                "prompt_toolkit unavailable (PyCharm console). "
                "Falling back to basic async input."
            )

    async def prompt(self, text: str) -> str:
        if self._session:
            return (await self._session.prompt_async(text)).strip()

        return (await asyncio.to_thread(input, text)).strip()
