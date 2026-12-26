"""Decode all frames and verify exact duration, dimensions, audio and motion."""
import argparse,json,subprocess,math,array
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument("video");p.add_argument("--plan",required=True);p.add_argument("--fps",type=int,required=True);p.add_argument("--format",choices=["portrait","landscape"],default="portrait");p.add_argument("--report",required=True);a=p.parse_args()
def run(*x):return subprocess.check_output(x)
meta=json.loads(run("ffprobe","-v","error","-count_frames","-show_streams","-show_format","-of","json",a.video));v=next(x for x in meta["streams"] if x["codec_type"]=="video");audio=next(x for x in meta["streams"] if x["codec_type"]=="audio")
dur=sum(s["seconds"] for s in json.loads(Path(a.plan).read_text())["shots"]);n=dur*a.fps
raw=run("ffmpeg","-v","error","-i",a.video,"-map","0:v:0","-vf","scale=48:48,format=gray","-f","rawvideo","-");frames=[raw[i:i+2304] for i in range(0,len(raw),2304)];changes=sum(x!=y for x,y in zip(frames,frames[1:]))
sound=array.array('h');sound.frombytes(run("ffmpeg","-v","error","-i",a.video,"-map","0:a:0","-ar","16000","-ac","1","-f","s16le","-"))
rms=math.sqrt(sum(x*x for x in sound)/max(1,len(sound)))/32768
aspect=v["width"]/v["height"];want=9/16 if a.format=="portrait" else 16/9
checks={"mpeg":v["codec_name"]=="h264" and audio["codec_name"]=="aac","duration":abs(float(meta["format"]["duration"])-dur)<.15,"frames":len(frames)==n==int(v["nb_read_frames"]),"aspect":abs(aspect-want)<.012,"movement":changes>=.85*max(1,n-1),"audio":rms>.002 and abs(len(sound)/16000-dur)<.15}
report={"status":"PASS" if all(checks.values()) else "FAIL","duration":dur,"fps":a.fps,"resolution":[v["width"],v["height"]],"decoded_frames":len(frames),"changed_pairs":changes,"audio_rms":round(rms,5),"checks":checks}
Path(a.report).write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2));raise SystemExit(not all(checks.values()))
