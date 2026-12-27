import os
import shutil
import subprocess
import tempfile
import threading
import secrets

from fastapi import (
    FastAPI, UploadFile, File,
    HTTPException, BackgroundTasks,
    Header
)
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

app = FastAPI(
    title="AutoCut AI Backend",
    docs_url=None,
    redoc_url=None
)

MAX_SIZE = 20 * 1024 * 1024
processing_lock = threading.Lock()


@app.get("/")
def home():
    return {
        "status": "AutoCut AI Backend running"
    }


@app.post("/edit")
async def edit_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    x_api_key: str = Header(default="")
):

    expected_key = os.environ.get("AUTOCUT_API_KEY")

    if not expected_key:
        raise HTTPException(
            status_code=503,
            detail="Server authentication not configured"
        )

    if not secrets.compare_digest(
        x_api_key, expected_key
    ):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized"
        )

    if not processing_lock.acquire(blocking=False):
        raise HTTPException(
            status_code=429,
            detail="Server busy. Try again later."
        )

    workdir = None

    try:
        workdir = tempfile.mkdtemp(
            prefix="autocut_"
        )

        input_path = os.path.join(
            workdir, "input.mp4"
        )

        output_path = os.path.join(
            workdir, "output.mp4"
        )

        size = 0

        with open(input_path, "wb") as f:
            while True:
                chunk = await file.read(1024 * 1024)

                if not chunk:
                    break

                size += len(chunk)

                if size > MAX_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="Maximum file size is 20 MB"
                    )

                f.write(chunk)

        if size == 0:
            raise HTTPException(
                status_code=400,
                detail="Empty video"
            )

        command = [
            "ffmpeg",
            "-nostdin",
            "-y",
            "-i", input_path,
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-threads", "1",
            "-c:a", "aac",
            "-movflags", "+faststart",
            output_path
        ]

        try:
            result = await run_in_threadpool(
                subprocess.run,
                command,
                capture_output=True,
                text=True,
                timeout=120
            )
        except subprocess.TimeoutExpired:
            raise HTTPException(
                status_code=504,
                detail="Processing timeout"
            )

        if result.returncode != 0:
            raise HTTPException(
                status_code=422,
                detail="Video processing failed"
            )

        background_tasks.add_task(
            shutil.rmtree,
            workdir,
            ignore_errors=True
        )

        workdir = None

        return FileResponse(
            output_path,
            media_type="video/mp4",
            filename="AutoCut_Edited.mp4",
            background=background_tasks
        )

    finally:
        await file.close()

        if workdir:
            shutil.rmtree(
                workdir,
                ignore_errors=True
            )

        processing_lock.release()
