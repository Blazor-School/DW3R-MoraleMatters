"""Assemble fixed-camera Charge comparison images and playback sequences."""
import argparse
from pathlib import Path

from imageio_ffmpeg import count_frames_and_secs, write_frames
from PIL import Image, ImageDraw, ImageFont, ImageOps

AGES=(40,70,105,130,160,195,260,350)
SIDE_AGES=(70,130,195)
LABELS=("Procedural checkpoint","FLIP checkpoint","Deflector FLIP")
PAD=10
BACK="#15181b"
INK="#f5efe9"
FONT="C:/Windows/Fonts/segoeui.ttf"
TITLE=ImageFont.truetype(FONT,29)
LABEL=ImageFont.truetype(FONT,21)
SMALL=ImageFont.truetype(FONT,17)


def read(path):
    with Image.open(path) as source:
        return source.convert("RGB")


def plate(output,title,labels,rows,size):
    width,height=size
    n=len(labels)
    image=Image.new("RGB",(width*n+PAD*(n+1),88+len(rows)*(height+29)),BACK)
    draw=ImageDraw.Draw(image)
    draw.text((PAD,8),title,INK,TITLE)
    for col,label in enumerate(labels):
        draw.text((PAD+col*(width+PAD),49),label,INK,LABEL)
    for row,(age,frames) in enumerate(rows):
        y=81+row*(height+29)
        draw.text((PAD,y),f"{age} ms",INK,SMALL)
        for col,frame in enumerate(frames):
            image.paste(ImageOps.contain(frame,size,Image.Resampling.LANCZOS),(PAD+col*(width+PAD),y+24))
    image.save(output)


def replay(output,shot,fps):
    size=(1728,402)
    encoder=write_frames(str(output),size,fps=fps,codec="libx264",pix_fmt_in="rgb24",pix_fmt_out="yuv420p",
                         macro_block_size=2,output_params=["-crf","16","-movflags","+faststart"])
    encoder.send(None)
    try:
        frames=[]
        for step in range(22):
            image=Image.new("RGB",size,BACK)
            draw=ImageDraw.Draw(image)
            for column,label in enumerate(LABELS):
                x=PAD+column*572
                draw.text((x,8),label,INK,LABEL)
                image.paste(ImageOps.contain(shot(57+3*step+column),(560,316),Image.Resampling.LANCZOS),(x,39))
            speed="1×" if fps==60 else "0.25×"
            draw.text((PAD,370),f"{step/60*1000:05.1f} ms · {speed} · Stepped DW3R samples",INK,LABEL)
            frames.append(image.tobytes())
        for _ in range(3):
            for frame in frames:
                encoder.send(frame)
            for _ in range(round(fps*.25)):
                encoder.send(frames[-1])
    finally:
        encoder.close()
    print(output.name,count_frames_and_secs(str(output)))


def in_game(args):
    shots=args.live/"User/Saved/Screenshots/Windows"

    def shot(index):
        return read(shots/f"ScreenShot{args.first+index:05}.png")

    for label,start,ages in (("Gameplay distance",0,AGES),("Close-up",24,AGES),("Secondary angle",48,SIDE_AGES)):
        rows=[(age,[shot(start+3*i+c) for c in range(3)]) for i,age in enumerate(ages)]
        plate(args.output/f"{label}.png",f"Charge Attack in DW3R · {label.lower()}",LABELS,rows,(550,310))
    replay(args.output/"Normal speed.mp4",shot,60)
    replay(args.output/"Quarter speed.mp4",shot,15)


def diagnostic(args):
    path=args.images
    labels=args.labels
    rows=[(age,[read(path/f"{age:03}-{label}.png") for label in labels]) for age in args.ages]
    plate(args.output/(args.name+".png"),args.title,labels,rows,(480,271))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    subs=p.add_subparsers(dest="command",required=True)
    game=subs.add_parser("game")
    game.add_argument("live",type=Path)
    game.add_argument("--first",type=int,default=0)
    studio=subs.add_parser("diagnostic")
    studio.add_argument("images",type=Path)
    studio.add_argument("labels",nargs="+")
    studio.add_argument("--name",default="Same-state reconstruction")
    studio.add_argument("--title",default="Mantaflow · same-state particle and surface views")
    studio.add_argument("--ages",nargs="+",type=int,default=[40,70,105,145,195,260,350])
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    (in_game if args.command=="game" else diagnostic)(args)
