from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
import subprocess
import tempfile
import os
import shutil

app = FastAPI(title="AutoCut AI Backend")

@app.get("/")
def home():
    return {"message": "AutoCut AI Backend is running"}

@app.post("/edit")
async def edit_video(file: UploadFile = File(...)):
    workdir = tempfile.mkdtemp()

    input_path = os.path.join(workdir, "input.mp4")
    output_path = os.path.join(workdir, "output.mp4")

    try:
        with open(input_path, "wb") as f:
            shutil.copyfileobj(file.file, f)

        command = [
            "ffmpeg",
            "-y",
            "-i", input_path,
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-c:a", "aac",
            "-movflags", "+faststart",
            output_path
        ]

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=300
        )

        if result.returncode != 0:
            raise HTTPException(
                status_code=500,
                detail="Video processing failed"
            )

        return FileResponse(
            output_path,
            media_type="video/mp4",
            filename="AutoCut_Edited.mp4"
        )

    finally:
        await file.close()
