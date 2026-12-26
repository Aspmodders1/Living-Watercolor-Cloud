"""Generate procedural ambience/foley (no music, no AI) and mux the exact timeline."""
import argparse,json,math,random,subprocess,wave,array
from pathlib import Path
from plan import validate
def main():
    a=argparse.ArgumentParser();a.add_argument("--plan",required=True);a.add_argument("--frames",required=True);a.add_argument("--out",required=True);a.add_argument("--fps",type=int,required=True);z=a.parse_args()
    p=validate(json.loads(Path(z.plan).read_text()));duration=sum(s["seconds"] for s in p["shots"]);src=Path(z.frames);dest=Path(z.out);dest.parent.mkdir(parents=True,exist_ok=True)
    count=duration*z.fps
    if len(list(src.glob("*.png")))!=count or not all((src/f"{i:05d}.png").is_file() for i in range(1,count+1)): raise ValueError("Missing or stale frame sequence")
    rate=24000;rng=random.Random(73);v=0.;sound=array.array("h");events=[];start=0
    for s in p["shots"]:
        for role in ("hero","partner"):
            if s[role] in ("walk","dash","strike","dodge","run","jump","block","stumble"): events.append((start+s["seconds"]*(.57 if s[role]=="strike" else .5),s[role]))
        start+=s["seconds"]
    for i in range(duration*rate):
        t=i/rate;v=.97*v+.03*rng.uniform(-1,1);sample=v*.13
        for et,act in events:
            dt=t-et
            if 0<=dt<.32:
                sample+=rng.uniform(-1,1)*(.13 if act=="strike" else .065)*math.exp(-dt*13)*min(1,dt*75)
        sample*=min(1,t*15,(duration-t)*15);sound.append(int(max(-.7,min(.7,sample))*32767))
    wav=dest.with_suffix(".wav")
    with wave.open(str(wav),"wb") as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(rate);f.writeframes(sound.tobytes())
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-framerate",str(z.fps),"-i",str(src/"%05d.png"),"-i",str(wav),"-c:v","libx264","-pix_fmt","yuv420p","-crf","20","-c:a","aac","-b:a","96k","-movflags","+faststart","-shortest",str(dest)],check=True)
    wav.unlink()
if __name__=="__main__":main()
