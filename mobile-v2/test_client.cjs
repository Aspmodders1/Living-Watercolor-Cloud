const test=require('node:test'),assert=require('node:assert/strict');
const {client,validate,WEB}=require('./client.js');
const fake=(status,data=null)=>({status,ok:status>=200&&status<300,text:async()=>data===null?'':JSON.stringify(data)});
const input={mode:'plan-only',script:'तारा: नमस्ते।',width:'540',samples:'1',job_id:'test-123456'};
test('204 dispatch uses exact fixed repo and no credential in body or URL',async()=>{let seen;let c=client(async(url,opts)=>{seen={url,opts};return fake(204)},'test-token');let r=await c.launch(input);assert.equal(r.runId,null);assert.equal(seen.opts.headers.Authorization,'Bearer test-token');assert.ok(seen.url.endsWith('/studio-mobile-v2.yml/dispatches'));assert.ok(!seen.url.includes('test-token')&&!seen.opts.body.includes('test-token'));assert.equal(JSON.parse(seen.opts.body).inputs.mode,'plan-only')});
test('200 dispatch response ID supported',async()=>{let c=client(async()=>fake(200,{workflow_run_id:123}),'x');assert.equal((await c.launch(input)).runId,'123')});
test('204 lookup matches unique job, not another user run',async()=>{let c=client(async()=>fake(200,{workflow_runs:[{id:4,display_title:'LWC mobile other-123456'},{id:5,display_title:'LWC mobile test-123456'}]}),'x');assert.equal((await c.find(input.job_id)).id,5)});
test('status progress uses actual step counts',async()=>{let c=client(async(url)=>url.includes('/jobs?')?fake(200,{jobs:[{steps:[{status:'completed'},{status:'in_progress'}]}]}):fake(200,{status:'in_progress'}),'x');let r=await c.status(123);assert.equal(r.stepsDone,1);assert.equal(r.stepsTotal,2)});
test('download URL contains no bearer or arbitrary redirect',async()=>{let c=client(async()=>fake(200,{artifacts:[{id:12,name:'test',size_in_bytes:123,expired:false}]}),'x');let a=await c.artifacts(123);assert.equal(a[0].url,WEB+'/actions/runs/123/artifacts/12')});
test('invalid input rejected before network',async()=>{let calls=0,c=client(async()=>{calls++;return fake(204)},'x');await assert.rejects(c.launch({...input,mode:'bad'}));await assert.rejects(c.launch({...input,script:''}));assert.equal(calls,0)});
test('transport error does not automatically dispatch twice',async()=>{let n=0,c=client(async()=>{n++;throw Error('offline')},'x');await assert.rejects(c.launch(input),/Recover by job ID/);assert.equal(n,1)});
test('401 error never echoes token',async()=>{let c=client(async()=>fake(401,{message:'x-sensitive'}),'x-sensitive');await assert.rejects(c.connect(),e=>!e.message.includes('x-sensitive'))});
test('disconnect wipes credential and prevents requests',async()=>{let calls=0,c=client(async()=>{calls++;return fake(200)},'x');c.disconnect();await assert.rejects(c.connect());assert.equal(calls,0)});
test('script limit and invalid numeric IDs',async()=>{assert.throws(()=>validate({...input,script:'x'.repeat(50001)}));let c=client(async()=>fake(200),'x');await assert.rejects(c.status('1/../2'))});

test('Google render mode is valid and requires script',()=>{assert.equal(validate({...input,mode:'script-google'}).mode,'script-google');assert.throws(()=>validate({...input,mode:'script-google',script:''}))});
