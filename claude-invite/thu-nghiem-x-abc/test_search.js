// Exercise the experiment without Chrome or a real network connection.
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");
const script = fs.readFileSync(path.join(__dirname, "study.js"),"utf8");
let answer, tab, time=0, sent=0, done;
const opened=[], noop={addListener(){}};
const port={
  onMessage:{addListener(fn){answer=fn}},onDisconnect:noop,disconnect(){},
  postMessage({seq,request}){
    if(request.cmd==="discover")sent+=request.items.length;
    if(request.ended)done=request.source.study;
    answer({seq,data:{id:1}});
  }
};
const article={
  id:"1800000000000000000",day:"2026-06-18",reply:true,replies:6,
  path:"/demo/status/1800000000000000000",urls:["https://claude.ai/referral/ExampleNotAKey"]
};
const chrome={
  tabs:{onUpdated:noop,getCurrent:async()=>({windowId:1}),query:async()=>[],get:async()=>tab,
    create:async()=>({id:2}),update:async(id,{url})=>{tab={id,url,active:false};opened.push(url)},
    remove:async()=>{tab=null}},
  webRequest:{onCompleted:noop},runtime:{connectNative:()=>port},
  scripting:{executeScript:async({func})=>{
    if(func===sample)return [{result:{rows:[article]}}];
    return [];
  }}
};
function sample(){}
const mock={
  chrome,sample,observePublic(){},xPublic(){},Invite:{xTabAccess:()=>false},
  PLAN:{experiment:true,job:1,first:"2026-03-27",last:"2026-09-27",tasks:[
    {arm:"B",block:1,q:"filter:replies",kind:"reply",sec:30},
    {arm:"D",block:1,path:article.path,kind:"thread",sec:20}
  ]},
  Date:{now:()=>time},setTimeout(fn,delay){time+=delay;fn()},
  crypto:require("node:crypto").webcrypto,TextEncoder,
  location:{hash:"#1"},document:{getElementById(){return {}}},window:{close(){}}
};
(async()=>{
  await vm.runInNewContext(script,mock);
  assert.equal(done.stop,"");
  assert.equal(sent,1);
  assert.equal(done.summary.length,1);
  assert.deepEqual(opened,["https://x.com/search?f=live&q=filter%3Areplies"]);
  console.log("OK. Captured the reply in Search. No discussion tab opened.");
})().catch(err=>{console.error(err);process.exitCode=1});
