"""One local Wan 2.2 TI2V shot. No server, image upload or talking-head fallback."""
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ENGINE = Path(__file__).resolve().parent
HOME = Path.home() / "Library/Application Support/GengStudio"
MODEL = HOME / "Wan22"
FPS = 24


def settings(request):
    shot, = request["shots"]
    image = ENGINE / shot.get("source", "")
    if not image.is_file() or image.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise ValueError("请先导入 PNG、JPEG 或 WebP 首帧。")
    seconds = shot["seconds"]
    if type(seconds) is not int or not 2 <= seconds <= 5:
        raise ValueError("本地图生视频支持 2 到 5 秒。")
    prompt = shot["prompt"].strip()
    if not prompt:
        raise ValueError("请填写人物动作描述。")
    return image, seconds, prompt


def render(request, report):
    image, seconds, prompt = settings(request)
    output = Path(request["output"])
    if output.exists():
        raise FileExistsError(output)
    ffmpeg = shutil.which("ffmpeg", path="/opt/homebrew/bin:/usr/local/bin:" + os.getenv("PATH", ""))
    if not ffmpeg:
        raise RuntimeError("找不到 FFmpeg。")
    for part in json.loads((ENGINE / "wan22_files.json").read_text())["siblings"]:
        file = MODEL / part["rfilename"]
        if not file.is_file() or file.stat().st_size != part["size"]:
            raise RuntimeError("Wan 2.2 模型未安装完整，请运行 bash scripts/setup-wan22.sh")
    if shutil.disk_usage(HOME).free < 2 * 1024**3:
        raise RuntimeError("磁盘空间不足，请至少留出 2 GiB。")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    import mlx.core as mx
    from shutter.core.memory import MemoryGuard, default_probe
    from shutter.core.pool import ModelPool
    from shutter.families.wan.pipeline import ModelSource, Settings, WanPipeline
    mx.set_cache_limit(384 * 1024**2)
    manifest = json.loads((MODEL / "shuttrr.json").read_text())
    if manifest["variant"] != "wan2.2-ti2v-5b":
        raise ValueError("模型类型不匹配")
    guard = MemoryGuard(default_probe(), headroom_bytes=2**30)
    models = ModelSource(MODEL, manifest, "wan22", ModelPool(guard), "stream_tight")
    width, height = 640, 352
    config = Settings(prompt=prompt, image=str(image), width=width, height=height,
                      frames=seconds * FPS + 1, steps=20, guidance=5.0,
                      shift=5.0, seed=42, scheduler="unipc")
    guard.begin_run()
    def update(progress, stage):
        action, reason = guard.watch_step(own_bytes=mx.get_active_memory())
        if action == "relieve":
            mx.clear_cache()
        elif action == "stop":
            raise RuntimeError("内存压力过高，任务已停止。" + reason)
        report(progress, stage)

    try:
        pipeline = WanPipeline(MODEL, manifest, report=update)
        frames, info = pipeline.generate(config, models, keep_warm=False)
    finally:
        guard.end_run()
    if frames.shape != (seconds * FPS + 1, height, width, 3) or str(frames.dtype) != "uint8":
        raise RuntimeError("视频帧格式异常")
    report(0.97, "编码 MP4")
    # Wan includes both endpoints. Drop the terminal sample for exact clip duration.
    subprocess.run([ffmpeg, "-nostdin", "-loglevel", "error", "-n", "-f", "rawvideo",
                    "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(FPS),
                    "-i", "-", "-an", "-c:v", "libx264", "-crf", "16", "-pix_fmt",
                    "yuv420p", "-movflags", "+faststart", str(output)],
                   input=frames[:-1].tobytes(), check=True)
    print(json.dumps(info, ensure_ascii=False), flush=True)
    report(1, "完成")


def main():
    request = json.loads(Path(sys.argv[1]).read_text())
    HOME.mkdir(exist_ok=True, parents=True)
    with (HOME / "wan22.lock").open("a") as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("已有本地图生视频任务正在运行。") from None
        started = time.monotonic()
        def report(progress, stage):
            label = {"encoding the prompt": "编码动作描述", "encoding the image": "读取首帧",
                     "decoding": "解码视频"}.get(stage, stage)
            label = label.replace("denoising, step ", "生成动作 ").replace(" of ", "/")
            print(f"Wan 2.2  {progress:.0%}  {label}  ·  {time.monotonic()-started:.0f} 秒", flush=True)
        render(request, report)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, OSError, ImportError) as exc:
        sys.exit(str(exc))
