"""Live API verification using short-lived repository GITHUB_TOKEN. Plan-only, never video."""
import io,json,os,time,urllib.request,urllib.error,zipfile
from pathlib import Path
ROOT='https://api.github.com/repos/'+os.environ['GITHUB_REPOSITORY']
token=os.environ['GH_TOKEN'];jid='probe-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
def request(path,body=None):
    q=urllib.request.Request(ROOT+path,data=json.dumps(body,ensure_ascii=False).encode() if body is not None else None,
        headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','Content-Type':'application/json',
                 'X-GitHub-Api-Version':'2022-11-28'},method='POST' if body is not None else 'GET')
    with urllib.request.urlopen(q,timeout=30) as r:
        data=r.read();return r.status,json.loads(data) if data else {}
wf='/actions/workflows/studio-mobile-v2.yml'
body={'ref':'main','inputs':{'job_id':jid,'mode':'plan-only','script':'शीर्षक: मोबाइल परीक्षण\nवाचन: चालू\nवाचक-आवाज़: पुरुष\nस्थान: बगीचा\nपात्र: तारा\nवाचक [रहस्य]: तारा ने आहट सुनी।\nतारा [दयालु]: कौन है?\nवाचक: वह रुक गई।\nस्थान: कमरा\nपात्र: तारा\nवाचक: तारा घर आई।','width':'360','samples':'1'}}
# Workflow registration may take a few seconds after first push. Only retry GET, never POST.
for j in range(12):
    try:request(wf);break
    except urllib.error.HTTPError as e:
        if e.code!=404 or j==11:raise
        time.sleep(5)
status,result=request(wf+'/dispatches',body);assert status in (200,204)
print('Dispatch accepted',status,'job',jid,flush=True)
rid=result.get('workflow_run_id')
for _ in range(45):
    if not rid:
        _,lst=request(wf+'/runs?event=workflow_dispatch&branch=main&per_page=30')
        hit=next((x for x in lst.get('workflow_runs',[]) if x.get('display_title')=='LWC mobile '+jid),None)
        if hit:rid=hit['id']
    if rid:
        _,run=request('/actions/runs/'+str(rid));print('Run',rid,run['status'],run.get('conclusion'),flush=True)
        if run['status']=='completed':
            assert run['conclusion']=='success',run['conclusion'];break
    time.sleep(10)
else:raise RuntimeError('Dispatched job did not complete in probe window')
_,art=request('/actions/runs/'+str(rid)+'/artifacts?per_page=100')
items=[{'id':a['id'],'name':a['name'],'size':a['size_in_bytes'],'expired':a['expired']} for a in art.get('artifacts',[])]
assert any(a['name']=='lwc-mobile-'+jid and not a['expired'] and a['size']>0 for a in items),items
artifact=next(a for a in items if a['name']=='lwc-mobile-'+jid)
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
opener=urllib.request.build_opener(NoRedirect)
req=urllib.request.Request(ROOT+'/actions/artifacts/'+str(artifact['id'])+'/zip',
    headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json'})
try:
    with opener.open(req,timeout=30) as res: blob=res.read()
except urllib.error.HTTPError as e:
    if e.code not in (301,302,303,307,308):raise
    dest=e.headers['Location']
    if not dest.startswith('https://'):raise ValueError('Unsafe artifact redirect')
    with urllib.request.urlopen(dest,timeout=60) as res:blob=res.read()
with zipfile.ZipFile(io.BytesIO(blob)) as archive:
    q=json.loads(archive.read(next(n for n in archive.namelist() if n.endswith('plan-QA.json'))))
    assert not any(n.lower().endswith(('.mp4','.wav','.mp3','.webm')) for n in archive.namelist())
roles=[[x['role'] for x in s['speech_plan']] for s in q['scenes']]
assert q['engine']=='V9' and q['google_cast']['__narrator__']=='Charon' and q['google_cast']['tara']=='Kore' and q['status']=='PASS' and q['narrator']['gender']=='male' and roles==[['narrator','character','narrator'],['narrator']],q
Path('mobile-probe-output').mkdir(exist_ok=True)
Path('mobile-probe-output/live-dispatch-QA.json').write_text(json.dumps({'status':'PASS','dispatch_http_status':status,'job_id':jid,'run_id':rid,
    'mode':'plan-only','conclusion':'success','artifact_list':items,'token':'short-lived repository workflow token; never exported','video_rendered':False,'verified_engine':q['engine'],'verified_speech_roles':roles},indent=2))
print('Live dispatch, run lookup, status, artifact listing: PASS (plan-only)',flush=True)
