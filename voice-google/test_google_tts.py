import base64,io,json,unittest,wave,urllib.error
from google_tts import payload,decode_audio,generate,GoogleTTSError,MODEL,ENDPOINT
def wav_bytes():
    b=io.BytesIO()
    with wave.open(b,'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000);w.writeframes(b'\x01\x00'*24000)
    return b.getvalue()
def response():
    return {'status':'completed','steps':[{'type':'model_output','content':[{'type':'audio','data':base64.b64encode(wav_bytes()).decode()}]}]}
class Mock:
    def __init__(self,err=None):self.err=err;self.req=None
    def open(self,req,timeout):
        self.req=req
        if self.err:raise urllib.error.HTTPError(req.full_url,self.err,'sensitive body',{},None)
        return io.BytesIO(json.dumps(response()).encode())
class Tests(unittest.TestCase):
    def test_structured_metadata(self):
        p=payload('कौन है?','Kore','worried','character');c=p['input'][0]['content'][0]
        self.assertEqual(c['text'],'कौन है?');self.assertIn('worried',c['annotations'][0]['style']);self.assertEqual(p['model'],MODEL)
    def test_decode(self):self.assertEqual(decode_audio(response()),wav_bytes())
    def test_no_audio(self):
        with self.assertRaises(GoogleTTSError):decode_audio({'steps':[]})
    def test_reject_bad_pcm(self):
        r=response();r['steps'][0]['content'][0]['data']=base64.b64encode(b'junk').decode()
        with self.assertRaises(GoogleTTSError):decode_audio(r)
    def test_secret_in_header_only(self):
        m=Mock();self.assertEqual(generate('हाँ।','Kore','calm','character',key='test-not-real',opener=m),wav_bytes())
        self.assertEqual(m.req.full_url,ENDPOINT);self.assertNotIn(b'test-not-real',m.req.data);self.assertEqual(m.req.get_header('X-goog-api-key'),'test-not-real')
    def test_quota_no_retry(self):
        with self.assertRaisesRegex(GoogleTTSError,'429 QUOTA_OR_RATE_LIMIT'):generate('हाँ।','Kore','calm','character',key='test-not-real',opener=Mock(429))
    def test_reject_other_voice(self):
        with self.assertRaises(ValueError):payload('हाँ।','untrusted-voice','calm','character')
if __name__=='__main__':unittest.main()
