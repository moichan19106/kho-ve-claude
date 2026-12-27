// A yielded tab is a censored observation, including when it already returned IDs.
function failedReads(history){
 return history.length>=3&&history.slice(-3).every(x=>!x.n&&["tab error","no DOM","error"].includes(x.state));
}
// Fixed order and inventory cut-off supplied by the one-shot driver.
(async()=>{
 const {job,first,last,tasks}=PLAN;
 if(location.hash!=="#"+job)return;
 const home=await chrome.tabs.getCurrent(), wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
 let tab,here,h,stop="",finished=false,t0=Date.now(),lastPulse=0,seq=0,summary=[],cur;
 const ids=new Set(),seen=new Set(),issued=new Set(),evidence=[],extra=[];
 const reading=new Map(),scheduled=new Set(tasks.map(t=>t.path).filter(Boolean));
 async function observeNetwork(id,url){
   if(!PLAN.experiment||!id||id!==tab||stop||finished||url!==here)return;
   const t=await chrome.tabs.get(id).catch(()=>null);
   if(!t||t.active||t.url!==url||tab!==id||stop||finished)return;
   await chrome.scripting.executeScript({target:{tabId:id},world:"MAIN",func:xPublic,args:["start",url,first,last],injectImmediately:true}).catch(()=>{});
 }
 if(PLAN.experiment)chrome.tabs.onUpdated.addListener((id,change,t)=>{
   if(id===tab&&!t.active&&t.url===here&&(change.status==="loading"||change.url))void observeNetwork(id,here);
 });
 const port=chrome.runtime.connectNative("local.claude.invites"), pending=new Map();
 port.onMessage.addListener(m=>{const f=pending.get(m.seq);pending.delete(m.seq);if(f)f(m)});
 port.onDisconnect.addListener(()=>{void chrome.runtime.lastError;finished=true;for(const f of pending.values())f({error:true})});
 function request(m){
   return new Promise((resolve,reject)=>{
     pending.set(++seq,msg=>msg.error?reject(Error('store')):resolve(msg.data));
     port.postMessage({op:"store",seq,request:{...m,job}});
   });
 }
 async function digest(url){return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(url)))).map(x=>x.toString(16).padStart(2,'0')).join('').slice(0,32)}
 async function report(force=false,ended=false){
   if(finished||(!force&&Date.now()-lastPulse<1800))return;
   lastPulse=Date.now();
   const status=stop||cur?.label||"Đang chuẩn bị";
   document.getElementById("state").textContent="X #"+job+" · "+status+" · "+ids.size+" ID · "+issued.size+" link đã gửi";
   const source={blocks:ids.size,candidates:issued.size,status,study:{cur,summary,time:lastPulse,start:t0,stop,events:evidence.slice(-120),total:evidence.length}};
   const state=await request({cmd:"partnerPulse",source,ended});
   if(!state||state.inactive||state.id!==job)finished=true;
 }
 async function closeTab(){
   if(!tab)return;
   const t=await chrome.tabs.get(tab).catch(()=>null);
   if(t&&!t.active&&!Invite.xTabAccess(t)&&(t.pendingUrl||t.url)===here)await chrome.tabs.remove(tab).catch(()=>{});
   tab=null;
 }
 const filter={urls:["https://x.com/*","https://www.x.com/*"],types:["main_frame","xmlhttprequest"]};
 chrome.webRequest.onCompleted.addListener(d=>{
   if(d.tabId!==tab||!h)return;
   const name=d.type==="main_frame"?"page":d.url.match(/\/(SearchTimeline|TweetDetail|TweetResultByRestId|Viewer)(?:[?/]|$)/)?.[1]||"other";
   const code=d.statusCode,k=name+" "+code;h[k]=(h[k]||0)+1;
   if(code===429)stop="X HTTP 429 · "+name;
   if((code===401||code===403)&&name!=="other")stop="X HTTP "+code+" · "+name;
 },filter);
 async function collect(rows,task){
   const posts=[],items=[];
   for(const r of rows){
     const day=r.day,eligible=day>=first&&day<=last;
     const key=cur.idx+":"+r.id;
     if(!seen.has(key)){
       ids.add(r.id);seen.add(key);cur.n++;
       cur.min=!cur.min||day<cur.min?day:cur.min;cur.max=!cur.max||day>cur.max?day:cur.max;
       if(eligible){cur.okAge++;cur.firstAge??=Date.now()-cur.start;posts.push({id:r.id,date:day})}
       else if(day>last)cur.newer++;else cur.older++;
     }
     const urls=eligible?r.urls:[];
     const via=r.via||"dom";
     const signature=key+"|"+via+"|"+urls.join(",");
     if(seen.has(signature))continue;
     seen.add(signature);
     if(eligible){
       const hashes=await Promise.all(urls.map(digest));
       evidence.push([evidence.length,cur.idx,Date.now(),r.id,day,hashes,r.views,r.shares,r.replies,r.reply,r.lang,via]);
       if(!reading.has(key+via)){cur[via]=(cur[via]||0)+1;reading.set(key+via,true)}
       if(!PLAN.experiment&&task.arm!=="D"&&r.replies>0&&urls.length&&!scheduled.has(r.path)){
         scheduled.add(r.path);
         extra.push({path:r.path,kind:"thread",arm:"D",block:task.block,sec:20});
       }
       for(const url of urls){
         if(issued.has(url))continue;
         issued.add(url);items.push({url,date:day,from:"X"});
       }
     }
   }
   if(posts.length)await request({cmd:"seenX",posts,child:!!task.path});
   if(items.length){
     const res=await request({cmd:"discover",items,origin:"agent",term:task.term||"url"});
     if(res.inactive)finished=true;
     cur.sent+=items.length;
   }
 }
 async function read(task){
   const {arm,block,kind,sec}=task;
   const url=task.path?"https://x.com"+task.path:"https://x.com/search?f=live&q="+encodeURIComponent(task.q);
   here=url;h={};
   cur={idx:summary.length,arm,block,kind,label:arm+" · "+kind+" · "+block,start:Date.now(),n:0,okAge:0,newer:0,older:0,sent:0,http:h,state:'reading'};
   await report(true);if(finished||stop)return;
   const t=await chrome.tabs.create({windowId:home.windowId,url:"about:blank",active:false});
   tab=t.id;here="about:blank";
   if(t.active){tab=null;cur.state="yielded";cur.ms=Date.now()-cur.start;summary.push(cur);await report(true);return}
   const target={tabId:tab};
   try{
     here=url;
     await chrome.tabs.update(tab,{url});
     if(PLAN.experiment)void observeNetwork(tab,url);
     let ready=false,at=Date.now(),prev="",samples=0;
     while(!finished&&!stop&&Date.now()-cur.start<sec*1000){
       await wait(850);
       if(stop||finished)break;
       await report();
       if(finished||stop)break;
       const info=await chrome.tabs.get(tab).catch(()=>null);
       if(!info||info.active){cur.state="yielded";cur.yieldReason=info?"active":"closed";tab=null;break}
       if(Invite.xTabAccess(info)||/\/(login|i\/flow\/login|checkpoint)(?:[/?]|$)/.test(info.pendingUrl||info.url||"")){stop="X yêu cầu đăng nhập hoặc xác minh";break}
       if(!info.url||info.url==="about:blank")continue;
       if(info.url!==here){
         const v=new URL(info.url);
         if(Invite.source(info.url)!=="X"||(task.path?v.pathname!==task.path:v.pathname!=="/search"||v.searchParams.get("q")!==task.q)){stop="Tab chuyển trang";break}
         here=info.url;
       }
       if(!ready){
         if(PLAN.experiment)await observeNetwork(tab,here);
         await chrome.scripting.executeScript({target,files:["core.js",...(PLAN.readerFile?[PLAN.readerFile]:[])],injectImmediately:true});
         if(PLAN.experiment)await chrome.scripting.executeScript({target,func:observePublic,args:[task.term!=="pass"],injectImmediately:true});
         ready=true;
       }
       const result=await chrome.scripting.executeScript({target,func:sample,args:[true,task.term!=="pass"],injectImmediately:true});
       const page=result[0]?.result;
       if(!page)continue;
       cur.scroll=Math.max(cur.scroll||0, Math.round(page.y||0));
       if(page.stop){stop=page.stop;break}
       if(stop||finished)break;
       if(PLAN.experiment){
         const network=(await chrome.scripting.executeScript({target,world:"MAIN",func:xPublic,args:["get",here],injectImmediately:true}).catch(()=>[]))[0]?.result;
         if(network?.limit){stop="X giới hạn truy cập";break}
         const missed=(await chrome.scripting.executeScript({target,func:()=>{const b=globalThis.kvcObserved;if(!b)return [];const a=[...b.values()];b.clear();return a},injectImmediately:true}).catch(()=>[]))[0]?.result||[];
         if(stop||finished)break;
         cur.responses=network?.responses||0;
         const rows=(network?.rows||[]).filter(r=>/^\d{15,22}$/.test(r.id)&&/^\/\w+\/status\/\d+$/.test(r.path)&&r.day>=first&&r.day<=last&&Array.isArray(r.urls));
         for(const r of rows){r.urls=r.urls.map(u=>Invite.parse(u)).filter(v=>v&&!v.short).map(v=>v.url);r.via="net"}
         if(rows.length){at=Date.now();await collect(rows,task)}
         if(missed.length)await collect(missed,task);
       }
       if(page.rows.length){
         const sig=page.rows.map(r=>r.id).join(",");
         if(prev!==sig){at=Date.now();prev=sig}
         cur.first??=Date.now()-cur.start;
         await collect(page.rows,task);
         samples++;
         if(!task.path&&samples>1&&page.rows.every(r=>r.day<first)){cur.state="past";break}
       }
       if(page.empty&&!cur.n){cur.state="empty";break}
       if(page.err&&Date.now()-at>6000){cur.state="error";break}
       if(Date.now()-at>12000&&!page.loading&&cur.n){cur.state="end";break}
       if(!cur.n&&Date.now()-at>22000){cur.state="no DOM";break}
     }
     if(cur.state==="reading")cur.state=stop?"access":finished?"interrupted":cur.n?"window":"no DOM";
   }catch(e){cur.state="tab error";if(!finished&&!stop)cur.error=e.name}
   finally{
     cur.ms=Date.now()-cur.start;
     await closeTab();summary.push(cur);await report(true);
   }
 }
 try{
   await report(true);
   if(!finished&&(await chrome.tabs.query({url:["https://x.com/account/access*","https://www.x.com/account/access*"]})).some(t=>!t.incognito&&Invite.xTabAccess(t)))stop="X đang yêu cầu xác minh";
   for(const task of tasks){
     if(finished||stop)break;
     if(PLAN.experiment&&task.path)continue;
     await read(task);
     if(finished||stop)break;
     if(failedReads(summary)){stop="Ba lượt liên tiếp không đọc được giao diện X";break}
     await wait(1600);
   }
   while(!PLAN.experiment&&extra.length&&!finished&&!stop){
     const task=extra.shift();
     if(!tasks.some(x=>x.path===task.path))await read(task);
     await wait(1600);
   }
 }catch(e){stop=stop||("Lỗi phiên đo "+e.name)}
 finally{
   await closeTab();
   if(!finished)await report(true,true).catch(()=>{});
   port.disconnect();window.close();
 }
})();
