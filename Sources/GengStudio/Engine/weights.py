import fcntl
from pathlib import Path
import shutil

repo = "Wan-AI/Wan2.1-T2V-1.3B-Diffusers"
revision = "0fad780a534b6463e45facd96134c9f345acfa5b"


def compress(source, target):
    import torch
    from safetensors.torch import load_file, save_file
    tensors = load_file(source)
    compact = {k: v.bfloat16() if v.is_floating_point() else v for k, v in tensors.items()}
    temporary = target.with_suffix(".part")
    save_file(compact, temporary, metadata={"format": "pt"})
    temporary.replace(target)


def prepare(home):
    from huggingface_hub import hf_hub_download, list_repo_files
    model = home / "Wan"
    staging = home / "download"
    with (home / "download.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if model.exists():
            return model
        files = list_repo_files(repo, revision=revision)
        for name in sorted(files):
            if not name.endswith((".json", ".model", ".safetensors")):
                continue
            target = staging / name
            source = home / "incoming" / name
            if target.exists():
                source.unlink(missing_ok=True)
                continue
            if shutil.disk_usage(home).free < 10_000_000_000:
                raise RuntimeError("可用空间不足 10 GB，已暂停。释放空间后重试可继续下载。")
            print("下载 " + name, flush=True)
            hf_hub_download(repo, name, revision=revision, local_dir=home / "incoming")
            target.parent.mkdir(exist_ok=True, parents=True)
            if name.endswith(".safetensors") and not name.startswith("vae/"):
                compress(source, target)
                source.unlink()
            else:
                source.replace(target)
        staging.rename(model)
    return model
