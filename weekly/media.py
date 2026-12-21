"""Small local previews for the agent. No rendering or generative service calls."""
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def digest(source):
    with source.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect_video(source):
    args = ["ffprobe", "-v", "error", "-show_entries",
            "format=duration:stream=codec_type,width,height,codec_name", "-of", "json", str(source)]
    result = subprocess.run(args, capture_output=True)
    if result.returncode:
        raise ValueError(f"无法读取视频 {source.name}，请检查登录状态或重新打开该素材")
    data = json.loads(result.stdout)
    video = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
    audio = next((s for s in data["streams"] if s["codec_type"] == "audio"), None)
    duration = float(data["format"].get("duration", 0))
    if not video or not duration:
        raise ValueError(f"{source.name} 没有可用视频流")
    return dict(seconds=round(duration, 3), width=video["width"], height=video["height"],
                audio=audio["codec_name"] if audio else None, sha256=digest(source))


def frame_hash(im):
    """Difference hash for spotting reposts. Ignore flat frames such as fade-ins."""
    pixels = im.convert("L").resize((9, 8), Image.Resampling.LANCZOS).tobytes()
    if max(pixels) - min(pixels) < 25:
        return None
    bits = [pixels[i] > pixels[i + 1] for i in range(72) if i % 9 != 8]
    return f"{sum(int(b) << i for i, b in enumerate(bits)):016x}"


def similar(a, b):
    """Advisory only. A shared game demo at the end is not a duplicate story."""
    distances = [(int(x, 16) ^ int(y, 16)).bit_count()
                 for x, y in zip(a, b) if x and y]
    return len(distances) >= 3 and sum(d <= 7 for d in distances) >= .75 * len(distances)


def grid(entries, target, columns, cell):
    w, h = cell
    canvas = Image.new("RGB", (w * columns, (h + 26) * ((len(entries) + columns - 1) // columns)), "#12171b")
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("msyh.ttc", 15)
    except OSError:
        font = ImageFont.load_default(size=15)
    for i, (path, label) in enumerate(entries):
        x, y = i % columns * w, i // columns * (h + 26)
        if path and path.exists():
            with Image.open(path) as im:
                thumb = ImageOps.contain(im.convert("RGB"), (w - 3, h - 3))
                canvas.paste(thumb, (x + (w - thumb.width) // 2, y + (h - thumb.height) // 2))
        draw.text((x + 5, y + h), label, fill="#f8ffff", font=font)
    canvas.save(target, quality=90)


def storyboard(source, target, *, audio=True):
    """Take 1s samples near the opening, then 3s through the rest of the ad."""
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        args = ["ffmpeg", "-v", "error", "-xerror", "-i", str(source), "-map", "0:v:0",
                "-vf", r"setpts=PTS-STARTPTS,select=gte(t+0.0001\,if(lt(selected_n\,6)\,selected_n\,6+3*(selected_n-6))),scale=320:320:force_original_aspect_ratio=decrease",
                "-fps_mode", "passthrough", "-q:v", "3", str(Path(tmp) / "%05d.jpg")]
        if audio:
            args += ["-map", "0:a:0", "-vn", "-f", "null", "-"]
        result = subprocess.run(args, capture_output=True)
        frames = sorted(Path(tmp).glob("*.jpg"))
        if result.returncode or not frames:
            raise ValueError(f"解码失败 {source.name} {result.stderr.decode(errors='replace')[-200:]}")
        cells = [(f, f"{i if i < 6 else 6 + 3 * (i - 6)}s") for i, f in enumerate(frames)]
        grid(cells, target, 6, (248, 208))
        hashes = []
        for frame in frames[:12]:
            with Image.open(frame) as im:
                hashes.append(frame_hash(im))
        return hashes
