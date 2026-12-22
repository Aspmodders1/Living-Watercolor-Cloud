"""Optional V20 resume renderer. Retains V19 geometry, speech and renderer."""
import argparse,hashlib,json,sys,subprocess,wave
from fractions import Fraction
from pathlib import Path
import numpy as np
from PIL import Image
from edit_clock import compile_plan,normalized_plan,render_audio,report,paper_transition,pigment_transition,RATE
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/"rig-v19"))
from speech import Speech

def denoise_png_sequence(paths):
    """Spatial-only FFmpeg NLMeans; never resamples time or modifies audio."""
    if not paths:return
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(prefix="nlmeans-",dir=paths[0].parent) as tmp:
        # The caller passes every PNG in one directory, in filename order.
        subprocess.run(["ffmpeg","-y","-v","error","-filter_threads","4","-threads","4",
            "-pattern_type","glob","-i",str(paths[0].parent/"*.png"),
            "-vf","nlmeans=s=5:p=5:r=11","-pix_fmt","rgb24","-start_number","0",
            str(Path(tmp)/"%05d.png")],check=True)
        results=sorted(Path(tmp).glob("*.png"))
        if len(results)!=len(paths):raise RuntimeError("Denoising altered frame count")
        for source,dest in zip(results,paths):source.replace(dest)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--plan",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--fps",type=int,choices=(24,30,60),default=30)
    p.add_argument("--width",type=int,default=270)
    p.add_argument("--height",type=int,default=480)
    p.add_argument("--samples",type=int,default=16)
    p.add_argument("--art-v21",action="store_true",help="Opt in to the original V21 art pass")
    p.add_argument("--cinema-v22",action="store_true",help="Opt in to the V22 character/camera pass")
    p.add_argument("--raw",action="store_true",help="Disable stable-seed denoising for technical comparison")
    p.add_argument("--audio-only",action="store_true",help="Run real cached-cue audio QA but do not render video")
    args=p.parse_args()
    args.art_v21=args.art_v21 or args.cinema_v22
    out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    speech=Speech()
    plan=json.loads(args.plan.read_text())
    shots=compile_plan(plan,args.fps,speech.samples)
    normalized=out/"normalized-plan.json"
    normalized.write_text(json.dumps(normalized_plan(plan,shots,args.fps),indent=2))
    pcm=render_audio(shots,args.fps,speech.pcm)
    qa=report(shots,args.fps,speech.pcm,pcm)
    with wave.open(str(out/"audio.wav"),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE);w.writeframes(pcm.tobytes())
    qa["video_rendered"]=False
    (out/"qa.json").write_text(json.dumps(qa,indent=2))
    if args.audio_only:
        print(json.dumps(qa,indent=2));return
    frames=out/"frames";frames.mkdir(exist_ok=False)
    subprocess.run(["blender","-b","-t","4","--python-exit-code","1","--python",str(ROOT/"rig-v19/demo.py"),
                    "--","--out",str(frames),"--mode","full","--width",str(args.width),"--height",str(args.height),
                    "--fps",str(args.fps),"--samples",str(args.samples),"--plan",str(normalized)]+([] if args.raw else ["--quality"])+(["--art-v21"] if args.art_v21 else [])+(["--cinema-v22"] if args.cinema_v22 else []),check=True)
    trace=json.loads((frames/"trace.json").read_text())
    assert len(trace)==qa["frames"]
    raw_timing=json.loads((frames/"audio-timing.json").read_text())
    assert round(raw_timing["speech_start_s"]*RATE)==qa["cue_start_sample"]
    assert raw_timing["speech_samples"]==speech.samples
    assert raw_timing["render_frames"]==qa["frames"]
    for s in shots:
        segment=trace[s.first_frame:s.first_frame+s.frames]
        assert all(x["frame"]==s.first_frame+i and x["action"]==s.action and abs(x["t"]-i/args.fps)<=1e-5 for i,x in enumerate(segment))
    qa["render_clock_matches_audio"]=True
    qa["native_frame_times_verified"]=True
    qa["auxiliary_outgoing_frames"]=len(list((frames/"transition-out").glob("*.png")))
    assert qa["auxiliary_outgoing_frames"]==sum(s.transition_frames-1 for s in shots if s.transition=="pigment-dissolve")
    assert sorted(x.name for x in frames.glob("*.png"))==[f"{n:05d}.png" for n in range(qa["frames"])]
    method=json.loads((frames/"quality-render.json").read_text())["method"]
    if method=="ffmpeg-nlmeans-required":
        denoise_png_sequence(sorted(frames.glob("*.png")))
        denoise_png_sequence(sorted((frames/"transition-out").glob("*.png")))
        method="ffmpeg-spatial-nlmeans"
    for s in shots:
        if not s.transition_frames:continue
        with Image.open(frames/f"{s.first_frame-1:05d}.png") as im:previous=np.asarray(im.convert("RGB"))
        for i in range(s.transition_frames):
            path=frames/f"{s.first_frame+i:05d}.png"
            with Image.open(path) as im:current=np.asarray(im.convert("RGB"))
            if s.transition=="pigment-dissolve":
                outgoing=frames/"transition-out"/f"{s.first_frame+i:05d}.png"
                if i<s.transition_frames-1:
                    with Image.open(outgoing) as im:old=np.asarray(im.convert("RGB"))
                else:old=previous
                result=pigment_transition(old,current,i,s.transition_frames)
            else:result=paper_transition(previous,current,i,s.transition_frames)
            Image.fromarray(result).save(path)
    qa["unique_rendered_pngs"]=len({hashlib.sha256(p.read_bytes()).hexdigest() for p in frames.glob("*.png")})
    target=out/"V20-Resume-QA.mp4"
    subprocess.run(["ffmpeg","-y","-v","error","-framerate",str(args.fps),"-i",str(frames/"%05d.png"),
                    "-i",str(out/"audio.wav"),"-c:v","libx264","-crf","18","-preset","fast","-pix_fmt","yuv420p","-c:a","aac",
                    "-movflags","+faststart",str(target)],check=True)
    subprocess.run(["ffmpeg","-v","error","-i",str(target),"-f","null","-"],check=True)
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(target)]))
    v=next(s for s in probe["streams"] if s["codec_type"]=="video")
    a=next(s for s in probe["streams"] if s["codec_type"]=="audio")
    assert int(v["nb_frames"])==qa["frames"]
    assert Fraction(v["avg_frame_rate"])==args.fps
    assert (v["width"],v["height"])==(args.width,args.height)
    assert abs(float(v["duration"])-float(a["duration"]))<=1/args.fps
    qa.update(video_rendered=True,art_v21=args.art_v21,cinema_v22=args.cinema_v22,denoising=method!="raw",denoising_method=method,cycles_samples=args.samples,width=args.width,height=args.height,encoded_fps=v["avg_frame_rate"],encoded_video_frames=int(v["nb_frames"]),encoded_duration_seconds=float(v["duration"]),
              encoded_audio_duration_seconds=float(a["duration"]),decode_ok=True)
    (out/"qa.json").write_text(json.dumps(qa,indent=2))
    print(json.dumps(qa,indent=2))

if __name__=="__main__":main()
