"""Download public models once. Runtime always loads files from disk."""
from pathlib import Path

import requests

from ichef.paths import ROOT

MODELS = ROOT / "data" / "models"
WHISPER = MODELS / "small.en"
VOICE = MODELS / "en_US-lessac-medium.onnx"
KOKORO = MODELS / "kokoro-v1.0.onnx"
STYLES = MODELS / "voices-v1.0.bin"


def fetch(url: str, dest: Path):
    if dest.is_file():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    print("Downloading", dest.name, flush=True)
    with requests.get(url, stream=True, timeout=(15, 120)) as response:
        response.raise_for_status()
        with part.open("wb") as out:
            for chunk in response.iter_content(1024 * 1024):
                out.write(chunk)
        if "Content-Length" in response.headers and "Content-Encoding" not in response.headers:
            if part.stat().st_size != int(response.headers["Content-Length"]):
                raise IOError("Incomplete model download")
    part.replace(dest)


if __name__ == "__main__":
    for dest in (KOKORO, STYLES):
        fetch("https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/" + dest.name, dest)
    for suffix in (".json", ""):
        dest = Path(str(VOICE) + suffix)
        fetch("https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/" + dest.name, dest)
    for filename in ("config.json", "tokenizer.json", "vocabulary.txt", "model.bin"):
        fetch("https://huggingface.co/Systran/faster-whisper-small.en/resolve/main/" + filename, WHISPER / filename)
