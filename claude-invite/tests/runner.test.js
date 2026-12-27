const {test}=require("node:test");
const assert=require("node:assert/strict");
const vm=require("node:vm"),fs=require("node:fs");
require("../extension/core.js");
const script=fs.readFileSync(require.resolve("../extension/runner.js"),"utf8");
const wait=()=>new Promise(resolve=>setImmediate(resolve));
async function fixture(configure=()=>{},random=()=>0,withWindow=false,feedback={},hooks={}){
  const tabs=new Map(),ports=new Map(),disconnects=new Map(),requests=[];
  let id=0,job,tick,completed,failed,activated;
  const event={addListener:()=>{}};
  const rpc=async m=>{
    requests.push(structuredClone(m));
    if(hooks[m.cmd])return hooks[m.cmd](m,job);
    if(m.cmd==="pulse")return m.job===job.id?{id:job.id,status:"running",yieldRound:m.yieldRound,...feedback}:structuredClone(job);
    return {};
  };
  const setup=n=>job={id:n,status:"running",started:new Date(2026,8,22).getTime(),
    config:{sources:["X"],months:1,light:false,threads:true,unknownDates:true},progress:{}};
  setup(1);
  configure(job);
  const chrome={extension:{},runtime:{sendNativeMessage:hooks.check},webRequest:{onErrorOccurred:{addListener:(fn,filter)=>{
    if(filter.types.includes("xmlhttprequest"))failed=fn;
  }},onCompleted:{addListener:fn=>completed=fn}},scripting:{executeScript:async()=>[{result:{status:200}}]},
    tabs:{
      onActivated:{addListener:fn=>activated=fn},onUpdated:event,query:async()=>[],
      create:async({url})=>{const tab={id:++id,url,status:"complete",active:false};tabs.set(id,tab);return tab},
      get:async n=>tabs.get(n),remove:async n=>tabs.delete(n),
      connect:n=>{
        const tab=tabs.get(n);
        const url=tab.url;
        return {onMessage:{addListener:fn=>ports.set(url,fn)},onDisconnect:{addListener:fn=>disconnects.set(n,fn)},postMessage(){},disconnect(){ports.delete(url)}};
      }
    }
  };
  if(withWindow){
    chrome.tabs.getCurrent=async()=>({id:100,windowId:42});
    chrome.runtime.getURL=file=>"chrome-extension://test/"+file;
    chrome.windows={create:async({url,type,focused,incognito})=>{
      if(type!=="normal"||focused||incognito)throw new Error("Expected a normal, unfocused Chrome window");
      const t={id:++id,windowId:20,url,active:true};
      tabs.set(t.id,t);
      return {id:20,tabs:[t]};
    }};
    chrome.tabs.query=async({windowId})=>[...tabs.values()].filter(t=>t.windowId===windowId);
    chrome.tabs.create=async({url,active,windowId})=>{
      if(active)for(const t of tabs.values())if(t.windowId===windowId)t.active=false;
      const t={id:++id,url,active,windowId,status:"complete"};
      tabs.set(t.id,t);return t;
    };
    chrome.tabs.update=async(n,update)=>Object.assign(tabs.get(n),update);
  }
  let now=Date.now();
  class TestClock extends Date{static now(){return now}}
  vm.runInNewContext(script,{window:{InviteDB:rpc,addEventListener:()=>{}},chrome,Invite,Date:TestClock,Math:Object.assign(Object.create(Math),{random}),
    navigator:{locks:{request:(_,fn)=>fn()}},clearGuards:async()=>{},setInterval:fn=>tick=fn,setTimeout:fn=>fn()});
  await wait();
  return {tabs,ports,requests,setup,completed,failed,activated,disconnect:n=>disconnects.get(n)(),main:()=>[...ports.entries()].find(([k])=>k.includes("/search?"))[1],
    advance:async(ms=0)=>{now+=ms;await tick();await wait()}};
}
const thread="https://x.com/person/status/1234";
const item={url:"https://claude.ai/referral/TestData",date:"2025-10-01"};
test("web collector advances only after a saved result and respects the atomic goal",async()=>{
  let checked=0,posted=0;
  const r=await fixture(j=>Object.assign(j.config,{engine:"dedicated",goal:2,sources:[],webOnly:true}),
    ()=>0,false,{},{
      next:()=>({id:checked+1,url:item.url+checked,claim:"job"}),
      check:async(_host,m)=>{checked++;return {dest:m.url,state:"ok",reason:"Claude báo đã áp dụng"}},
      result:(m,j)=>{if(++posted===2)j.status="done";return {saved:true}},
      pulse:(_m,j)=>j.status==="running"?structuredClone(j):null
    });
  assert.equal(r.tabs.size,0);
  assert.equal(checked,2);
  assert.equal(posted,2);
  assert.equal(r.requests.at(-1).cmd,"pulse");
});
const data=(count,list=[])=>({kind:"X",threads:[{url:thread,date:item.date,count}],list,read:1});
test("after a read with only old links adapt unstarted searches and preserve the new order on resume",async()=>{
  for(const feedback of [{added:0,awaiting:0},{added:1,awaiting:0},{added:0,awaiting:1}]){
    const setup=j=>{Object.assign(j.config,{resolveX:true,xPlan:5});j.skipX=[item.url]};
    const f=await fixture(setup,()=>0,false,feedback);
    f.main()({...data(0,[item]),threads:[]});
    f.main()({done:true});
    await f.advance(3100);
    const second=[...f.ports.keys()][0];
    await f.advance();
    const saved=f.requests.filter(m=>m.cmd==="pulse").at(-1).progress;
    const moved=saved.cursor.X.moves?.[1];
    if(feedback.added||feedback.awaiting){assert.equal(moved,undefined);continue}
    assert.ok(moved>1);
    assert.match(new URL(second).searchParams.get("q"),/Claude guest pass.*filter:replies/);
    const resumed=await fixture(j=>{setup(j);j.progress=saved});
    await resumed.advance(6000);
    assert.equal([...resumed.ports.keys()][0],second);
  }
});
test("a stalled reply tab cannot hold the next search or misattribute a late link",async()=>{
  const f=await fixture(j=>{j.config.xPlan=5});
  const first=f.main();
  first(data(2));first({position:250});
  await f.advance(1600);
  const child=f.ports.get(thread);
  child({position:0,replies:0,hidden:true,loading:true});
  first({done:true});
  await f.advance(3100);
  assert.notEqual(f.main(),first);
  assert.equal(f.ports.size,2);
  child({...data(0,[item]),threads:[]});
  child({position:80,replies:1,hidden:true,loading:false});
  await f.advance();
  assert.equal(f.requests.find(r=>r.cmd==="discover").roundId,0);
  const x=f.requests.filter(r=>r.cmd==="pulse").at(-1).progress.sources.X;
  assert.equal(x.diagnostics.thread[0].expected,2);
  assert.equal(x.diagnostics.thread[0].replies,1);
  assert.equal(x.ranges[0].replyBlocks,1);
  assert.equal(x.ranges[1].blocks,0);
  f.completed({tabId:[...f.tabs.values()].find(t=>t.url===thread).id,statusCode:429});
  await f.advance(5000);
  assert.equal(f.ports.size,0);
  assert.equal(f.requests.filter(r=>r.cmd==="pulse").at(-1).progress.sources.X.blocked,true);
});
test("new readers discard known links before discovery and only reuse matching completed threads",async()=>{
  const f=await fixture(j=>{j.config.xPlan=5;j.skipX=[item.url];j.verifiedX={"1234":2}});
  f.main()(data(2,[item]));
  await f.advance(2000);
  assert.ok(!f.requests.some(r=>r.cmd==="discover"));
  assert.equal(f.requests.filter(r=>r.cmd==="pulse").at(-1).progress.sources.X.excluded,1);
  assert.ok(!f.ports.has(thread));
  f.main()(data(3,[{...item,url:item.url+"New"}]));
  f.main()({position:120});
  await f.advance();
  assert.ok(f.ports.has(thread));
  f.ports.get(thread)({done:true,replies:3});
  await f.advance();
  assert.equal(f.requests.find(r=>r.cmd==="discover").roundId,0);
  assert.equal(f.requests.filter(r=>r.cmd==="pulse").at(-1).progress.cursor.X.verified["1234"],3);
});
test("X diagnostics separate search from thread traffic and never keep URLs",async()=>{
  const f=await fixture();
  const tabId=[...f.tabs.keys()][0];
  f.completed({tabId,type:"main_frame",statusCode:200});
  const url="https://x.com/path/SearchTimeline?secret=value";
  f.completed({tabId,url,statusCode:200});
  f.failed({tabId,url,error:"net::ERR_CONNECTION_RESET"});
  await f.advance(500);
  f.main()(data(2));
  await f.advance(1200);
  f.completed({tabId:[...f.tabs.keys()][1],url:"https://x.com/path/TweetDetail?secret=value",statusCode:429});
  await f.advance();
  const d=f.requests.filter(r=>r.cmd==="pulse").at(-1).progress.sources.X.diagnostics;
  assert.deepEqual(d.search[0].http,{"document 200":1,"SearchTimeline 200":1,"SearchTimeline ERR_CONNECTION_RESET":1});
  assert.equal(d.search[0].firstMs,500);
  assert.equal(d.search[0].result,"interrupted");
  assert.equal(d.thread[0].limit,"TweetDetail");
  assert.equal(d.thread[0].http["document 200"],1);
  assert.equal(d.thread[0].result,"access");
  assert.doesNotMatch(JSON.stringify(d),/secret|https|path/);
});
test("an auxiliary 429 is attributed to its tab, with only a fixed category retained",async()=>{
  const f=await fixture();
  f.main()(data(2));await f.advance(1600);
  const tabId=[...f.tabs.keys()][1];
  f.completed({tabId,url:"https://x.com/i/api/graphql/private/Unlisted?opaque",statusCode:429});
  await f.advance();
  const x=f.requests.filter(r=>r.cmd==="pulse").at(-1).progress.sources.X;
  assert.equal(x.ranges[0].result,"interrupted");
  assert.equal(x.diagnostics.thread[0].limit,"graphql");
  assert.doesNotMatch(JSON.stringify(x.diagnostics),/private|Unlisted|opaque/);
});
test("a post request rate limit stops our X readers and ignores other tabs",async()=>{
  const f=await fixture();
  f.main()(data(2));await f.advance(1600);
  f.completed({tabId:999,statusCode:429});
  assert.equal(f.ports.size,2);
  f.completed({tabId:[...f.tabs.keys()][0],statusCode:429});
  await f.advance();
  assert.equal(f.ports.size,0);
  assert.equal(f.requests.filter(r=>r.cmd==="pulse").at(-1).progress.sources.X.blocked,true);
  assert.equal(f.requests.filter(r=>r.cmd==="pulse").at(-1).progress.sources.X.skipped,1);
});
test("background X never opens a window, selects a reader or takes over a user's tab",async()=>{
  const f=await fixture(j=>{j.config.light=true;j.config.xPlan=5},()=>0,true);
  assert.equal(f.tabs.size,1);
  const [search]=[...f.tabs.values()];
  assert.equal(search.active,false);
  assert.equal(search.windowId,42);
  f.main()(data(1));
  f.main()({position:100});
  await f.advance(1700);
  const child=[...f.tabs.values()].find(t=>t.url===thread);
  assert.equal(child.active,false);
  assert.equal(child.windowId,42);
  f.ports.get(thread)({waitingForReplies:true});
  await wait();
  assert.equal(child.active,false);
  child.active=true;
  f.activated({tabId:child.id});
  await wait();
  assert.equal(f.ports.has(thread),false);
  f.setup(2);
  await f.advance();
  assert.equal(f.tabs.has(search.id),false);
  assert.equal(f.tabs.has(child.id),true);
});
test("defer known-only posts until the feed advances, but keep unverified replies and fresh links",async()=>{
  const f=await fixture(j=>{j.config.xPlan=5;j.config.recheckX=false;j.skipX=[item.url]});
  const fresh="https://x.com/a/status/333",link={...item,url:item.url+"Next"};
  f.main()({...data(2,[item]),threads:[{url:thread,date:item.date,count:2,urls:[item.url]}]});
  f.main()({position:100});
  await f.advance(2000);
  assert.equal(f.ports.has(thread),false);
  f.main()({...data(2,[item,link]),threads:[{url:fresh,date:item.date,count:1,urls:[item.url,link.url]}]});
  await f.advance(100);
  assert.ok(f.ports.has(fresh));
  assert.deepEqual(f.requests.find(r=>r.cmd==="discover").items.map(v=>v.url),[link.url]);
  assert.equal(f.requests.filter(r=>r.cmd==="pulse").at(-1).progress.sources.X.deferred,1);
  f.ports.get(fresh)({done:true,replies:1});
  f.main()({done:true});
  await f.advance(2000);
  assert.ok(f.ports.has(thread));
});
test("two handles pointing at the same X post only queue one reader",async()=>{
  const f=await fixture(j=>{j.config.xPlan=5});
  f.main()(data(1));
  f.main()({...data(1),threads:[{url:"https://x.com/renamed/status/1234",date:item.date,count:1}]});
  await f.advance();
  assert.deepEqual(f.requests.filter(r=>r.cmd==="pulse").at(-1).progress.cursor.X.queue,[thread]);
});
test("X keeps all dated threads and skips undated or new replies under an old post",async()=>{
  const f=await fixture();
  const threads=Array.from({length:125},(_,id)=>({url:"https://x.com/demo/status/"+(id+10),count:1,date:item.date}));
  f.main()({...data(2),threads:[...threads,{url:thread,count:1}]});
  await f.advance(1600);
  f.ports.get(threads[0].url)(data(0,[{...item,date:""},{...item,date:"2026-09-21"}]));
  await f.advance();
  const p=f.requests.filter(r=>r.cmd==="pulse").at(-1).progress;
  assert.equal(p.cursor.X.queue.length,125);
  assert.equal(p.sources.X.filtered,2);
  assert.ok(!f.requests.some(r=>r.cmd==="discover"));
});
test("an incomplete X round preserves the queue and marks work as partial",async()=>{
  const f=await fixture();
  f.main()(data(1));
  f.main()({issue:"partial",error:"X báo lỗi khi tải kết quả"});
  await f.advance();
  const p=f.requests.filter(r=>r.cmd==="pulse").at(-1).progress;
  assert.deepEqual(p.cursor.X.queue,[thread]);
  assert.equal(p.cursor.X.index,1);
  assert.deepEqual(p.sources.X.partialRounds,[1]);
  assert.equal(p.sources.X.ranges[0].result,"partial");
});
test("X spaces search and reply navigations and varies the next round without losing queued work",async()=>{
  for(const sample of [0,.999]){
    const f=await fixture(()=>{},()=>sample);
    const gap=1500+Math.floor(sample*2000);
    f.main()(data(1));
    await f.advance(gap-1);
    assert.equal(f.ports.size,1);
    await f.advance(1);
    assert.ok(f.ports.has(thread));
    f.main()({done:true});
    f.ports.get(thread)({done:true,replies:1});
    await f.advance(3000+Math.floor(sample*2500)-1);
    assert.equal(f.ports.size,0);
    await f.advance(1);
    assert.equal(f.ports.size,1);
    assert.ok(f.main());
  }
});
test("X discovery snapshots only count links in batches already sent",async()=>{
  const f=await fixture();
  const list=Array.from({length:201},(_,i)=>({...item,url:item.url+i}));
  f.main()(data(0,[...list,list[0],{...item,date:"2026-09-20"}]));
  const calls=f.requests.filter(r=>r.cmd==="discover");
  assert.deepEqual(calls.map(r=>r.items.length),[200,1]);
  assert.deepEqual(calls.map(r=>r.xStats.candidates),[202,203]);
  assert.equal(calls[0].xStats.repeated,1);
  assert.equal(calls[0].xStats.filtered,1);
});
test("a pending X verification redirect overrides an earlier blank round without closing the tab",async()=>{
  const f=await fixture();
  f.main()({issue:"markup",error:"Không thấy bài"});
  await f.advance(5100);
  f.main()(data(2));await f.advance(1500);
  const tab=[...f.tabs.values()].find(t=>t.url===thread);
  tab.pendingUrl="https://x.com/account/access";
  f.disconnect(tab.id);
  await wait();await f.advance(15000);
  const stop=f.requests.find(r=>r.cmd==="control");
  assert.match(stop.reason,/xác minh người thật/);
  assert.equal(stop.sources.X.blocked,true);
  assert.equal(stop.sources.X.queuedPosts,0);
  assert.deepEqual(stop.sources.X.blankRounds,[1]);
  assert.equal(f.ports.size,0);
  assert.deepEqual([...f.tabs.keys()],[tab.id]);
});
test("a closed X tab is not reported as a human check",async()=>{
  const f=await fixture();
  f.tabs.delete(1);f.disconnect(1);
  await wait();await f.advance();
  const stopped=f.requests.find(r=>r.cmd==="control").sources.X;
  assert.equal(stopped.status,"Tab nguồn đã đóng");
  assert.ok(!stopped.blocked);
});
test("X keeps replies on empty markup, retains origin, and ignores exact repeats",async()=>{
  const f=await fixture();
  f.main()(data(2,[item,item,{...item,date:"2026-09-21"}]));
  f.main()({error:"Trang đã tải, chưa thấy cấu trúc bài viết"});
  await f.advance(1500);
  assert.ok(f.ports.has(thread));
  f.ports.get(thread)({...data(0,[item,{...item,date:"2024-12-01"}]),threads:[]});
  const calls=f.requests.filter(r=>r.cmd==="discover");
  assert.deepEqual(calls.map(r=>r.items.length),[1,1]);
  assert.deepEqual(calls.map(r=>r.term),["url","url"]);
  assert.equal(calls[1].items[0].date,"2024-12-01");
  f.ports.get(thread)({done:true,replies:2});
  f.setup(2);await f.advance();
  f.main()(data(2));await f.advance(1500);
  assert.ok(!f.ports.has(thread));
  f.main()(data(3));await f.advance();
  assert.ok(f.ports.has(thread));
});
test("X never caches partial replies, and access challenges stop both readers",async()=>{
  const f=await fixture();
  f.main()(data(5));await f.advance(1500);
  f.ports.get(thread)({done:true,replies:1});
  f.setup(2);await f.advance();
  f.main()(data(5));await f.advance(1500);
  assert.ok(f.ports.has(thread));
  f.main()({error:"Cần đăng nhập",issue:"access"});await f.advance();
  assert.equal(f.ports.size,0);
  assert.equal(f.requests.filter(r=>r.cmd==="pulse").at(-1).progress.sources.X.blocked,true);
});
test("one blank primary X page at round 5 advances to round 6 and retains the cause",async()=>{
  const f=await fixture(j=>{
    j.config.months=2;
    j.config.includeTrial=false;
    j.progress.cursor={X:{index:4,queue:[],seen:[],inner:0,y:0,plan:3}};
  });
  const failed=()=>f.main()({issue:"markup",error:"Trang đã tải, chưa thấy cấu trúc bài viết"});
  failed();
  await f.advance(4900);
  assert.equal(f.ports.size,0);
  await f.advance(200);
  assert.match(new URL([...f.ports.keys()][0]).searchParams.get("q"),/ filter:replies$/);
  f.main()({...data(0,[item]),threads:[]});
  f.main()({done:true});
  await f.advance(4000);
  const progress=f.requests.filter(x=>x.cmd==="pulse").at(-1).progress;
  assert.equal(progress.cursor.X.index,6);
  assert.equal(progress.cursor.X.emptySearches,0);
  assert.deepEqual(progress.sources.X.blankRounds,[5]);
  assert.ok(f.requests.some(r=>r.cmd==="discover"));
  assert.ok(!f.requests.some(r=>r.cmd==="control"));
});
test("3 unreadable X searches stop without a fourth search",async()=>{
  const f=await fixture();
  for(const delay of [5100,12100,30000]){
    f.main()({issue:"markup",error:"Không hiện bài"});
    await f.advance(delay);
  }
  assert.equal(f.ports.size,0);
  const stopped=f.requests.find(r=>r.cmd==="control");
  assert.match(stopped.reason,/3 lượt liên tiếp/);
  assert.deepEqual(stopped.sources.X.blankRounds,[1,2,3]);
  assert.deepEqual(stopped.sources.X.diagnostics.search.map(d=>d.result),["markup","markup","markup"]);
});
test("older X job resumes the same group and keeps in-progress replies ahead of unseen threads",async()=>{
  const fresh="https://x.com/post/status/99",old="https://x.com/post/status/444";
  const f=await fixture(j=>{
    j.previousX=["1234","444"];
    j.progress={sources:{X:{term:"pass",blocks:2,candidates:1}},cursor:{X:{
      index:14,y:1200,inner:300,seen:[thread,old,fresh],queue:[thread,old,fresh]
    }}};
  });
  await f.advance();
  const c=f.requests.filter(r=>r.cmd==="pulse").at(-1).progress.cursor.X;
  assert.equal(c.index,10);
  assert.equal(c.y,1200);
  assert.equal(c.inner,300);
  assert.deepEqual(c.queue,[thread,fresh,old]);
  assert.match(new URL([...f.ports.keys()][0]).searchParams.get('q'),/guest pass/);
});
test("new articles are preferred without removing old articles or moving the active one",async()=>{
  const f=await fixture(j=>{j.previousX=["1234","345"]});
  const next="https://x.com/person/status/345",fresh="https://x.com/person/status/999";
  f.main()(data(1));await f.advance(1500);
  f.main()({...data(1),threads:[{url:next,date:item.date,count:1},{url:fresh,date:item.date,count:3}]});
  await f.advance();
  assert.deepEqual(f.requests.filter(r=>r.cmd==="pulse").at(-1).progress.cursor.X.queue,[thread,fresh,next]);
});
test("3 successive unreadable X posts stop the comment queue but keep the results page",async()=>{
  const f=await fixture();
  const items=[1,2,3,4,5].map(id=>({url:"https://x.com/demo/status/"+id,count:2,date:item.date}));
  f.main()({...data(1),threads:items});
  for(const v of items.slice(0,3)){
    await f.advance(3200);
    f.ports.get(v.url)({error:"Trang đã tải, chưa thấy cấu trúc bài viết",issue:"markup"});
  }
  f.main()({...data(1,[item]),threads:items});
  await f.advance(3200);
  const snapshot=f.requests.filter(r=>r.cmd==="pulse").at(-1).progress;
  assert.equal(snapshot.sources.X.skipped,2);
  assert.equal(snapshot.sources.X.failed,3);
  assert.equal(snapshot.cursor.X.queue.length,0);
  assert.equal(f.ports.size,1);
  assert.ok(f.requests.some(r=>r.cmd==="discover"));
});
