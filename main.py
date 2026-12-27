import os
import shutil
import subprocess
import tempfile

from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse

app = FastAPI(
    title="AutoCut AI Backend",
    docs_url=None,
    redoc_url=None
)

MAX_SIZE = 20 * 1024 * 1024

@app.get("/")
def home():
    return {"status": "AutoCut AI Backend running"}

@app.post("/edit")
async def edit_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    workdir = tempfile.mkdtemp(prefix="autocut_")
    input_path = os.path.join(workdir, "input.mp4")
    output_path = os.path.join(workdir, "output.mp4")

    try:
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
                        detail="Maximum upload size is 20 MB"
                    )

                f.write(chunk)

        if size == 0:
            raise HTTPException(
                status_code=400,
                detail="Empty video file"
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
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=120
            )
        except subprocess.TimeoutExpired:
            raise HTTPException(
                status_code=504,
                detail="Video processing timeout"
            )

        if result.returncode != 0:
            raise HTTPException(
                status_code=422,
                detail="Video could not be processed"
            )

        background_tasks.add_task(
            shutil.rmtree, workdir,
            ignore_errors=True
        )

        return FileResponse(
            output_path,
            media_type="video/mp4",
            filename="AutoCut_Edited.mp4",
            background=background_tasks
        )

    except Exception:
        shutil.rmtree(workdir, ignore_errors=True)
        raise

    finally:
        await file.close()
