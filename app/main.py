from pathlib import Path

from fastapi import FastAPI, WebSocket, HTTPException
from fastapi.responses import FileResponse
from app.core.logging import setup_logging
from app.api.v1 import rooms, health, participants, media, ice, sse_stream, chat
from app.ws.signaling import signaling_endpoint, startup_ws_services, shutdown_ws_services
from fastapi.middleware.cors import CORSMiddleware
from app.core.settings import settings


setup_logging()
app = FastAPI(title="Video Backend SDK")
WEB_DIR = Path(settings.web_static_dir).resolve()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:51630",
        "http://localhost:63249",  # Vite frontend
        "*",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(health.router, prefix="/v1")
app.include_router(rooms.router, prefix="/v1")
app.include_router(participants.router, prefix="/v1")
app.include_router(media.router, prefix="/v1")
app.include_router(ice.router, prefix="/v1")
app.include_router(chat.router, prefix="/v1")
# app.include_router(sse_stream.router, prefix="/v1")


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await signaling_endpoint(websocket)


@app.on_event("startup")
async def _startup_event():
    await startup_ws_services()


@app.on_event("shutdown")
async def _shutdown_event():
    await shutdown_ws_services()


@app.get("/", include_in_schema=False)
async def web_index():
    index_file = WEB_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="index.html not found")
    return FileResponse(index_file)


@app.get("/index.esm.js", include_in_schema=False)
async def web_sdk_bundle():
    bundle_file = WEB_DIR / "index.esm.js"
    if not bundle_file.exists():
        raise HTTPException(status_code=404, detail="index.esm.js not found")
    return FileResponse(bundle_file, media_type="application/javascript")
