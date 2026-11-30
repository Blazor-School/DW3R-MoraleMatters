"""Assemble matched, in-engine Charge prototype captures."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from imageio_ffmpeg import count_frames_and_secs, write_frames

sandbox = Path(sys.argv[1])
first_frame = int(sys.argv[2]) if len(sys.argv) > 2 else 0
shots = sandbox / "User/Saved/Screenshots/Windows"
review = sandbox / "Review"
review.mkdir(exist_ok=True)
font = Path("C:/Windows/Fonts/segoeui.ttf")
heading = ImageFont.truetype(str(font), 31)
label = ImageFont.truetype(str(font), 21)
ages = (40, 70, 105, 147, 193, 260)
background = "#16191b"
text = "#f9f2eb"
crop = (344, 281, 1640, 820)

def read(index):
    with Image.open(shots / f"ScreenShot{first_frame + index:05}.png") as source:
        if source.size != (1920, 1080):
            raise ValueError(f"Expected a 1920×1080 capture, received {source.size}")
        return source.convert("RGB")

def comparisons(filename, start, close=False):
    width, padding = 680, 10
    height = 280 if close else 382
    canvas = Image.new("RGB", (2*width+3*padding, 88+len(ages)*(height+32)), background)
    draw = ImageDraw.Draw(canvas)
    draw.text((padding, 9), "Charge liquid · " + ("close-up" if close else "gameplay distance"), text, heading)
    for col, title in enumerate(("Previous", "Revised")):
        draw.text((padding+col*(width+padding), 52), title, text, label)
    for row, age in enumerate(ages):
        y=83+row*(height+32)
        draw.text((padding,y), f"{age} ms", text, label)
        for col in range(2):
            frame=read(start+2*row+col)
            if close:
                frame=frame.crop(crop)
            canvas.paste(frame.resize((width,height),Image.Resampling.LANCZOS), (padding+col*(width+padding),y+26))
    canvas.save(review / filename)

comparisons("Gameplay distance comparison.png",0)
comparisons("Close-up comparison.png",12,True)

controls=Image.new("RGB",(1268,646),background)
draw=ImageDraw.Draw(controls)
draw.text((12,9),"Diamond pattern controls · 70 ms",text,heading)
for i,(index,title) in enumerate(((14,"Baseline"),(24,"Different triangle diagonals"),(25,"Periodic waves reduced"),(15,"Revised"))):
    x,y=12+(i%2)*630,60+(i//2)*286
    draw.text((x,y),title,text,label)
    controls.paste(read(index).crop(crop).resize((616,256),Image.Resampling.LANCZOS),(x,y+25))
controls.save(review / "Diamond pattern controls.png")
read(17).save(review / "Revised 105 ms in-engine.png")
read(21).save(review / "Revised 193 ms in-engine.png")

def movie(filename, fps, speed):
    path=review/filename
    stream=write_frames(str(path),(1296,618),fps=fps,codec="libx264",pix_fmt_in="rgb24",
                        pix_fmt_out="yuv420p",macro_block_size=2,output_params=["-crf","16","-movflags","+faststart"])
    stream.send(None)
    try:
        frames=[]
        for index in range(43):
            frame=Image.new("RGB",(1296,618),background)
            frame.paste(read(26+index).crop(crop),(0,44))
            draw=ImageDraw.Draw(frame)
            draw.text((12,3),"DW3R Charge prototype · fixed camera",text,heading)
            draw.text((12,590),f"{index*1000/60:05.1f} ms · {speed} · stepped in-engine samples",text,label)
            frames.append(frame.tobytes())
        for _ in range(2):
            for frame in frames:
                stream.send(frame)
            for _ in range(round(fps*0.3)):
                stream.send(frames[-1])
    finally:
        stream.close()
    print(path.name,count_frames_and_secs(str(path)))

movie("Fixed camera quarter speed.mp4",15,"0.25×")
movie("Fixed camera normal time.mp4",60,"1×")
