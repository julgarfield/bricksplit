import asyncio
import os
import socket
import subprocess
from collections import Counter

import segno
from fastapi import (
    FastAPI,
    Header,
    HTTPException,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import catalog, models, rooms

app = FastAPI()
app.add_middleware(GZipMiddleware, minimum_size=2048)
rooms.init()
online = Counter()


def local_url():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("192.0.2.1", 80))
            ip = sock.getsockname()[0]
    except OSError:
        ip = "127.0.0.1"
    return os.getenv(
        "BRICKSPLIT_URL", f"http://{ip}:{os.getenv('PORT', '8787')}"
    ).rstrip("/")


@app.exception_handler(ValueError)
async def invalid(req: Request, e: ValueError):
    return JSONResponse(
        {"detail": str(e)}, status_code=409 if isinstance(e, rooms.Conflict) else 400
    )


@app.get("/api/search")
def search(q: str):
    return catalog.search(q[:100])


@app.get("/api/photo/{sid}")
def photo(sid: str):
    try:
        return FileResponse(catalog.image(sid))
    except (ValueError, OSError, KeyError, subprocess.SubprocessError):
        raise HTTPException(404, "No catalog image")


def bounded(file, limit):
    raw = file.file.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("File too large")
    return raw


@app.post("/api/scan")
def scan(file: UploadFile):
    try:
        return catalog.scan(bounded(file, 18000000))
    except (ValueError, OSError, RuntimeError, SyntaxError):
        raise ValueError(
            "Cannot read this photo. Try a clear JPG or PNG, or search manually."
        )


@app.post("/api/resolve/{sid}")
def resolve(sid: str):
    return models.resolve(sid)


@app.post("/api/upload/{sid}")
def upload(sid: str, file: UploadFile):
    if sid not in catalog.sets() or not (file.filename or "").lower().endswith(
        (".mpd", ".ldr")
    ):
        raise ValueError("Choose a matching .ldr or .mpd")
    return models.ingest(
        sid, bounded(file, 14000000), "", "Local upload", file.filename
    )


@app.get("/api/model/{mid}/{name}")
def model(mid: str, name: str):
    if name not in [
        "info.json",
        "tasks.json",
        "geometry.json",
        "model.mpd",
        "CAreadme.txt",
        "CAlicense.txt",
        "CAlicense4.txt",
    ]:
        raise ValueError("Unknown asset")
    return FileResponse(models.folder_for(mid) / name)


class Builder(BaseModel):
    name: str
    speed: float = 1


class Setup(BaseModel):
    model: str
    team: list[Builder]
    mode: str
    through: list[str] = Field(default_factory=list)


class Action(BaseModel):
    op: str
    index: int = -1
    task: str = ""
    name: str = ""
    checked: bool = False


@app.post("/api/rooms")
def create(data: Setup):
    code, token = rooms.create(
        data.model, [b.model_dump() for b in data.team], data.mode, data.through
    )
    return {"code": code, "token": token}


@app.get("/api/rooms/{code}")
def lobby(code: str):
    return rooms.lobby(code)


@app.post("/api/rooms/{code}")
def action(code: str, data: Action, authorization: str = Header(default="")):
    token = rooms.change(code, authorization, **data.model_dump())
    return {"token": token, "code": code}


@app.get("/api/invite/{code}")
def invite(code: str, request: Request):
    rooms.lobby(code)
    origin = str(request.base_url).rstrip("/")
    if request.url.hostname in ("localhost", "127.0.0.1", "::1"):
        origin = local_url()
    link = os.getenv("BRICKSPLIT_URL", origin).rstrip("/") + "/#join/" + code
    return {"link": link, "qr": segno.make(link, micro=False).svg_data_uri(scale=5)}


@app.websocket("/live/{code}")
async def live(ws: WebSocket, code: str):
    await ws.accept()
    token = None
    try:
        key = await asyncio.wait_for(ws.receive_text(), 10)
        await run_in_threadpool(rooms.snapshot, code, key)
        token = key
        online[token] += 1
        last = None
        while True:
            state = await run_in_threadpool(rooms.snapshot, code, token, set(online))
            stamp = state["rev"], tuple(b["online"] for b in state["team"])
            if stamp != last:
                await ws.send_json(state)
                last = stamp
            try:
                await asyncio.wait_for(ws.receive_text(), 0.45)
            except TimeoutError:
                pass
    except ValueError:
        await ws.close(code=4003)
    except (TimeoutError, WebSocketDisconnect, RuntimeError):
        pass
    finally:
        if token:
            online[token] -= 1
            if not online[token]:
                del online[token]


app.mount("/", StaticFiles(directory="app/static", html=True), name="static")
