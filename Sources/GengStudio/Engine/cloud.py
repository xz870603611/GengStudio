"""Optional paid, text-only submission to Volcengine Ark."""
import json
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
    with urlopen(request, timeout=60) as response:
        return json.load(response)


def create(req, key):
    prompt = ("创作15秒写实真人喜剧。自然光，表演生动，同一角色跨镜头保持面孔服装和声线一致。"
              "全景交代场景，然后对话正反打、特写反应，结尾反转。普通话同期对白，准确对口型，环境音。"
              "对白配简体中文字幕。剧情：" + req["idea"])
    job = api(key, body={"model": "doubao-seedance-2-0-fast-260128",
                         "content": [{"type": "text", "text": prompt}],
                         "duration": 15, "ratio": "16:9", "resolution": "720p",
                         "generate_audio": True})["id"]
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
    create(json.loads(Path(sys.argv[1]).read_text()), os.environ["ARK_API_KEY"])
