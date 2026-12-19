#!/usr/bin/env python3
"""Experimental Svara audition: explicit emotion labels and two native Hindi voices.
Protocol follows the public Svara model card and SNAC frame layout (Apache-2.0 / MIT).
Uses a community GGUF quantization to fit the public CPU runner, not a hosted API.
"""
import json, os, sys, time, argparse
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "voice-lab"))
from quality import wav_save, wav_read, master, invoke

MODEL = "kenpath/svara-tts-v1"
GGUF = "prasanacodes/svara-tts-v1-Q4_K_M-GGUF"
FILE = "svara-tts-v1-q4_k_m.gguf"
STYLE = {"joy":"happy", "grief":"sad", "fear":"fear", "reassurance":"chat"}
START, END, HEAD, STOP, AUDIO = 128259, 128260, 128257, 128258, 128266

def decode_frames(tokens):
    """Enforce seven valid codebook IDs per frame; never decode corrupt indices."""
    if HEAD in tokens:
        tokens = tokens[len(tokens) - 1 - tokens[::-1].index(HEAD) + 1:]
    if STOP in tokens:
        tokens = tokens[:tokens.index(STOP)]
    remainder = len(tokens) % 7
    frames = np.asarray(tokens[:len(tokens)-remainder], dtype=np.int64).reshape(-1, 7)
    if len(frames) < 10:
        raise ValueError("Too few complete audio frames")
    values = frames - (AUDIO + 4096 * np.arange(7))
    if (values < 0).any() or (values >= 4096).any():
        raise ValueError("Invalid audio code; retry instead of masking errors")
    return [values[:,0], values[:,[1,4]].reshape(-1), values[:,[2,3,5,6]].reshape(-1)]

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', required=True, type=Path)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    import torch
    from huggingface_hub import hf_hub_download, HfApi
    from llama_cpp import Llama
    from transformers import AutoTokenizer
    from snac import SNAC
    n = max(1,min(4,os.cpu_count() or 1))
    torch.set_num_threads(n)
    torch.set_num_interop_threads(1)
    api = HfApi()
    q_rev = api.model_info(GGUF).sha
    m_rev = api.model_info(MODEL).sha
    s_rev = api.model_info("hubertsiuzdak/snac_24khz").sha
    print("Model revisions:", q_rev, m_rev, s_rev, flush=True)
    path = hf_hub_download(GGUF, FILE, revision=q_rev)
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=m_rev)
    llm = Llama(model_path=path,n_ctx=3072,n_threads=n,n_threads_batch=n,verbose=False)
    snac = SNAC.from_pretrained("hubertsiuzdak/snac_24khz").cpu().eval()
    cfg = json.loads((ROOT/"voice-lab"/"audition.json").read_text(encoding="utf-8"))
    reports, audio = [], []
    for clip in cfg["clips"]:
        tick=time.monotonic()
        gender="Female" if clip["role"]=="meera" else "Male"
        tag=STYLE[clip["emotion"]]
        prompt=f"Hindi ({gender}): {clip['text']} <{tag}>"
        ids = [START]+tokenizer(prompt).input_ids+[128009,END]
        print("Generating", clip["id"], "style=",tag,flush=True)
        for attempt in range(2):
            llm.set_seed(clip["seed"]+attempt)
            tokens=[]
            try:
                for token in llm.generate(ids,reset=True,temp=0.7 if attempt==0 else 0.5,top_p=0.8,repeat_penalty=1.1):
                    tokens.append(token)
                    if token==STOP or len(tokens)>=1560:
                        break
                if STOP not in tokens:
                    raise ValueError("Model did not reach speech terminator")
                layers=decode_frames(tokens)
                with torch.inference_mode():
                    y=snac.decode([torch.tensor(x.copy()).view(1,-1) for x in layers]).detach().squeeze().cpu().numpy()
                if y.size<12000 or not np.isfinite(y).all():
                    raise ValueError("Decoded sample invalid")
                break
            except ValueError as e:
                print("Rejected candidate:",e,flush=True)
                if attempt==1: raise
        raw=a.output/(clip["id"]+"-raw.wav")
        dst=a.output/(clip["id"]+".wav")
        wav_save(raw,y,24000)
        report=master(raw,dst)
        report.update(id=clip["id"],role=clip["role"],requested_emotion=clip["emotion"],text=clip["text"],director_note=clip["director_note"],backend="svara-q4",model=MODEL,control={"speaker":f"Hindi ({gender})","style":tag,"quantized":GGUF,"q_revision":q_rev,"model_revision":m_rev,"decoder_revision":s_rev,"attempt":attempt+1},synthesis_s=round(time.monotonic()-tick,2))
        reports.append(report)
        print(json.dumps(report,ensure_ascii=False),flush=True)
        xx,sr=wav_read(dst)
        assert sr==24000
        audio.extend([xx,np.zeros(14400,dtype=np.float32)])
    wav_save(a.output/"audition.wav",np.concatenate(audio),24000)
    invoke(["ffmpeg","-y","-loglevel","error","-i",a.output/"audition.wav","-c:a","libmp3lame","-b:a","128k",a.output/"audition.mp3"])
    passed=all(x["technical_pass"] for x in reports)
    (a.output/"technical-QA.json").write_text(json.dumps({"backend":"svara-q4","model":MODEL,"clips":reports,"technical_QA":"PASS" if passed else "FAIL","human_listening_required":True,"emotion_quality_certified":False},ensure_ascii=False,indent=2)+"\n")
    if not passed: raise SystemExit(1)

if __name__=="__main__": main()
