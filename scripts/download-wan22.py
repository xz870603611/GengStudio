"""Download only the pinned Wan components. Reuse verified files after interruption."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import fcntl
import os
import shutil
import subprocess

root = Path.home() / "Library/Application Support/GengStudio/Wan22"
root.mkdir(parents=True, exist_ok=True)
lock = (root.parent / "wan22.lock").open("a")
fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
data = json.loads((Path(__file__).resolve().parents[1] / "Sources/GengStudio/Engine/wan22_files.json").read_text())
repo = "SarthakRawool/Wan2.2-TI2V-5B-MLX-8bit-LowMem"


def verified(file, item):
    if not file.is_file() or file.stat().st_size != item["size"]:
        return False
    with file.open("rb") as f:
        if "lfs" in item:
            return hashlib.file_digest(f, "sha256").hexdigest() == item["lfs"]["sha256"]
        blob = b"blob %d\0" % item["size"] + f.read()
        return hashlib.sha1(blob).hexdigest() == item["blobId"]


def fetch(item):
    name, size = item["rfilename"], item["size"]
    dest = root / name
    if verified(dest, item):
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    url = f'https://huggingface.co/{repo}/resolve/{data["sha"]}/{name}?download=true'
    with tmp.open("wb") as out:
        def piece(start):
            if shutil.disk_usage(root).free < 4 * 1024**3:
                raise OSError("请留出至少 4 GiB 运行空间")
            end = min(size, start + 16_000_000)
            chunk = subprocess.check_output(["curl", "-fsSL", "--retry", "4", "--max-time", "150",
                                             "-r", f"{start}-{end-1}", url])
            if len(chunk) != end-start or os.pwrite(out.fileno(), chunk, start) != len(chunk):
                raise IOError(f"{name} 分段长度有误")
        with ThreadPoolExecutor(10) as pool:
            list(pool.map(piece, range(0, size, 16_000_000)))
    if not verified(tmp, item):
        raise IOError(f"{name} 校验失败")
    tmp.replace(dest)


for index, entry in enumerate(data["siblings"], 1):
    print(index, entry["rfilename"], flush=True)
    fetch(entry)
