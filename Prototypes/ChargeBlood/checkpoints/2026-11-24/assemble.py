"""Assemble the actual DW3R Charge preview frames for visual review."""
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from imageio_ffmpeg import count_frames_and_secs, write_frames

sandbox = Path(sys.argv[1])
first_frame = int(sys.argv[2]) if len(sys.argv) > 2 else 0
shots = sandbox / "User/Saved/Screenshots/Windows"
out = sandbox / "Review"
out.mkdir(exist_ok=True)
font = Path("C:/Windows/Fonts/segoeui.ttf")
header = ImageFont.truetype(str(font), 30)
label = ImageFont.truetype(str(font), 20)
crop = (515, 290, 1545, 760)
ages = (41, 68, 105, 147, 193, 261, 382)
phase = ("Initial burst", "Sheet expands", "Perforations spread", "Rims narrow", "Filaments separate", "Droplets take over", "Late fall")

def read(i):
    with Image.open(shots / f"ScreenShot{first_frame+i:05}.png") as source:
        return source.convert("RGB")

sheet = Image.new("RGB", (1570, 638), "#141617")
draw = ImageDraw.Draw(sheet)
draw.text((12, 12), "Charge spray  /  sheet, tearing and fall", font=header, fill="#faf3ec")
for i in range(6):
    x, y = 10 + (i % 3) * 520, 62 + (i // 3) * 282
    draw.text((x, y), f"{ages[i]:>3} ms   {phase[i]}", font=label, fill="#faf3ec")
    sheet.paste(read(i).crop(crop).resize((515, 235), Image.Resampling.LANCZOS), (x, y + 32))
sheet.save(out / "Charge sheet progression.png")
shutil.copyfile(shots / f"ScreenShot{first_frame+2:05}.png", out / "Charge 105 ms.png")
shutil.copyfile(shots / f"ScreenShot{first_frame+4:05}.png", out / "Charge 193 ms.png")

def video(filename, rate, sampled):
    item = out / filename
    pipe = write_frames(str(item), (1040, 566), fps=rate, codec="libx264", pix_fmt_out="yuv420p",
                        macro_block_size=2, output_params=["-crf", "15", "-movflags", "+faststart"])
    pipe.send(None)
    try:
        frames = []
        for i in range(31):
            frame = Image.new("RGB", (1040, 566), "#141617")
            draw = ImageDraw.Draw(frame)
            draw.text((10, 5), "DW3R / Charge liquid-sheet prototype", font=header, fill="#faf3ec")
            draw.text((10, 529), f"{(i+1)*1000/60:05.1f} ms   ·   {sampled}", font=label, fill="#faf3ec")
            frame.paste(read(i+7).crop(crop), (5, 48))
            frames.append(frame.tobytes())
        for _ in range(3):
            for frame in frames:
                pipe.send(frame)
            for _ in range(round(rate * 0.22)):
                pipe.send(frames[-1])
    finally:
        pipe.close()
    print(item.name, count_frames_and_secs(str(item)))

video("Charge quarter-speed.mp4", 15, "0.25× preview · stepped in-engine samples")
video("Charge normal time.mp4", 60, "1× preview · stepped in-engine samples")
