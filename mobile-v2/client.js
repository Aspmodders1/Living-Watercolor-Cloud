(function(root){
'use strict';
const API='https://api.github.com/repos/Aspmodders1/Living-Watercolor-Cloud';
const WEB='https://github.com/Aspmodders1/Living-Watercolor-Cloud';
const WORKFLOW='studio-mobile-v2.yml';
const MODES=new Set(['plan-only','motion-qa','render-demo','script-cached','script-neural','script-google']);
const RUN_TITLE='LWC mobile ';
const idcheck=(id)=>{if(!/^\d+$/.test(String(id)))throw new Error('Invalid run ID');return String(id);};
function validate(input){
 const mode=String(input.mode),width=String(input.width),samples=String(input.samples),script=String(input.script||''),job_id=String(input.job_id);
 if(!MODES.has(mode)||!['360','540','720'].includes(width)||!['1','2'].includes(samples)||!/^[-_a-zA-Z0-9]{8,80}$/.test(job_id))throw new Error('Invalid render request');
 if(['plan-only','script-cached','script-neural','script-google'].includes(mode)&&!script.trim())throw new Error('स्क्रिप्ट लिखें।');
 if(new TextEncoder().encode(script).length>50000)throw new Error('Script 50 KB से अधिक है; छोटे हिस्सों में बाँटें।');
 return {mode,width,samples,script,job_id};
}
function client(fetcher,token){
 if(typeof fetcher!=='function'||typeof token!=='string'||!token.trim())throw new Error('Token required');
 let secret=token.trim();
 async function req(path,method='GET',body){
  if(!secret)throw new Error('Session disconnected');
  if(!/^\/actions\/(workflows|runs)\//.test(path)||path.includes('..'))throw new Error('Unexpected API path');
  const headers={Accept:'application/vnd.github+json',Authorization:'Bearer '+secret,'X-GitHub-Api-Version':'2022-11-28'};
  if(body!==undefined)headers['Content-Type']='application/json';
  let res;try{res=await fetcher(API+path,{method,headers,body:body===undefined?undefined:JSON.stringify(body),credentials:'omit',redirect:'error',cache:'no-store',referrerPolicy:'no-referrer'});}
  catch(e){throw new Error(method==='POST'?'Network interrupted; request may have reached GitHub. Recover by job ID before retrying.':'Network error; check connection.');}
  if(!res.ok){let msg=({401:'Invalid/expired token.',403:'Permission or rate-limit issue; verify Actions: read/write.',404:'Workflow/repository not found or token lacks access.',422:'GitHub rejected the request.'})[res.status]||('GitHub error '+res.status);throw new Error(msg);}
  if(res.status===204)return null;
  const content=await res.text();return content?JSON.parse(content):null;
 }
 async function connect(){return req('/actions/workflows/'+WORKFLOW);}
 async function launch(input){const x=validate(input),result=await req('/actions/workflows/'+WORKFLOW+'/dispatches','POST',{ref:'main',inputs:x});return {job_id:x.job_id,runId:result?.workflow_run_id? idcheck(result.workflow_run_id):null};}
 async function recent(){return (await req('/actions/workflows/'+WORKFLOW+'/runs?event=workflow_dispatch&branch=main&per_page=30'))?.workflow_runs||[];}
 async function find(job){if(!/^[-_a-zA-Z0-9]{8,80}$/.test(job))throw new Error('Invalid job ID');return (await recent()).find(r=>r.display_title===RUN_TITLE+job)||null;}
 async function status(id){id=idcheck(id);const run=await req('/actions/runs/'+id),jobs=(await req('/actions/runs/'+id+'/jobs?per_page=100'))?.jobs||[];
  const steps=jobs.flatMap(j=>j.steps||[]);return {run,jobs,stepsDone:steps.filter(s=>s.status==='completed').length,stepsTotal:steps.length};
 }
 async function artifacts(id){id=idcheck(id);return ((await req('/actions/runs/'+id+'/artifacts?per_page=100'))?.artifacts||[]).map(a=>({id:idcheck(a.id),name:String(a.name),size:Number(a.size_in_bytes)||0,expired:!!a.expired,url:WEB+'/actions/runs/'+id+'/artifacts/'+idcheck(a.id)}));}
 return {connect,launch,recent,find,status,artifacts,disconnect(){secret='';}};
}
const exported={client,validate,WEB,WORKFLOW,RUN_TITLE};
if(typeof module!=='undefined'&&module.exports)module.exports=exported;else root.LWCClient=exported;
})(globalThis);
