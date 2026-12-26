/* Test browser logic via mocked DOM + GitHub API; does not send a real request. */
const fs=require("fs"),vm=require("vm"),assert=require("assert");
const source=fs.readFileSync(__dirname+"/index.html","utf8").match(/<script>([\s\S]+)<\/script>/)[1];
function sandbox(saved){
 const els={};const store=new Map(saved?Object.entries(saved):[]);
 function create(id){return {id,value:"",textContent:"",checked:false,disabled:false,className:"",classList:{add(){}},addEventListener(k,fn){this[k]=fn}}}
 const document={getElementById(id){return els[id]??=create(id)}};
 const e=id=>document.getElementById(id);e("studio").elements={mode:{value:"emotional"}};e("seconds").value="30";e("planner").value="rules";e("format").value="portrait";
 let calls=[];
 const fetch=async(url,opt)=>{calls.push({url,opt});let data;if(url.includes("/actions/runs"))data={workflow_runs:[{head_sha:"abc123",name:"Hybrid Anime Engine QA",status:"completed",conclusion:"success",html_url:"https://github.com/example/run"}]};else if(opt.method==="PUT")data={commit:{sha:"abc123"}};else data={sha:"old"};return {ok:true,json:async()=>data}};
 const ctx={document,localStorage:{setItem:(k,v)=>store.set(k,v),getItem:k=>store.get(k)},navigator:{clipboard:{writeText:async()=>{}}},Date,Math,JSON,TextEncoder,btoa:s=>Buffer.from(s,"binary").toString("base64"),fetch,console,Error,setTimeout,Blob,URL};
 vm.createContext(ctx);vm.runInContext(source,ctx);return {e,store,calls};
}
(async()=>{
 const t=sandbox();t.e("example").onclick();assert(t.e("story").value.length>10);
 t.e("seconds").value="60";t.e("planner").value="gemini";t.e("studio").input({target:t.e("seconds")});
 const reload=sandbox(Object.fromEntries(t.store));assert.equal(reload.e("seconds").value,"60");assert.equal(reload.e("planner").value,"gemini");
 reload.e("token").value="fake-token";await reload.e("studio").submit({preventDefault(){}});assert(reload.e("status").textContent.includes("acknowledgement"));assert.equal(reload.calls.length,0);
 reload.e("publicConsent").checked=true;await reload.e("studio").submit({preventDefault(){}});assert(reload.e("status").textContent.includes("Request committed"));assert.equal(reload.calls.length,2);
 const payload=JSON.parse(reload.calls[1].opt.body);const req=JSON.parse(Buffer.from(payload.content,"base64").toString());assert.equal(req.seconds,60);assert.equal(req.planner,"gemini");assert.equal(payload.branch,"hybrid-anime-engine");assert(!JSON.stringify(payload).includes("fake-token"));assert(!JSON.stringify(Object.fromEntries(reload.store)).includes("fake-token"));
 await reload.e("refresh").onclick();assert(reload.e("status").textContent.includes("completed · success"));console.log("PASS: persisted draft, public consent, mock GitHub commit, correct UTF-8 JSON, token not persisted/committed, run status");
})().catch(e=>{console.error(e);process.exit(1)})
