const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs"),vm=require("node:vm");
require("../extension/core.js");
const script=fs.readFileSync(require.resolve("../extension/scan.js"),"utf8");

function reader({articles=1,height=8000,random=()=>0,hidden=false,child=false}={}){
  let connect,start,disconnect,now=0,notice="";
  const timers=new Map(),messages=[];
  const empty=()=>null;
  const post={matches:empty,closest:empty,querySelector:empty};
  const scroller={scrollTop:0,scrollHeight:height,clientHeight:1000};
  const document={
    hidden,
    documentElement:{matches:empty,querySelectorAll:()=>Array(articles).fill(post)},
    scrollingElement:scroller,body:{innerText:"",querySelectorAll:()=>scroller.busy?[{closest:empty,getClientRects:()=>[{top:800,bottom:810}]}]:[]},querySelector:empty,
    querySelectorAll:()=>notice?[{innerText:notice,closest:empty,querySelector:empty,getClientRects:()=>[1]}]:[],
    createTreeWalker:()=>({nextNode:empty})
  };
  const chrome={runtime:{id:"test",onConnect:{addListener:fn=>connect=fn}}};
  vm.runInNewContext(script,{Invite,document,chrome,innerHeight:1000,location:new URL("https://x.com/search"),
    MutationObserver:class{observe(){} disconnect(){}},NodeFilter:{SHOW_TEXT:4},
    Math:Object.assign(Object.create(Math),{random}),Date:{now:()=>now},
    setTimeout:(fn,ms)=>{timers.set(fn,ms);return fn},clearTimeout:fn=>timers.delete(fn)});
  connect({name:"invite-watch",sender:{id:"test"},onMessage:{addListener:fn=>start=fn},
    onDisconnect:{addListener:fn=>disconnect=fn},postMessage:m=>messages.push(m)});
  start({kind:"X",scroll:true,position:0,child});
  return {messages,scroller,disconnect,timers,body:document.body,primary:text=>{
    document.querySelector=q=>q==='[data-testid="primaryColumn"]'?{innerText:text}:null;
  },alert:text=>notice=text,step(){
    assert.equal(timers.size,1);
    const [[fn,ms]]=timers;
    timers.delete(fn);now+=ms;fn();return ms;
  }};
}
test("sidebar news is not a block, but primary and alert limits still stop X",()=>{
  const a=reader({articles:0});
  a.body.innerText="No results for this query\nNews about rate limits";
  a.primary("No results for this query");
  a.step();
  assert.equal(a.messages.at(-1).error,"Không có kết quả");
  for(const alert of [false,true]){
    const b=reader({articles:0});
    b.primary(alert?"Loading":"Rate limit");
    if(alert)b.alert("Rate limit");
    b.step();
    assert.equal(b.messages.at(-1).issue,"access");
  }
});
test("X varies both scroll distance and delay, then cancels the one pending callback",()=>{
  const samples=[0,0,.8,.8,0];
  const r=reader({random:()=>samples.shift()});
  assert.equal(r.step(),1170);
  assert.equal(r.scroller.scrollTop,600);
  assert.equal(r.step(),1840);
  assert.equal(r.scroller.scrollTop,1440);
  r.disconnect();
  assert.equal(r.timers.size,0);
});
test("a busy result page or a changed page height postpones completion at the bottom",()=>{
  const r=reader({height:980});
  r.scroller.busy=true;
  for(let i=0;i<13;i++)r.step();
  r.scroller.busy=false;
  for(let i=0;i<7;i++)r.step();
  r.scroller.scrollHeight=1000;
  for(let i=0;i<9;i++)r.step();
  assert.ok(!r.messages.some(m=>m.done));
  r.step();
  assert.equal(r.messages.at(-1).done,true);
});
test("X failure notices after loading some posts do not count as a completed page",()=>{
  const r=reader();
  r.step();
  r.alert("Something went wrong. Try again.");
  r.step();
  assert.equal(r.messages.at(-1).issue,"partial");
});
test("distinguish a failed X results page and a partial timeline with an inline Retry button",()=>{
  const empty=reader({articles:0});
  empty.body.innerText="Something went wrong. Try reloading.\nRetry";
  for(let i=0;i<14;i++)empty.step();
  assert.equal(empty.messages.at(-1).issue,"markup");
  assert.match(empty.messages.at(-1).error,/thử lại/);
  const r=reader({height:900});
  const button={textContent:"Retry",closest:()=>null,getClientRects:()=>[1],
    parentElement:{innerText:"Something went wrong. Try reloading. Retry"}};
  r.body.querySelectorAll=q=>q.includes("button")?[button]:[];
  r.step();
  assert.equal(r.messages.at(-1).issue,"partial");
});
test("hidden feeds scroll without a request to bring stalled threads forward",()=>{
  const feed=reader({hidden:true});
  feed.step();
  assert.ok(feed.scroller.scrollTop>0);
  const thread=reader({height:980,hidden:true,child:true});
  thread.scroller.busy=true;
  thread.step(); thread.step();
  assert.ok(!thread.messages.some(m=>m.waitingForReplies));
  thread.alert("Rate limit exceeded");
  thread.step();
  assert.equal(thread.messages.at(-1).issue,"access");
});
test("an empty X page never scrolls and waits for elapsed time, not a count of callbacks",()=>{
  const r=reader({articles:0,random:()=>.9});
  let time=0;
  while(r.timers.size&&time<20000)time+=r.step();
  assert.ok(time>=13200&&time<15250);
  assert.equal(r.scroller.scrollTop,0);
  assert.equal(r.messages.at(-1).issue,"markup");
  assert.equal(r.messages.at(-1).page.hasArticle,false);
  assert.equal(r.messages.at(-1).page.loading,false);
});
test("an X limit over previously loaded posts stops before another scroll",()=>{
  const r=reader();
  r.step();
  r.alert("Rate limit exceeded");
  r.step();
  assert.equal(r.scroller.scrollTop,600);
  assert.equal(r.messages.at(-1).issue,"access");
  assert.equal(r.timers.size,0);
});
test("a loading X page can finish loading after the empty-page check, and still stops for limits",()=>{
  const r=reader({articles:0});
  r.body.innerText="Loading…";
  for(let i=0;i<30;i++)r.step();
  assert.ok(!r.messages.length);
  r.alert("Rate limit exceeded");
  r.step();
  assert.equal(r.messages.at(-1).issue,"access");
  const stuck=reader({articles:0});
  stuck.body.innerText="Đang tải...";
  for(let i=0;i<60;i++)stuck.step();
  assert.match(stuck.messages.at(-1).error,/vẫn đang tải/);
  assert.equal(stuck.messages.at(-1).page.loading,true);
});
