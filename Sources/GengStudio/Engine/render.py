import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ["PATH"]
root = Path(__file__).resolve().parent
home = Path.home() / "Library/Application Support/GengStudio"
cache = home / "renders"
cache.mkdir(parents=True, exist_ok=True)


def run(*args):
    subprocess.run(list(map(str, args)), check=True)


def subtitle(text, seconds):
    text = text.replace("\\", "＼").replace("{", "｛").replace("}", "｝").replace("\n", " ")
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 0
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Main,PingFang SC,48,&H00FFFFFF,&H00FFFFFF,&H00101010,&H66000000,-1,0,0,0,100,100,0,0,1,3,2,2,65,65,48,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
Dialogue: 0,0:00:00.00,0:00:{seconds:02d}.00,Main,,0,0,0,,{text}
"""


def render(shot):
    source = Path(shot["source"])
    if not source.is_absolute():
        source = root / source
    if not source.is_file():
        raise ValueError("请为每个分镜导入素材或生成 AI 画面")
    cloned = shot["voice"] in ("罗道人", "剑侠客", "女子")
    version = []
    if cloned:
        for name in ("角色.json", shot["voice"] + ".wav"):
            version.append((home / "voices" / name).stat().st_mtime_ns)
    key = json.dumps([shot, source.stat().st_mtime_ns, 2, version], sort_keys=True)
    result = cache / (hashlib.sha256(key.encode()).hexdigest() + ".mp4")
    if result.exists():
        return result
    seconds = shot["seconds"]
    line = shot["line"].strip()
    if line:
        if cloned:
            speech = "voice.wav"
            run(home / "speech/bin/python", root / "clone.py", shot["voice"], line, speech)
        else:
            speech = "voice.aiff"
            run("say", "-v", shot["voice"], "-r", 215, "-o", speech, "--", line)
        length = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                       "format=duration", "-of", "csv=p=0", speech]))
        speed = max(1, length / (seconds - 0.25))
        if speed > 1.55:
            raise ValueError(f'{shot["role"]} 的台词太长，请延长镜头或拆分台词')
        audio = ["-i", speech, "-af", f"atempo={speed},adelay=120:all=1,apad"]
    else:
        audio = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    Path("lines.ass").write_text(subtitle(line, seconds))
    still = source.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".bmp")
    if still and line and shot.get("lip"):
        from lips import animate
        run("ffmpeg", "-y", "-loglevel", "error", *audio, "-t", seconds, "-ar", 48000, "speech.wav")
        animate(source, seconds)
        audio = ["-i", "speech.wav"]
        source = "talk.mp4"
        still = False
    inputs = ["-i", source] if still else ["-stream_loop", "-1", "-i", source]
    if still:
        frames = 30 * seconds
        video = ("scale=2560:1440:force_original_aspect_ratio=increase,crop=2560:1440,"
                 f"zoompan=z='1+0.08*on/{frames}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':"
                 f"d={frames}:s=1280x720:fps=30")
    else:
        video = "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,fps=30"
    run("ffmpeg", "-loglevel", "error", "-y", *inputs, *audio, "-map", "0:v:0", "-map",
        "1:a:0", "-vf", video + ",setsar=1,ass=lines.ass", "-t", seconds, "-c:v",
        "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac",
        "-ar", 48000, "-ac", 2, "shot.mp4")
    os.replace("shot.mp4", result)
    return result


def main():
    request = json.loads(Path(sys.argv[1]).read_text())
    output = Path(request["output"])
    with tempfile.TemporaryDirectory(dir=cache) as folder:
        os.chdir(folder)
        clips = [render(s) for s in request["shots"]]
        Path("list.txt").write_text("".join(f"file '../{c.name}'\n" for c in clips))
        run("ffmpeg", "-loglevel", "error", "-f", "concat", "-safe", 0, "-i", "list.txt",
            "-c", "copy", "-movflags", "+faststart", "movie.mp4")
        shutil.copyfile("movie.mp4", output)


if __name__ == "__main__":
    main()
