import json
import os
from pathlib import Path

import subprocess
import sys
from weights import prepare

os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"
os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ["PATH"]
home = Path.home() / "Library/Application Support/GengStudio"
request = json.loads(Path(sys.argv[1]).read_text())
shot = request["shots"][0]

model = prepare(home)

import torch
from diffusers import WanPipeline, AutoencoderKLWan

vae = AutoencoderKLWan.from_pretrained(model, subfolder="vae", torch_dtype=torch.float32)
vae.enable_tiling()
pipe = WanPipeline.from_pretrained(model, vae=vae, torch_dtype=torch.bfloat16).to("mps")
frames = pipe(prompt=shot["prompt"], width=640, height=352, num_frames=16*shot["seconds"]+1,
              num_inference_steps=24, guidance_scale=5.0, output_type="np").frames[0]
subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                "-s", "640x352", "-r", "16", "-i", "-", "-c:v", "libx264",
                "-pix_fmt", "yuv420p", request["output"]], check=True,
               input=(frames.clip(0, 1)*255).astype("uint8").tobytes())
