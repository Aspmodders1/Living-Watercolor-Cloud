"""CI-only bootstrap for a fresh loopback OmniRoute + local Ollama.
No upstream account or external API token is ever supplied."""
import http.cookiejar,json,os,time,urllib.request,urllib.error
from brain import NoRedirect
BASE='http://127.0.0.1:20128';MODEL='qwen2.5:3b-instruct-q4_K_M'
jar=http.cookiejar.CookieJar();opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar),NoRedirect())
def req(path,body=None):
 r=urllib.request.Request(BASE+path,headers={'Content-Type':'application/json','Origin':BASE,'Referer':BASE+'/'},data=json.dumps(body).encode() if body is not None else None)
 try:
  with opener.open(r,timeout=45) as f:return json.loads(f.read(2**20))
 except urllib.error.HTTPError as e:raise RuntimeError(path+' HTTP '+str(e.code)) from None
def wait():
 for i in range(90):
  try:
   with urllib.request.urlopen(BASE+'/api/settings/require-login',timeout=3) as r:
    if r.status==200:return
  except Exception:pass
  time.sleep(2)
 raise RuntimeError('OmniRoute server did not start')
def ident(obj,field):
 if isinstance(obj,dict):
  if isinstance(obj.get(field),str):return obj[field]
  for v in obj.values():
   x=ident(v,field)
   if x:return x
 elif isinstance(obj,list):
  for v in obj:
   x=ident(v,field)
   if x:return x
 return None
def main():
 wait()
 req('/api/auth/login',{'password':os.environ['ROUTER_BOOTSTRAP_PASSWORD']})
 node=req('/api/provider-nodes',{'name':'Cinema local CPU','prefix':'localcinema','type':'openai-compatible','apiType':'chat','baseUrl':'http://127.0.0.1:11434/v1'})
 nodeid=ident(node,'id')
 if not nodeid or not nodeid.startswith('openai-compatible-'):raise RuntimeError('Router did not return custom local provider ID')
 conn=req('/api/providers',{'provider':nodeid,'apiKey':'local-ollama-no-cloud-account','name':'Cinema local CPU'})
 # Explicitly register exact model if discovery has not exposed it yet.
 for attempt in range(3):
  catalog=req('/v1/models')
  if any(x.get('id')=='localcinema/'+MODEL for x in catalog.get('data',[])):
   print('Local model is visible through real OmniRoute catalog');return
  if attempt==0:
   try:req('/api/provider-models',{'provider':nodeid,'modelId':MODEL,'modelName':'Cinema local Qwen 3B'})
   except RuntimeError:print('Custom model registration unavailable; waiting for discovery')
  time.sleep(3)
 raise RuntimeError('Exact local model not in OmniRoute catalog')
if __name__=='__main__':main()
