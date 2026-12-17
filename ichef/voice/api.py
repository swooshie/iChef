"""Local speech processing. Only 16 kHz mono signed PCM reaches recognition."""
from functools import lru_cache
from io import BytesIO
import logging
from pathlib import Path
from threading import Lock
import wave

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from ichef.voice.models import KOKORO, STYLES, VOICE, WHISPER
from ichef.voice.replies import phrases, spoken

router = APIRouter(prefix="/voice")
web = StaticFiles(directory=Path(__file__).parent / "web", html=True)
MAX_BYTES = 30 * 16000 * 2
recognition = Lock()
playback = Lock()


@lru_cache(maxsize=1)
def recognizer():
    from faster_whisper import WhisperModel
    return WhisperModel(str(WHISPER), device="cpu", compute_type="int8",
                        cpu_threads=4, local_files_only=True)


@lru_cache(maxsize=1)
def speaker():
    from piper_tts import PiperVoice
    return PiperVoice.load(VOICE)


@lru_cache(maxsize=1)
def kokoro():
    from kokoro_onnx import Kokoro
    return Kokoro(str(KOKORO), str(STYLES))


def transcribe(raw):
    import numpy as np
    samples = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
    if np.max(np.abs(samples)) < 0.005:
        return ""
    with recognition:
        segments, _ = recognizer().transcribe(
            samples, language="en", beam_size=2, condition_on_previous_text=False,
            vad_filter=True, vad_parameters={"min_silence_duration_ms": 450},
        )
        return " ".join(s.text.strip() for s in segments if s.no_speech_prob < .65).strip()


def synthesize(text):
    import numpy as np
    output = BytesIO()
    with playback:
        try:
            samples, rate = kokoro().create(text, voice="af_heart", speed=1.0, lang="en-us")
            if not samples.size or not np.isfinite(samples).all():
                raise ValueError("Invalid speech data")
        except Exception as exc:
            # Native phonemizer and inference errors vary between platforms.
            logging.getLogger(__name__).warning("Using Piper after Kokoro error: %s", type(exc).__name__)
            with wave.open(output, "wb") as wav:
                speaker().synthesize_wav(text, wav)
        else:
            with wave.open(output, "wb") as wav:
                wav.setparams((1, 2, rate, 0, "NONE", ""))
                wav.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return output.getvalue()


@router.post("/listen")
async def listen(request: Request):
    if request.headers.get("content-type") != "application/octet-stream":
        raise HTTPException(415, "Expected 16 kHz mono PCM.")
    audio = bytearray()
    async for chunk in request.stream():
        if len(audio) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Please speak for under 30 seconds.")
        audio.extend(chunk)
    if len(audio) < 3200 or len(audio) % 2:
        raise HTTPException(422, "Incomplete audio. Please try again.")
    try:
        text = await run_in_threadpool(transcribe, audio)
    except (OSError, RuntimeError, ValueError, ImportError) as exc:
        raise HTTPException(503, "Whisper unavailable. Check the local voice installation.") from exc
    return {"text": text}


class Speech(BaseModel):
    text: str = Field(min_length=1, max_length=2000, pattern=r"\S")


@router.post("/phrases")
def speech_parts(speech: Speech):
    return phrases(speech.text)


@router.post("/speak")
def speak(speech: Speech):
    try:
        audio = synthesize(spoken(speech.text))
    except (OSError, RuntimeError, ValueError, ImportError) as exc:
        raise HTTPException(503, "Piper unavailable. Check the local voice installation.") from exc
    return Response(audio, media_type="audio/wav", headers={"Cache-Control": "no-store"})
