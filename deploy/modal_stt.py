"""Deploy separately from the game host. No Discord config or player IDs."""

import modal
from fastapi import Request
from fastapi.responses import PlainTextResponse


def download_model():
    from huggingface_hub import snapshot_download

    snapshot_download(
        "dropbox-dash/faster-whisper-large-v3-turbo",
        local_dir="/opt/whisper",
        allow_patterns=["*.json", "*.txt", "model.bin"],
    )


image = (
    modal.Image.from_registry(
        "nvidia/cuda:12.6.3-cudnn-runtime-ubuntu22.04", add_python="3.12"
    )
    .pip_install("fastapi[standard]", "faster-whisper==1.2.1", "numpy>=2,<3")
    .run_function(download_model)
)
app = modal.App("zasmine-korean-stt")
_model = None


def recognize(raw):
    global _model
    import numpy as np
    from faster_whisper import WhisperModel

    if _model is None:
        _model = WhisperModel(
            "/opt/whisper", device="cuda", compute_type="float16", local_files_only=True
        )
    if not raw:
        return "OK"
    audio = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
    peak = float(np.max(np.abs(audio)))
    if peak < 0.002:
        return ""
    audio *= min(10.0, 0.8 / peak)
    segments, _ = _model.transcribe(
        np.pad(audio, (1600, 3200)),
        language="ko",
        beam_size=3,
        temperature=0,
        condition_on_previous_text=False,
    )
    return " ".join(part.text for part in segments)


async def handle(request, run):
    if request.headers.get("content-type") != "application/octet-stream":
        return PlainTextResponse("", 415)
    raw = bytearray()
    async for part in request.stream():
        if len(raw) + len(part) > 128000:
            return PlainTextResponse("", 413)
        raw.extend(part)
    if raw and (len(raw) < 6400 or len(raw) % 2):
        return PlainTextResponse("", 400)
    try:
        return PlainTextResponse(run(raw), headers={"Cache-Control": "no-store"})
    except Exception:  # noqa: BLE001
        # Never attach audio, model output or third-party exceptions to HTTP errors.
        return PlainTextResponse("", 503)


@app.function(
    image=image,
    gpu="T4",
    cpu=1,
    memory=4096,
    min_containers=0,
    max_containers=1,
    scaledown_window=60,
    timeout=75,
)
@modal.fastapi_endpoint(method="POST", requires_proxy_auth=True)
async def korean(request: Request):
    return await handle(request, recognize)
