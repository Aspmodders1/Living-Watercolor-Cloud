"""Server-side Gemini TTS adapter. Never logs secrets, headers, or raw API responses.
Calls only the explicitly chosen Flash TTS model; no paid fallback or auto retry.
"""
import base64,io,json,os,urllib.request,urllib.error,wave
from pathlib import Path
MODEL='gemini-3.8-flash-tts'
ENDPOINT='https://generativelanguage.googleapis.com/v1beta/interactions'
RATE=24000
VOICES={'male':'Charon','female':'Kore'}
EMOTION={
 'suspense':'Intimate, suspenseful storyteller; restrained intrigue and a natural rising question, not exaggerated.',
 'fear':'Quietly alarmed and alert. A slight tremble, natural urgency; no shouting.',
 'worried':'Genuinely worried and questioning. Brief pause after the first question, then natural urgency.',
 'emotional':'Tender and moved, a warm sympathetic tone, gently slower without stretching syllables.',
 'kind':'Warm, comforting and reassuring, like speaking to someone dear. Soft and sincere.',
 'happy':'Warm relief and gentle happiness, a tiny smile audible in the voice.',
 'sad':'Soft sadness, understated and sincere.',
 'serious':'Grounded and serious, clearly articulated.',
 'calm':'Natural, composed and conversational.',
 'excited':'Eager but intelligible; natural variation in pace.',
 'wonder':'Genuine wonder, gently animated.',
 'curious':'Curious, conversational questioning.',
 'anger':'Controlled frustration, not loud.',
 'focused':'Clear and attentive.'
}
class GoogleTTSError(RuntimeError):
    def __init__(self,status,kind):
        self.status=status;self.kind=kind
        super().__init__(f'Google TTS: {status} {kind}')
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def payload(text,voice,emotion,role):
    if not isinstance(text,str) or not text.strip() or len(text)>500:raise ValueError('Use a short nonempty speech line')
    if voice not in {'Charon','Kore','Leda','Aoede','Orus','Puck','Zephyr','Iapetus'}:raise ValueError('Unapproved voice')
    if role not in {'narrator','character'}:raise ValueError('Invalid role')
    delivery='A native Hindi speaker from India. Speak only the supplied Hindi words, clearly and naturally. Preserve all words and punctuation; no extra speech or music. '
    delivery+=('A professional storyteller addressing the listener. ' if role=='narrator' else 'Act as the story character, not a narrator. ')+EMOTION.get(emotion,EMOTION['calm'])
    return {'model':MODEL,'input':[{'type':'user_input','content':[{'type':'text','text':text,'annotations':[{'type':'speech_metadata','style':delivery}]}]}],'response_format':{'type':'audio'},'generation_config':{'speech_config':[{'voice':voice}]}}
def decode_audio(obj):
    if not isinstance(obj,dict):raise GoogleTTSError(200,'INVALID_RESPONSE')
    if obj.get('status') in ('failed','cancelled','incomplete','requires_action'):raise GoogleTTSError(200,'INCOMPLETE_INTERACTION')
    blocks=[c for step in obj.get('steps',[]) if step.get('type')=='model_output' for c in step.get('content',[]) if c.get('type')=='audio' and c.get('data')]
    if len(blocks)!=1:raise GoogleTTSError(200,'EXPECTED_ONE_AUDIO_BLOCK')
    try:
        data=base64.b64decode(blocks[0]['data'],validate=True)
        with wave.open(io.BytesIO(data),'rb') as f:
            if (f.getnchannels(),f.getsampwidth(),f.getframerate())!=(1,2,RATE):raise ValueError('PCM format')
            if not RATE//2<=f.getnframes()<=RATE*25:raise ValueError('Unexpected duration')
            if len(f.readframes(f.getnframes()))!=2*f.getnframes():raise ValueError('Truncated WAV')
    except (ValueError,TypeError,EOFError,wave.Error):raise GoogleTTSError(200,'INVALID_AUDIO_FORMAT') from None
    return data
def generate(text,voice,emotion,role,*,key=None,opener=None):
    key=key or os.environ.get('GEMINI_API_KEY','')
    if not key.strip():raise GoogleTTSError(0,'GEMINI_API_KEY_MISSING')
    req=urllib.request.Request(ENDPOINT,data=json.dumps(payload(text,voice,emotion,role),ensure_ascii=False).encode(),headers={'x-goog-api-key':key,'Content-Type':'application/json'},method='POST')
    try:
        with (opener or urllib.request.build_opener(NoRedirect)).open(req,timeout=120) as res:
            data=res.read(8*1024*1024)
    except urllib.error.HTTPError as e:
        # Only the numeric status and a fixed local label; upstream errors can include request metadata.
        kind={400:'BAD_REQUEST',401:'UNAUTHENTICATED',403:'ACCESS_DENIED',404:'MODEL_OR_ENDPOINT_UNAVAILABLE',429:'QUOTA_OR_RATE_LIMIT',500:'SERVER_ERROR',503:'SERVICE_UNAVAILABLE'}.get(e.code,'HTTP_ERROR')
        raise GoogleTTSError(e.code,kind) from None
    except (urllib.error.URLError,TimeoutError,OSError):raise GoogleTTSError(0,'NETWORK_FAILURE') from None
    try: obj=json.loads(data)
    except (ValueError,UnicodeError):raise GoogleTTSError(200,'INVALID_JSON_RESPONSE') from None
    return decode_audio(obj)
