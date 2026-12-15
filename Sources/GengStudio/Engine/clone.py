"""Generate a line with one of the locally installed reference voices."""
import json
from pathlib import Path
import sys

import mlx.core as mx
from mlx_audio.tts.utils import load_model
import numpy as np
from scipy.io import wavfile


def synthesize(role, line, output):
    base = Path.home() / "Library/Application Support/GengStudio"
    folder = base / "voices"
    references = json.loads((folder / "角色.json").read_text())
    text = references[role]
    rate, audio = wavfile.read(folder / (role + ".wav"))
    if rate != 24000 or audio.ndim != 1 or audio.dtype != np.int16:
        raise ValueError("角色音频需使用 24 kHz 单声道 PCM16 WAV")
    model = load_model(str(base / "QwenVoice"))
    mx.random.seed(7)
    results = model.generate(text=line, lang_code="chinese", ref_text=text,
                             ref_audio=mx.array(audio.astype(np.float32) / 32768),
                             temperature=0.65, max_tokens=max(120, len(line) * 10))
    wave = np.concatenate([np.array(item.audio).flatten() for item in results])
    wavfile.write(output, 24000, np.int16(np.clip(wave, -1, 1) * 30000))


if __name__ == "__main__":
    synthesize(*sys.argv[1:])
