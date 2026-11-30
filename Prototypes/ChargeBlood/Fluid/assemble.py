"""Assemble paired DW3R samples and the external material controls."""
import argparse
from pathlib import Path

from imageio_ffmpeg import count_frames_and_secs, write_frames
from PIL import Image, ImageDraw, ImageFont, ImageOps

AGES=(40,70,105,147,193,260)
BACKGROUND="#15181a"
TEXT="#f4ede8"
FONT="C:/Windows/Fonts/segoeui.ttf"
HEADING=ImageFont.truetype(FONT,31)
LABEL=ImageFont.truetype(FONT,20)
SMALL=ImageFont.truetype(FONT,16)


def read(path):
    with Image.open(path) as source:
        return source.convert("RGB")


def plate(path,title,rows,names,thumbnail):
    width,height=thumbnail
    padding=12
    canvas=Image.new("RGB",(width*2+3*padding,91+len(rows)*(height+34)),BACKGROUND)
    draw=ImageDraw.Draw(canvas)
    draw.text((padding,8),title,TEXT,HEADING)
    for col,name in enumerate(names):
        draw.text((padding+col*(width+padding),52),name,TEXT,LABEL)
    for row,(caption,first,second) in enumerate(rows):
        y=83+row*(height+34)
        draw.text((padding,y),caption,TEXT,SMALL)
        for col,frame in enumerate((first,second)):
            canvas.paste(ImageOps.contain(frame,thumbnail,Image.Resampling.LANCZOS),(padding+col*(width+padding),y+24))
    canvas.save(path)


def movie(path,shot,fps,speed):
    size=(1600,528)
    stream=write_frames(str(path),size,fps=fps,codec="libx264",pix_fmt_in="rgb24",pix_fmt_out="yuv420p",
                        macro_block_size=2,output_params=["-crf","16","-movflags","+faststart"])
    stream.send(None)
    try:
        frames=[]
        for i in range(25):
            canvas=Image.new("RGB",size,BACKGROUND)
            draw=ImageDraw.Draw(canvas)
            for col,name in enumerate(("Procedural checkpoint","Mantaflow FLIP")):
                x=12+col*794
                canvas.paste(ImageOps.contain(shot(32+2*i+col),(780,440),Image.Resampling.LANCZOS),(x,48))
                draw.text((x,10),name,TEXT,HEADING)
            draw.text((12,502),f"{i*1000/60:05.1f} ms  |  {speed}  |  Stepped samples captured in DW3R",TEXT,LABEL)
            frames.append(canvas.tobytes())
        for _ in range(3):
            for frame in frames:
                stream.send(frame)
            for _ in range(round(fps*.3)):
                stream.send(frames[-1])
    finally:
        stream.close()
    print(path.name,count_frames_and_secs(str(path)))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("live",type=Path)
    parser.add_argument("review",type=Path)
    parser.add_argument("--first",type=int,default=0)
    parser.add_argument("--external",type=Path)
    args=parser.parse_args()
    args.review.mkdir(parents=True,exist_ok=True)
    source=args.live/"User/Saved/Screenshots/Windows"

    def shot(i):
        return read(source/f"ScreenShot{args.first+i:05}.png")

    names=("Procedural checkpoint","Mantaflow FLIP")
    for name,start,ages in (("Gameplay distance",0,AGES),("Close-up",12,AGES),("Secondary angle",24,(105,147,193))):
        rows=[]
        for i,ms in enumerate(ages):
            sample={147:"  |  FLIP sampled at 145 ms",193:"  |  FLIP sampled at 195 ms"}.get(ms,"")
            rows.append((str(ms)+" ms"+sample,shot(start+2*i),shot(start+2*i+1)))
        plate(args.review/(name+".png"),"DW3R Charge prototype · "+name.lower(),rows,names,(768,432))
    detail=(410,205,1740,775)
    rows=[(f"{ms} ms",shot(12+2*i).crop(detail),shot(13+2*i).crop(detail))
          for i,ms in enumerate(AGES) if ms in (70,105,147)]
    plate(args.review/"Liquid detail.png","DW3R liquid detail",rows,names,(768,329))
    plate(args.review/"DW3R material control.png","DW3R finish controls",
          [("Same solved surface · 105 ms",shot(30),shot(31))],("Stock opaque baseline","Lighter, rougher stock variant"),(768,432))
    if args.external:
        rows=[(f"{ms} ms",read(args.external/f"{ms:03}-opaque.png"),read(args.external/f"{ms:03}-transmission.png"))
              for ms in (70,105,147)]
        plate(args.review/"Cycles material control.png","External Cycles material controls",rows,
              ("Opaque approximation","Transmission and volume absorption"),(768,432))
    movie(args.review/"Matched normal speed.mp4",shot,60,"1×")
    movie(args.review/"Matched quarter speed.mp4",shot,15,"0.25×")


if __name__=="__main__":
    main()
