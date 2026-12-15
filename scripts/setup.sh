#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
base="$HOME/Library/Application Support/GengStudio"
mkdir -p "$base"
python3.11 -m venv "$base/venv"
"$base/venv/bin/python" -m pip install 'torch>=2.6,<2.10' 'diffusers==0.35.2' 'transformers==4.56.2' accelerate ftfy sentencepiece protobuf pillow 'numpy<2.4' 
"$base/venv/bin/python" -m pip install 'opencv-python-headless==5.1.0.95' 'onnxruntime==1.32.0' 'mlx-lm==0.28.3'
fetch_model() {
    local dest="$base/$1" expected="$2" url="$3"
    if [[ -f "$dest" ]] && echo "$expected  $dest" | shasum -a 256 -c -; then
        return
    fi
    curl -fLsS --retry 2 "$url" -o "$dest.part"
    echo "$expected  $dest.part" | shasum -a 256 -c -
    mv "$dest.part" "$dest"
}
fetch_model lip.onnx 4e67552e9bb8f981eab6d8a03ab3436fa57c3c450704512969bf51f88ccb2d28 https://huggingface.co/bluefoxcreation/Wav2lip-Onnx/resolve/921db35c2c6acdeb4c21c773e4342c00e8985bae/wav2lip_gan.onnx
fetch_model yunet.onnx 8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4 https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx
