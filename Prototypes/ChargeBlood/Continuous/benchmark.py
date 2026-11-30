"""Rebuild one or more isolated treatments. The production mod is never loaded."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import subprocess
import sys


SOURCE=Path(__file__).resolve().parent
ROOT=Path("build/ChargeBloodContinuous")
SCENES={"flat-blood":("flat","blood",400),"flat-water":("flat","water",400),
        "slope-blood":("slope","blood",400),"dry-blood":("dry","blood",400),
        "saturated-blood":("saturated","blood",400),"uneven-blood":("uneven","blood",100),
        "grass-blood":("grass","blood",400),"release-blood":("flat","blood",0),"release-water":("flat","water",0),
        "terrain-mixed":("uneven","blood",100)}


def command(script,args,log):
    with log.open("w") as file:
        subprocess.run([sys.executable,"-u",str(SOURCE/script),*map(str,args)],stdout=file,stderr=subprocess.STDOUT,check=True)


def finish(folder,render):
    command("film.py",[folder,"--mapped"] if folder.name=="terrain-mixed" else [folder],folder/"flow.log")
    if render:command("film_review.py",[folder],folder/"render.log")


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("scenes",nargs="+",choices=SCENES)
    ap.add_argument("--reuse-contacts",action="store_true");ap.add_argument("--no-movies",action="store_true")
    args=ap.parse_args();os.environ["OPENBLAS_NUM_THREADS"]="1"
    jobs=[]
    with ThreadPoolExecutor(2) as workers:
        for name in args.scenes:
            surface,fluid,age=SCENES[name];folder=ROOT/"SurfaceFilm"/name;folder.mkdir(parents=True,exist_ok=True)
            if not args.reuse_contacts or not (folder/"contacts.npz").exists():
                command("impact.py",[surface,fluid,"--age",age,"--out",folder],folder/"impact.log")
            jobs.append(workers.submit(finish,folder,not args.no_movies))
        for job in jobs:job.result()
