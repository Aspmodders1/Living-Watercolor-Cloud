import copy,json,tempfile,threading,unittest,wave,hashlib
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from brain import Client,PlanError,validate,voice_spec,decode,validate_target,timing_stats,target_bounds
from compile import compile_plan
MODEL='localcinema/qwen2.5:3b-instruct-q4_K_M'
PLAN={'title':'पुकार','continuity':'तारा ने बंद दरवाज़े से पुकार सुनी।','cues':[{'role':'Tara','text':'माँ, वहाँ कौन है?','emotion':'fear','shots':['hook']},{'role':'Narrator','text':'तारा डरकर दरवाज़े के पास पहुँची।','emotion':'suspense','shots':['approach','door']}]}
TIMED={'title':'पुकार','continuity':'माँ ने तारा को दरवाज़ा खोलने से रोका, लेकिन भीतर से परिचित आवाज़ आई।','cues':[
 {'role':'Tara','text':'माँ, पापा वापस आ गए!','emotion':'fear','shots':['hook']},
 {'role':'Narrator','text':'तारा ने कमरे का दरवाज़ा छुआ तभी अंदर से किसी ने धीरे से उसका नाम पुकारा।','emotion':'suspense','shots':['approach','latch']},
 {'role':'Mother','text':'बेटी पीछे हट जाओ। तुम्हारे पापा की आवाज़ है लेकिन अंदर कोई और है।','emotion':'fear','shots':['mother','door']} ]}
class Handler(BaseHTTPRequestHandler):
 calls=0;code=200;responses=[]
 def log_message(self,*x):pass
 def send_json(self,d,code=200):
  b=json.dumps(d,ensure_ascii=False).encode();self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def do_GET(self):self.send_json({'data':[{'id':MODEL}]})
 def do_POST(self):
  Handler.calls+=1
  x=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
  if x['model']!=MODEL:self.send_json({},400);return
  p=Handler.responses.pop(0) if Handler.responses else TIMED
  self.send_json({'choices':[{'message':{'content':json.dumps(p,ensure_ascii=False)}}]},Handler.code)
class Test(unittest.TestCase):
 def test_actual_http_contract(self):
  # Explicit fixture HTTP server, not claimed as real OmniRoute inference.
  server=ThreadingHTTPServer(('127.0.0.1',0),Handler);t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
  try:
   c=Client(f'http://127.0.0.1:{server.server_port}/v1',MODEL,allow=[MODEL],local=True)
   c.preflight();self.assertEqual(c.generate('Test story',15,1,1,''),TIMED)
   before=Handler.calls;Handler.responses=[PLAN,TIMED]
   self.assertEqual(c.generate('Repair short draft',15,1,1,''),TIMED);self.assertEqual(Handler.calls,before+2)
   before=Handler.calls;Handler.responses=[PLAN,PLAN,PLAN]
   with self.assertRaises(PlanError):c.generate('Always short',15,1,1,'')
   self.assertEqual(Handler.calls,before+3)
   before=Handler.calls;Handler.code=429
   with self.assertRaisesRegex(PlanError,'HTTP 429'):c.generate('quota test',15,1,1,'')
   self.assertEqual(Handler.calls,before+1)
  finally:Handler.code=200;Handler.responses=[];server.shutdown();server.server_close()
 def test_duration_acceptance_and_reject_previous_real_short_plan(self):
  self.assertEqual(validate_target(TIMED,15),TIMED)
  self.assertGreater(timing_stats(TIMED)['estimated_total_seconds'],12)
  # Exact two-cue shape of previous real 20-second model test (8 spoken words).
  old={'title':'रहस्य','continuity':'तारा दरवाजे की तरफ बढ़ी।','cues':[{'role':'Tara','text':'वहाँ कौन है?','emotion':'fear','shots':['hook']},{'role':'Narrator','text':'तारा दरवाजे की तरफ बढ़ी।','emotion':'suspense','shots':['approach','door']}]}
  self.assertLess(timing_stats(old)['estimated_total_seconds'],10)
  with self.assertRaises(PlanError):validate_target(old,20)
  too_short=copy.deepcopy(TIMED);too_short['cues'][1]['text']='तारा रुकी।';too_short['cues'][2]['text']='रुको बेटी।'
  with self.assertRaisesRegex(PlanError,'Estimated duration'):validate_target(too_short,15)
  bad=copy.deepcopy(TIMED);bad['cues'][0]['shots']=['listen']
  with self.assertRaisesRegex(PlanError,'Tara hook'):validate_target(bad,15)
  self.assertEqual(target_bounds(60)[:2],(8,12))
 def test_reject_unapproved_routes(self):
  for url,model,allow,local in [('http://example.com/v1',MODEL,[MODEL],True),('http://localhost:20128/v1','auto/cheap',['auto/cheap'],True),('http://localhost:20128/v1',MODEL,[],True),('https://example.com/v1','openai/model',['openai/model'],False)]:
   with self.assertRaises(PlanError):Client(url,model,allow=allow,local=local)
 def test_reject_bad_shot_and_wrong_speaker(self):
  for shot in ['fly','mother']:
   x=copy.deepcopy(PLAN);x['cues'][0]['shots']=[shot]
   with self.assertRaises(PlanError):validate(x)
 def test_voice_schema(self):
  v=voice_spec(PLAN);self.assertEqual(v['scenes'][0]['dialogue'][0]['id'],'s1-1');self.assertEqual(v['scenes'][1]['narration'][0]['character'],'__narrator__');self.assertEqual(v['google_cast']['tara'],'Leda')
 def test_compile_verified_pcm_fixture(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);(root/'voices').mkdir();cues=[]
   for i,c in enumerate(PLAN['cues']):
    path=root/'voices'/f'cue{i}.wav'
    # Deliberately silent test PCM, not real speech and never distributed.
    with wave.open(str(path),'wb') as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(24000);f.writeframes(b'\0\0'*24000)
    cues.append({'file':path.name,'samples':24000,'text':c['text'],'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'alignment_mode':'offscreen-no-visible-mouth','segments':[],'review_required':True})
   (root/'alignment.json').write_text(json.dumps({'cues':cues}))
   m=compile_plan(PLAN,root,root/'out')
   self.assertEqual(m['shots'][0]['kind'],'listen');self.assertEqual(sum(s['frames'] for s in m['shots']),m['frames'])
   with wave.open(str(root/'out/mix.wav'),'rb') as f:self.assertEqual(f.getnframes(),m['frames']*800)
   cues[0]['text']='गलत';(root/'alignment.json').write_text(json.dumps({'cues':cues}))
   with self.assertRaises(PlanError):compile_plan(PLAN,root,root/'out')
if __name__=='__main__':unittest.main(verbosity=2)

