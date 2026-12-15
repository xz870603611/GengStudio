"""Optional paid, text or reference image submission to Volcengine Ark."""
import base64
import json
import re
import subprocess
from urllib.error import HTTPError
import os
from pathlib import Path
import shutil
import sys
import time
from urllib.request import Request, urlopen

endpoint = "https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks"


def api(key, task="", body=None):
    data = json.dumps(body).encode() if body else None
    request = Request(endpoint + task, data=data, headers={
        "Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=60) as response:
            return json.load(response)
    except HTTPError as error:
        try:
            code = json.load(error)["error"]["code"]
        except (ValueError, KeyError, TypeError):
            code = "请核对密钥、模型权限和素材要求"
        raise RuntimeError(f"火山方舟请求失败 HTTP {error.code} {code}") from None


def image_url(source):
    if source.startswith("asset://"):
        if not re.fullmatch(r"asset://[A-Za-z0-9_-]+", source):
            raise ValueError("素材 ID 格式有误")
        return source
    path = Path(source)
    if not path.is_absolute() or not path.is_file() or path.suffix.lower() not in (".jpg", ".jpeg", ".png"):
        raise ValueError("请使用本地 JPEG 或 PNG 图片")
    if path.stat().st_size >= 30_000_000:
        raise ValueError("每张图片应小于 30 MB")
    props = subprocess.check_output(["/usr/bin/sips", "-g", "pixelWidth", "-g", "pixelHeight",
                                     "-g", "format", str(path)], text=True)
    meta = dict(re.findall(r"^  (pixelWidth|pixelHeight|format): (\w+)", props, re.M))
    w, h = int(meta.get("pixelWidth", 0)), int(meta.get("pixelHeight", 0))
    if meta.get("format") not in ("jpeg", "png") or not (300 <= min(w,h) and max(w,h) <= 6000 and .4 <= w/h <= 2.5):
        raise ValueError("需有效 JPEG/PNG，宽高 300 至 6000 像素，比例 0.4 至 2.5")
    return "data:image/" + meta["format"] + ";base64," + base64.b64encode(path.read_bytes()).decode()


def payload(req):
    refs = req.get("references", [])
    seconds = req.get("seconds", 15)
    prompt = req["idea"].strip()
    if not prompt or type(seconds) is not int or not 4 <= seconds <= 15:
        raise ValueError("请输入提示词并选择 4 至 15 秒")
    if len(refs) > 9:
        raise ValueError("最多 9 张参考图片")
    if seconds == 15 and not refs:
        prompt = "创作15秒写实喜剧，角色造型和声线一致，普通话同期对白，环境音。" + prompt
    content = [{"type": "text", "text": prompt}]
    total = len(json.dumps(content))
    for source in refs:
        url = image_url(source)
        total += len(url)
        if total > 63_900_000:
            raise ValueError("请求过大，请减少或压缩参考图")
        content.append({"type": "image_url", "role": "reference_image", "image_url": {"url": url}})
    return {"model": "doubao-seedance-2-0-fast-260128", "content": content, "duration": seconds,
            "ratio": "16:9", "resolution": "720p", "generate_audio": True}


def create(req, key):
    if not key.strip():
        raise ValueError("请输入火山方舟 API Key")
    job = api(key.strip(), body=payload(req))["id"]
    Path(req["output"]).with_suffix(".ark-task.txt").write_text(job)
    for _ in range(450):
        time.sleep(4)
        state = api(key, "/" + job)
        if state["status"] == "succeeded":
            url = state["content"]["video_url"]
            if not url.startswith("https://"):
                raise ValueError("生成结果地址无效")
            with urlopen(url, timeout=120) as src, open(req["output"], "wb") as dst:
                shutil.copyfileobj(src, dst)
            return
        if state["status"] in ("failed", "expired", "cancelled"):
            raise RuntimeError(state.get("error", "云端任务失败"))
    raise TimeoutError("等待超时，请在火山方舟查看任务 " + job)


if __name__ == "__main__":
    try:
        create(json.loads(Path(sys.argv[1]).read_text()), os.environ["ARK_API_KEY"])
    except Exception as exc:
        sys.exit(str(exc))
