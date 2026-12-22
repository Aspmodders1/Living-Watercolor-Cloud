"""Optional V20 resume renderer. Retains V19 geometry, speech and renderer."""
import argparse,json,sys,subprocess,wave
from pathlib import Path
import numpy as np
from PIL import Image
from edit_clock import compile_plan,normalized_plan,render_audio,report,paper_transition,RATE
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/"rig-v19"))
from speech import Speech

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--plan",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--fps",type=int,choices=(24,30,60),default=30)
    p.add_argument("--width",type=int,default=270)
    p.add_argument("--height",type=int,default=480)
    p.add_argument("--samples",type=int,default=8)
    p.add_argument("--audio-only",action="store_true",help="Run real cached-cue audio QA but do not render video")
    args=p.parse_args()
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
                    "--fps",str(args.fps),"--samples",str(args.samples),"--plan",str(normalized)],check=True)
    trace=json.loads((frames/"trace.json").read_text())
    assert len(trace)==qa["frames"]
    raw_timing=json.loads((frames/"audio-timing.json").read_text())
    assert round(raw_timing["speech_start_s"]*RATE)==qa["cue_start_sample"]
    assert raw_timing["speech_samples"]==speech.samples
    assert raw_timing["render_frames"]==qa["frames"]
    for s in shots:
        segment=trace[s.first_frame:s.first_frame+s.frames]
        assert all(x["frame"]==s.first_frame+i and x["action"]==s.action for i,x in enumerate(segment))
    qa["render_clock_matches_audio"]=True
    assert sorted(x.name for x in frames.glob("*.png"))==[f"{n:05d}.png" for n in range(qa["frames"])]
    for s in shots:
        if not s.transition_frames:continue
        with Image.open(frames/f"{s.first_frame-1:05d}.png") as im:previous=np.asarray(im.convert("RGB"))
        for i in range(s.transition_frames):
            path=frames/f"{s.first_frame+i:05d}.png"
            with Image.open(path) as im:current=np.asarray(im.convert("RGB"))
            Image.fromarray(paper_transition(previous,current,i,s.transition_frames)).save(path)
    target=out/"V20-Resume-QA.mp4"
    subprocess.run(["ffmpeg","-y","-v","error","-framerate",str(args.fps),"-i",str(frames/"%05d.png"),
                    "-i",str(out/"audio.wav"),"-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",
                    "-movflags","+faststart",str(target)],check=True)
    subprocess.run(["ffmpeg","-v","error","-i",str(target),"-f","null","-"],check=True)
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(target)]))
    v=next(s for s in probe["streams"] if s["codec_type"]=="video")
    a=next(s for s in probe["streams"] if s["codec_type"]=="audio")
    assert int(v["nb_frames"])==qa["frames"]
    assert abs(float(v["duration"])-float(a["duration"]))<=1/args.fps
    qa.update(video_rendered=True,encoded_video_frames=int(v["nb_frames"]),encoded_duration_seconds=float(v["duration"]),
              encoded_audio_duration_seconds=float(a["duration"]),decode_ok=True)
    (out/"qa.json").write_text(json.dumps(qa,indent=2))
    print(json.dumps(qa,indent=2))

if __name__=="__main__":main()
