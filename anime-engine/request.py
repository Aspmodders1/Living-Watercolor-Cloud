"""Mobile request compilation. Public story only; no credentials in JSON."""
import argparse,json,re,os
from pathlib import Path
from plan import validate,gemini,MODES
def validate_request(r):
    if not isinstance(r,dict) or set(r)!={"version","request_id","story","mode","seconds","planner","format"}:raise ValueError("Unexpected request fields")
    if r["version"]!=1 or not isinstance(r["request_id"],str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",r["request_id"]):raise ValueError("Invalid request identity")
    if not isinstance(r["story"],str) or not 3<=len(r["story"].strip())<=2500:raise ValueError("Story must be 3–2500 characters")
    if r["mode"] not in MODES or type(r["seconds"]) is not int or not 6<=r["seconds"]<=60 or r["planner"] not in ("rules","gemini") or r["format"] not in ("portrait","landscape"):raise ValueError("Invalid mode, duration, planner or aspect")
    return r
def rules(story,mode,seconds):
    """Limited Hindi/English keyword mapper; no claim of full language understanding."""
    t=story.casefold();place="rooftop" if any(w in t for w in ("roof","छत","शहर","city")) else "ruins" if any(w in t for w in ("ruin","किला","खंडहर","castle","मंदिर")) else "forest"
    tags=[
        (("sad","cry","tear","रोता","रोती","रोने","रोया","उदास","दुख","आँसू","अकेल"),("sad","wait","close")),
        (("walk","चल","पहुँच","पहुंच","आया","आती"),("walk","wait","wide")),
        (("fight","attack","लड़","मार","हमला","strike"),("strike","dodge","medium")),
        (("run","भाग","दौड़","दौड","dash"),("dash","guard","wide")),
        (("jump","कूद","छलांग"),("jump","guard","wide")),
        (("block","बचाव","रोक","defend"),("block","guard","medium")),
        (("help","comfort","friend","मदद","दोस्त","सहारा","समझाया","हाथ"),("comfort","sad","medium")),
        (("happy","smile","hope","खुश","मुस्कुर","जीत","उम्मीद","माफ"),("hope","hope","close"))]
    hits=[]
    for words,beat in tags:
        positions=[t.find(w) for w in words if w in t]
        if positions:hits.append((min(positions),beat))
    beats=[b for _,b in sorted(hits,key=lambda x:x[0])]
    if not beats:beats=[("walk","sad","wide"),("reach","sad","medium"),("hope","hope","close")] if mode=="emotional" else [("guard","guard","wide"),("dash","dodge","medium"),("strike","dodge","medium"),("recover","guard","wide")]
    if len(beats)==1:beats=[("wait","guard" if mode=="action" else "wait","wide"),*beats,("recover","guard","medium") if mode=="action" else ("hope","hope","close")]
    n=max(2,min(seconds,max(len(beats),(seconds+4)//5)))
    shots=[]
    for i in range(n):
        h,q,c=beats[min(len(beats)-1,i*len(beats)//n)]
        shots.append(dict(seconds=seconds//n+(i<seconds%n),place=place,camera=c,hero=h,partner=q))
    first=story.strip().splitlines()[0].strip()[:70]
    return validate(dict(title=first,mode=mode,shots=shots))
def compile_request(r):
    r=validate_request(r)
    if r["planner"]=="gemini":
        try:return gemini(r["story"],r["mode"],r["seconds"]),"gemini"
        except Exception:
            # Never retry via another service or reveal secrets. A clearly labeled fallback.
            return rules(r["story"],r["mode"],r["seconds"]),"rules-fallback"
    return rules(r["story"],r["mode"],r["seconds"]),"rules"
def preview(p,seconds=6):
    left=seconds;shots=[]
    for s in p["shots"]:
        if left==0:break
        shot=dict(s);shot["seconds"]=min(left,s["seconds"]);shots.append(shot);left-=shot["seconds"]
    return validate(dict(p,shots=shots))
def main():
    a=argparse.ArgumentParser();a.add_argument("--request",required=True);a.add_argument("--out",required=True);a.add_argument("--preview",type=int,default=6);x=a.parse_args()
    r=validate_request(json.loads(Path(x.request).read_text()));p,source=compile_request(r);d=Path(x.out);d.mkdir(parents=True,exist_ok=True)
    (d/"plan.json").write_text(json.dumps(p,ensure_ascii=False,indent=2)+"\n")
    (d/"preview.json").write_text(json.dumps(preview(p,x.preview),ensure_ascii=False,indent=2)+"\n")
    (d/"request-report.json").write_text(json.dumps({"request_id":r["request_id"],"planner_requested":r["planner"],"planner_used":source,"duration_planned":r["seconds"],"preview_seconds":min(x.preview,r["seconds"]),"format":r["format"]},indent=2)+"\n")
    print("PLANNER_USED",source)
if __name__=="__main__":main()
