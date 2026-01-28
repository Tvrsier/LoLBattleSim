import asyncio

from app.client_core import LoLClient


async def main():
    name = input("Enter your name: ").strip() or "player"

    client = LoLClient("ws://localhost:8000/ws", name)
    await client.connect()
    await client.run()


if __name__ == "__main__":
    asyncio.run(main())
