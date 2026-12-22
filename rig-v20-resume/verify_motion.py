"""Finish and verify a silent native-resolution motion QA render.

Run the original V19 rig with --mode motion-qa first; then this script
applies the selected spatial denoiser if needed and verifies actual frames.
"""
import argparse,hashlib,json,subprocess
from pathlib import Path
from fractions import Fraction
from PIL import Image
from render import denoise_png_sequence

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--frames",required=True,type=Path)
    p.add_argument("--fps",type=int,choices=(24,30,60),required=True)
    args=p.parse_args()
    directory=args.frames.resolve()
    files=sorted(directory.glob("[0-9][0-9][0-9][0-9][0-9].png"))
    trace=json.loads((directory/"trace.json").read_text())
    if not files or len(files)!=len(trace):
        raise ValueError("Incomplete motion QA render")
    for i,(row,path) in enumerate(zip(trace,files)):
        if row["frame"]!=i or path.name!=f"{i:05d}.png" or abs(row["t"]-i/args.fps)>1e-5:
            raise ValueError("Motion frame timestamps differ from requested clock")
    if len({r["action"] for r in trace})!=1:
        raise ValueError("Expected one silent motion QA action")
    meta_file=directory/"quality-render.json"
    meta=json.loads(meta_file.read_text())
    method=meta["method"]
    if method=="ffmpeg-nlmeans-required":
        denoise_png_sequence(files)
        method=meta["method"]="ffmpeg-spatial-nlmeans"
        meta_file.write_text(json.dumps(meta,indent=2))
    dimensions=set()
    hashes=set()
    for path in files:
        with Image.open(path) as image:
            dimensions.add(image.size)
            hashes.add(hashlib.sha256(image.convert("RGB").tobytes()).hexdigest())
    if len(dimensions)!=1 or len(hashes)!=len(files):
        raise ValueError("Inconsistent dimensions or duplicate motion frames")
    width,height=next(iter(dimensions))
    target=directory/"Native-Motion-QA.mp4"
    subprocess.run(["ffmpeg","-y","-v","error","-framerate",str(args.fps),
        "-i",str(directory/"%05d.png"),"-c:v","libx264","-crf","18",
        "-preset","fast","-pix_fmt","yuv420p","-movflags","+faststart",str(target)],check=True)
    subprocess.run(["ffmpeg","-v","error","-i",str(target),"-f","null","-"],check=True)
    result=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(target)]))
    stream=next(s for s in result["streams"] if s["codec_type"]=="video")
    assert Fraction(stream["avg_frame_rate"])==args.fps
    assert int(stream["nb_frames"])==len(files)
    assert (stream["width"],stream["height"])==(width,height)
    report={"native_fps":args.fps,"width":width,"height":height,"frame_count":len(files),
            "unique_rendered_frames":len(hashes),"duration_seconds":float(stream["duration"]),
            "cycles_samples":meta["samples"],"denoising_method":method,"decode_ok":True,
            "silent_motion_only":True,"art_v21":meta.get("art_v21",False),"cinema_v22":meta.get("cinema_v22",False),"action":trace[0]["action"]}
    (directory/"motion-qa.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))

if __name__=="__main__":main()
