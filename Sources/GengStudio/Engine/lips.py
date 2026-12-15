"""Audio-driven portrait shots. Wav2Lip pretrained weights are for noncommercial use."""
from functools import lru_cache
from pathlib import Path
import subprocess

import cv2
import numpy as np
import onnxruntime as ort

home = Path.home() / "Library/Application Support/GengStudio"


@lru_cache(maxsize=1)
def network():
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    return ort.InferenceSession(str(home / "lip.onnx"), options, providers=["CPUExecutionProvider"])


def mel_features(audio):
    # Wav2Lip expects 80 Slaney mel bins, 50 ms windows and a 12.5 ms hop.
    wave = np.frombuffer(audio, dtype="<f4")
    wave = np.append(wave[0], wave[1:] - 0.97 * wave[:-1])
    windows = np.lib.stride_tricks.sliding_window_view(np.pad(wave, 400, mode="reflect"), 800)[::200]
    spectrum = np.abs(np.fft.rfft(windows * np.hanning(801)[:-1]))
    step = np.log(6.4) / 27
    mel = np.linspace(0.825, 15 + np.log(7.6) / step, 82)
    edges = np.where(mel < 15, mel * 200 / 3, 1000 * np.exp(step * (mel - 15)))
    slopes = edges[:, None] - np.arange(401) * 20
    widths = np.diff(edges)[:, None]
    filters = np.maximum(0, np.minimum(-slopes[:-2] / widths[:-1], slopes[2:] / widths[1:]))
    filters *= 2 / (widths[:-1] + widths[1:])
    db = 20 * np.log10(np.maximum(1e-5, filters @ spectrum.T)) - 20
    return np.clip(8 * (db + 100) / 100 - 4, -4, 4).astype(np.float32)


def face_box(image):
    h, w = image.shape[:2]
    detector = cv2.FaceDetectorYN.create(str(home / "yunet.onnx"), "", (w, h), 0.65)
    faces = detector.detect(image)[1]
    if faces is None:
        raise ValueError("没有检测到正脸，请更换单人近景或关闭口型同步")
    x, y, bw, bh = max(faces, key=lambda face: face[2]*face[3])[:4]
    return max(0, int(x)), max(0, int(y)), min(w, int(x+bw)), min(h, int(y+bh*1.08))


def animate(source, seconds):
    image = cv2.imread(str(source))
    x, y, right, bottom = face_box(image)
    crop = image[y:bottom, x:right]
    face = cv2.resize(crop, (96, 96)).astype(np.float32) / 255
    masked = face.copy()
    masked[48:] = 0
    reference = np.concatenate([masked, face], axis=2).transpose(2, 0, 1)
    audio = subprocess.check_output(["ffmpeg", "-loglevel", "error", "-i", "speech.wav",
                                     "-ar", "16000", "-ac", "1", "-f", "f32le", "-"])
    mel = mel_features(audio)
    alpha = np.zeros((96, 96), np.float32)
    cv2.ellipse(alpha, (48, 71), (37, 19), 0, 0, 360, 1, -1)
    alpha = cv2.resize(cv2.GaussianBlur(alpha, (15, 15), 4), (right-x, bottom-y))[:, :, None]
    height, width = image.shape[:2]
    command = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
               "-s", f"{width}x{height}", "-r", "25", "-i", "-", "-c:v", "libx264",
               "-preset", "veryfast", "-crf", "15", "-pix_fmt", "yuv420p", "talk.mp4"]
    count = seconds * 25
    with subprocess.Popen(command, stdin=subprocess.PIPE) as writer:
        for start in range(0, count, 8):
            offsets = [min(int(i*80/25), mel.shape[1]-16) for i in range(start, min(count, start+8))]
            inputs = {"mel": np.stack([mel[:, i:i+16] for i in offsets])[:, None],
                      "vid": np.repeat(reference[None], len(offsets), axis=0)}
            predictions = network().run(None, inputs)[0]
            for generated in predictions:
                mouth = cv2.resize(generated.transpose(1, 2, 0)*255, (right-x, bottom-y))
                frame = image.copy()
                frame[y:bottom, x:right] = np.clip(mouth*alpha + crop*(1-alpha), 0, 255)
                writer.stdin.write(frame.tobytes())
    if writer.returncode:
        raise RuntimeError("口型视频编码失败")
