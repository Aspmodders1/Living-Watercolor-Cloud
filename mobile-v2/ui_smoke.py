"""Local browser smoke test. Every GitHub API result is a mock, no real credentials or dispatch."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import json,os
ROOT=Path(__file__).resolve().parents[1]
calls=[]
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=['--no-sandbox'],**({'executable_path':os.environ['PLAYWRIGHT_CHROMIUM_EXECUTABLE']} if 'PLAYWRIGHT_CHROMIUM_EXECUTABLE' in os.environ else {}))
    page=browser.new_page(viewport={'width':390,'height':844},device_scale_factor=1,is_mobile=True,has_touch=True)
    def route(r):
        req=r.request;url=req.url;method=req.method
        headers={'access-control-allow-origin':'*','access-control-allow-methods':'GET,POST,OPTIONS','access-control-allow-headers':'authorization,content-type,x-github-api-version,accept'}
        if method=='OPTIONS':return r.fulfill(status=204,headers=headers)
        calls.append((method,url,req.post_data,req.headers.get('authorization')))
        if url.endswith('/dispatches'):
            return r.fulfill(status=200,headers=headers,json={'workflow_run_id':123})
        if '/jobs?' in url:return r.fulfill(status=200,headers=headers,json={'jobs':[{'steps':[{'status':'completed'},{'status':'completed'}]}]})
        if '/artifacts?' in url:return r.fulfill(status=200,headers=headers,json={'artifacts':[{'id':456,'name':'lwc-plan-only','size_in_bytes':1234,'expired':False}]})
        if url.endswith('/runs/123'):return r.fulfill(status=200,headers=headers,json={'id':123,'display_title':'LWC mobile mock','status':'completed','conclusion':'success'})
        return r.fulfill(status=200,headers=headers,json={'id':1,'state':'active'})
    page.route('https://api.github.com/**',route)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto((ROOT/'docs/studio/index.html').as_uri())
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert page.locator('#launch').is_disabled()
    page.locator('#token').fill('test-token-not-real')
    page.locator('#connect').click();expect(page.locator("#connection")).to_have_text("Connected",timeout=10000)
    assert page.locator('#token').input_value()==''
    page.locator('#publicAck').check();page.locator('#mode').select_option('render-demo')
    assert page.locator('#launch').is_disabled()
    page.locator('#mode').select_option('script-google')
    assert page.locator('#launch').is_disabled()
    page.locator('#mode').select_option('plan-only')
    assert page.locator('#launch').is_enabled()
    page.locator('#narratorEmotion').select_option('रहस्य')
    page.locator('#addNarrator').click()
    assert 'वाचक [रहस्य]:' in page.locator('#script').input_value()
    page.locator('#narrationMode').select_option('intro')
    page.locator('#narratorVoice').select_option('female')
    page.locator('#script').fill('वाचन: बंद\nवाचक-आवाज़: पुरुष\nस्थान: बगीचा\nवाचक [रहस्य]: राम ने आहट सुनी।\nराम: कौन है?')
    page.locator('#narratorGoogleVoice').select_option('Aoede')
    page.locator('#actorGoogleVoice').select_option('Kore')
    page.locator('#assignGoogleVoice').click()
    assert 'गूगल-आवाज़: तारा, Kore' in page.locator('#script').input_value()
    page.locator('#launch').click()
    page.get_by_text('Download ZIP',exact=True).wait_for()
    assert page.locator('#artifacts a').get_attribute('href').endswith('/actions/runs/123/artifacts/456')
    post=[c for c in calls if c[0]=='POST'];assert len(post)==1 and json.loads(post[0][2])['inputs']['mode']=='plan-only'
    script=json.loads(post[0][2])['inputs']['script']
    assert script.startswith('वाचन: intro\nवाचक-आवाज़: female\n')
    assert script.count('वाचन:')==script.count('वाचक-आवाज़:')==1
    assert 'गूगल-वाचक: Aoede' in script
    assert 'गूगल-आवाज़: तारा, Kore' in script
    assert 'वाचक [रहस्य]: राम ने आहट सुनी।' in script and 'राम: कौन है?' in script
    assert all('test-token-not-real' not in c[1] and 'test-token-not-real' not in (c[2] or '') for c in calls)
    assert page.evaluate("localStorage.length + sessionStorage.length")==0
    page.screenshot(path='/tmp/lwc-mobile-v2-ui.png',full_page=True)
    page.locator('#disconnect').click();assert page.locator('#launch').is_disabled()
    assert not errors,errors
    print('Mobile viewport smoke passed: connect -> plan dispatch -> run steps -> ZIP -> disconnect; network mocked.')
    browser.close()
