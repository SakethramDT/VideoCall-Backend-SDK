from fastapi import Request, APIRouter
from sse_starlette.sse import EventSourceResponse
import asyncio
import os
import time

router = APIRouter(prefix="/data", tags=["data"])

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
LOG_FILE = os.path.join(BASE_DIR, "logs", "video-backend-sdk.log")

HEARTBEAT_INTERVAL = 15  # seconds


async def log_generator(request: Request):
    last_heartbeat = time.time()

    # Open file and move cursor to the end
    with open(LOG_FILE, "r") as file:
        file.seek(0, os.SEEK_END)

        while True:
            # Stop if client disconnects
            if await request.is_disconnected():
                print("Client disconnected")
                break

            line = file.readline()
            now = time.time()

            if line:
                last_heartbeat = now
                yield {
                    "event": "log",
                    "data": line.rstrip()
                }

            # Send heartbeat if idle for HEARTBEAT_INTERVAL
            elif now - last_heartbeat >= HEARTBEAT_INTERVAL:
                last_heartbeat = now
                yield {
                    "event": "heartbeat",
                    "data": "ping"
                }

            else:
                await asyncio.sleep(0.3)  # prevent CPU burn


@router.get("/logs/stream")
async def stream_logs(request: Request):
    return EventSourceResponse(log_generator(request))
