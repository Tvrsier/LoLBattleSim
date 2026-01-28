from fastapi import FastAPI

from app.server_app import ServerApp
from starlette.websockets import WebSocket

app = FastAPI()
server_app = ServerApp()


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await server_app.handle_connection(ws)
