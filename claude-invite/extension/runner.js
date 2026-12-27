(() => {
  "use strict";
  const rpc=window.InviteDB;
  if(!rpc||chrome.extension.inIncognitoContext)return;
  const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
  const jitter=(min,spread)=>min+Math.floor(Math.random()*spread);
  const retrySeconds=attempt=>attempt===1?jitter(5,3):jitter(12,5);
  let session=null,working=false,checking=false,finished=false;
  const alive=s=>s===session&&!finished;
  const network=name=>name==="Reddit"?"Không kết nối được Reddit. Kiểm tra mạng hoặc VPN":"Không kết nối được "+name;
  let nextRule=1000;
  async function lighten(r){
    const id=nextRule++;
    try{
      await chrome.declarativeNetRequest.updateSessionRules({addRules:[{
        id,priority:1,action:{type:"block"},
        condition:{tabIds:[r.id],resourceTypes:["image","media","font"],
          initiatorDomains:["x.com","twitter.com","facebook.com","reddit.com"]}
      }]});
      r.rule=id;
      if(r.closed)release(r);
    }catch{ /* A rule limit must not interrupt reading the document. */ }
  }
  function release(r){
    if(r.rule==null)return;
    chrome.declarativeNetRequest.updateSessionRules({removeRuleIds:[r.rule]}).catch(()=>{});
    r.rule=null;
  }
  // This cache is local to the panel. Only reuse a complete read with a known
  // positive reply count, the same filters, and a matching number of replies.
  const readThreads=new Map();
  function cacheKey(s,url,count){
    return JSON.stringify([url,count,s.cutoff,s.cfg.unknownDates,s.cfg.more,s.cfg.wideX??s.cfg.wide]);
  }
  function query(name,i){
    if(name==="Facebook")return "https://www.facebook.com/search/posts/?q="+encodeURIComponent("Claude guest pass");
    return Invite.redditSearch(i);
  }
  // Keep every reader in the background, even when X stalls. Creating a
  // separate unfocused window can still cover the user's desktop.
  async function sourceTab(s,r,url){
    const panel=await chrome.tabs.getCurrent?.();
    if(!alive(s)||r.closed)return null;
    if(r.name==="X")s.sources.X.background=true;
    return chrome.tabs.create({url,active:false,...(panel?{windowId:panel.windowId}:{})});
  }
  async function closeReader(s,r){
    if(!r||r.closed)return;
    if(r.trace?.result==="reading"){
      finishTrace(r,"interrupted");
      const range=!r.child&&s.sources.X.ranges?.[r.trace.number-1];
      if(range?.result==="reading")range.result="interrupted";
    }
    r.closed=true;
    s.readers.delete(r.name+(r.child?"-post":""));
    release(r);
    r.port?.disconnect();
    if(r.id!=null&&!r.keepTab){
      const tab=await chrome.tabs.get(r.id).catch(()=>null);
      if(tab&&!tab.active&&!Invite.xTabAccess(tab)&&(!tab.pendingUrl||tab.pendingUrl===r.url||tab.pendingUrl==="about:blank")&&
        (tab.url===r.url||tab.pendingUrl===r.url||(!r.navigated&&(!tab.url||tab.url==="about:blank"))))
        await chrome.tabs.remove(r.id).catch(()=>{});
    }
  }
  function halt(){
    const s=session;session=null;
    if(!s)return;
    for(const r of s.readers.values())closeReader(s,r);
    if(s.cfg.engine==="headless")disconnectNative();
  }
  function fresh(s,name){
    const c=s.cursor[name];
    return !c.disabled&&!c.ended;
  }
  function eligible(s,v,name){
    if(name==="X")return !!v.date&&v.date<=s.xCutoff;
    return v.date?(!s.cutoff||v.date<=s.cutoff):s.cfg.unknownDates;
  }
  // Only fixed operation names and status counts leave the webRequest callback.
  function operation(details){
    if(details.type==="main_frame")return "document";
    const path=(details.url||"").split("?")[0];
    const name=path.match(/\/(SearchTimeline|TweetDetail|TweetResultByRestId|UserByScreenName|UserByRestId|HomeTimeline|Viewer|NotificationsTimeline|Bookmarks|SimilarPosts|TweetResultById)\/?$/);
    if(name)return name[1];
    if(path.includes("/graphql/"))return "graphql";
    if(path.includes("/badge_count/"))return "badge";
    if(path.includes("/notifications/"))return "notifications";
    if(path.includes("/jot/"))return "jot";
    if(path.includes("/i/api/"))return "api";
    return "other";
  }
  function recordNetwork(details,code){
    if(!session)return;
    const r=[...session.readers.values()].find(t=>t.name==="X"&&t.id===details.tabId);
    if(!r?.trace)return;
    const op=operation(details);
    const key=op+" "+code;
    const t=r.trace;
    // One main document per reader. The navigation timing fallback below
    // can arrive before webRequest completes for the same document.
    t.http[key]=op==="document"?1:(t.http[key]||0)+1;
    if(code===429)t.limit=op;
    return r;
  }
  function finishTrace(r,result,error){
    const t=r.trace;
    t.result=result;
    t.elapsedMs=Date.now()-t.start;
    if(error)t.error=error;
  }
  function complete(s,r,error,issue,replies){
    if(r.closed||!alive(s))return;
    const {name,child}=r,c=s.cursor[name],st=s.sources[name];
    if(r.trace)finishTrace(r,error==="Không có kết quả"?"empty":issue||(error?"error":"read"),error);
    const blank=name==="X"&&!child&&(issue==="markup"||error?.includes("cấu trúc bài viết"));
    if(name==="X"&&!child&&st.ranges?.[c.index]){
      st.ranges[c.index].result=error==="Không có kết quả"?"empty":issue|| (error?"error":"read");
      if(issue==="partial"){
        st.lastError=error;
        (st.partialRounds??=[]).push(c.index+1);
      }
    }
    closeReader(s,r);
    if(!child&&!blank&&(!error||error==="Không có kết quả"))c.emptySearches=0;
    if(issue==="access"){
      // Login, verification and rate limits apply to the entire source.
      if(name==="X"&&c.queue.length)st.skipped=(st.skipped||0)+c.queue.length;
      c.disabled=true;c.queue=[];c.meta={};c.inner=0;
      st.queuedPosts=0;st.status=error;st.lastError=error;st.blocked=true;
      closeReader(s,s.readers.get(name));
      closeReader(s,s.readers.get(name+"-post"));
    }else if(child){
      const meta=c.meta?.[r.url];
      if(name==="X"&&!error)(c.readPosts??=[]).push(r.url);
      if(name==="X"&&s.cfg.xPlan===5){
        const id=r.url.split("/").pop();
        (c.verified??={})[id]=!error&&!r.resumed&&!r.dropped&&replies>0&&replies===meta?.count?replies:0;
      }
      if(name==="X"&&!r.dropped&&!error&&replies>0&&replies===meta?.count&&!r.resumed){
        readThreads.set(cacheKey(s,r.url,replies),Date.now()+3600000);
        if(readThreads.size>500)readThreads.delete(readThreads.keys().next().value);
      }
      if(c.meta)delete c.meta[r.url];
      if(c.queue[0]===r.url)c.queue.shift();
      c.inner=0;
      st.posts=(st.posts||0)+1;
      if(name==="X")c.childNext=Date.now()+jitter(1000,1750);
      c.emptyPosts=name==="X"&&issue==="markup"?(c.emptyPosts||0)+1:0;
      if(error){
        st.failed=(st.failed||0)+1;
        st.lastError=error;
        st.status="Bỏ qua một bài · "+error;
        c.childNext=Date.now()+(name==="X"?jitter(3000,2500):3000);
        if(c.emptyPosts>=3){
          c.stopPosts=true;
          st.skipped=c.queue.length;
          c.queue=[];c.meta={};
          st.lastError="Dừng đọc bình luận sau 3 bài liên tiếp không hiện nội dung";
          st.status=st.lastError;
        }
      }else if(c.ended&&!c.queue.length)st.status="Đã đọc hết nội dung tải được";
      st.queuedPosts=c.queue.length;
    }else if(issue==="transient"&&(c.attempt||0)<2){
      c.attempt=(c.attempt||0)+1;
      const seconds=name==="X"?retrySeconds(c.attempt):(c.attempt===1?5:12);
      c.next=Date.now()+seconds*1000;
      st.status=error+" · Thử lại "+c.attempt+"/2 sau "+seconds+" giây";
      st.lastError=error;
    }else if(issue==="transient"){
      c.ended=true;
      st.status=error+" · Đã thử lại 2 lần";
      st.lastError=error;
    }else if(name==="Reddit"&&c.index+1<Invite.redditModes.length&&
             (!error||error==="Không có kết quả"||error.includes("cấu trúc bài viết"))){
      c.index++;c.y=0;c.attempt=0;c.next=Date.now()+2000;
      st.status=(error||"Đã đọc xong")+" · Chờ lượt tiếp";
    }else if(blank){
      // A single unreadable results page says nothing about the other periods.
      // Keep already queued comments and track feed errors independently.
      c.emptySearches=(c.emptySearches||0)+1;
      st.blankRounds??=[];
      st.blankRounds.push(c.index+1);
      st.searchError="Lượt "+(c.index+1)+" · "+error;
      if(c.emptySearches>=3||c.index+1>=s.xRounds.length){
        c.ended=true;
        if(c.emptySearches>=3)st.searchError="Dừng tìm trên X sau 3 lượt liên tiếp không đọc được bài";
        st.status=st.searchError+(c.queue.length?" · Đọc tiếp bình luận đã xếp hàng":"");
      }else{
        const seconds=retrySeconds(c.emptySearches);
        c.index++;c.y=0;c.attempt=0;c.next=Date.now()+seconds*1000;
        st.status=st.searchError+" · Chuyển lượt sau "+seconds+" giây";
      }
    }else if(error&&error!=="Không có kết quả"&&issue!=="partial"){
      c.disabled=true;c.queue=[];st.status=error;
      closeReader(s,s.readers.get(name+"-post"));
    }else if(name==="X"&&c.index+1<s.xRounds.length){
      c.index++;c.y=0;c.attempt=0;c.next=Date.now()+jitter(3000,2500);
      st.status=(issue==="partial"?"Chưa đọc hết lượt ":"Đã đọc xong lượt ")+c.index+", chờ lượt tiếp";
    }else{
      c.ended=true;
      st.status=c.queue.length?"Đang đọc bình luận":error||"Đã đọc hết nội dung tải được";
    }
  }
  function stopForAccess(s,r,tab){
    const reason=r.name==="X"&&Invite.xTabAccess(tab);
    if(!reason)return false;
    r.keepTab=true;
    complete(s,r,reason,"access");
    return true;
  }
  async function disconnected(s,r,fallback){
    // Chrome may disconnect the old document before committing the new URL.
    if(r.name==="X"&&r.id!=null){
      for(const delay of [0,300]){
        if(delay)await wait(delay);
        if(!alive(s)||r.closed)return;
        const tab=await chrome.tabs.get(r.id).catch(()=>null);
        if(!tab)return complete(s,r,"Tab nguồn đã đóng");
        if(stopForAccess(s,r,tab))return;
      }
    }
    complete(s,r,fallback);
  }
  chrome.tabs.onUpdated.addListener((id,change,tab)=>{
    if(!session||!change.url)return;
    const r=[...session.readers.values()].find(reader=>reader.id===id);
    if(r)stopForAccess(session,r,tab);
  });
  chrome.tabs.onActivated?.addListener(({tabId})=>{
    if(!session)return;
    const r=[...session.readers.values()].find(reader=>reader.id===tabId);
    if(!r)return;
    r.keepTab=true;
    complete(session,r,"Đã nhường tab cho người dùng","partial");
  });
  function onData(s,r,msg){
    if(!alive(s)||r.closed)return;
    const c=s.cursor[r.name],st=s.sources[r.name];
    if(r.trace&&msg.page){
      r.trace.hidden=!!msg.page.hidden;
      r.trace.hasArticle=!!msg.page.hasArticle;
      r.trace.loading=!!msg.page.loading;
    }
    if(msg.issue==="access"&&msg.keepTab)r.keepTab=true;
    if(msg.error||msg.done)return complete(s,r,msg.error,msg.issue,msg.replies);
    if("position" in msg){
      r.advanced=true;c[r.child?"inner":"y"]=msg.position;
      if(r.child&&r.trace&&Number.isInteger(msg.replies)){
        if(msg.replies>(r.trace.replies||0))r.at=Date.now();
        r.trace.replies=msg.replies;
        r.trace.loading=!!msg.loading;
        r.trace.hidden=!!msg.hidden;
      }
      return;
    }
    if(msg.kind!==r.name)return;
    const links=[];
    const span=r.name==="X"?st.ranges?.[r.roundId]:null;
    // Keep IDs out of periodic progress snapshots. A post seen in a previous
    // job may have been edited, so still inspect its current links.
    if(span&&msg.observed?.length){
      const posts=msg.observed.filter(v=>eligible(s,v,"X"));
      if(posts.length){
        s.writing++;
        rpc({cmd:"seenX",job:s.id,posts,child:r.child}).then(reply=>{
          if(reply?.previous)span.previous=(span.previous||0)+reply.previous;
        }).catch(()=>{st.historyError=true}).finally(()=>s.writing--);
      }
    }
    if(span){
      span.candidates=(span.candidates||0)+msg.list.length;
      if(r.child)span.replyBlocks=(span.replyBlocks||0)+msg.read;
    }
    for(const v of msg.list){
      if(!eligible(s,v,r.name)){r.dropped=true;st.filtered=(st.filtered||0)+1;continue}
      const prior=s.links.get(v.url);
      const first=prior?.date;
      const posts=prior?.posts??new Map();
      if(r.name==="X"&&v.id&&!posts.has(v.id)){
        posts.set(v.id,{date:v.date,round:r.roundId,evidence:v.evidence});
        if(span)span.postLinks=(span.postLinks||0)+1;
      }
      if(first!==undefined&&((r.name==="X"&&s.cfg.xPlan===5)||!v.date||first&&first<=v.date)){
        if(span)span.repeated=(span.repeated||0)+1;
        st.repeated=(st.repeated||0)+1;continue;
      }
      s.links.set(v.url,{date:v.date||"",posts});
      if(r.name==="X"&&s.skipX.has(v.url)){
        st.excluded=(st.excluded||0)+1;
        if(span)span.excluded=(span.excluded||0)+1;
        continue;
      }
      links.push({url:v.url,date:v.date,from:r.name});
    }
    st.blocks+=msg.read;st.candidates+=msg.list.length;
    if(r.trace&&msg.read){
      r.trace.firstMs??=Date.now()-r.trace.start;
      r.trace.blocks+=msg.read;
    }
    if(r.name==="X"&&!r.child){
      if(msg.read||links.length)r.at=Date.now();
      const range=st.ranges[c.index];
      range.blocks+=msg.read;
      range.passed+=links.length;
    }
    if(msg.ignored)st.ignored=(st.ignored||0)+msg.ignored;
    if(msg.cards)st.cards=(st.cards||0)+msg.cards;
    if(!c.ended&&!(c.next>Date.now()))st.status="Đang đọc";
    for(const v of c.stopPosts||r.child?[]:msg.threads){
      const url=Invite.thread(v.url,r.name);
      if(!url||!eligible(s,v,r.name)||c.seen.includes(url)||c.queue.includes(url))continue;
      let position=c.queue.length;
      if(r.name==="X"){
        const id=url.split("/").pop();
        if(s.queuedIds.has(id))continue;
        if(v.count>0&&(s.verifiedX[id]===v.count||readThreads.get(cacheKey(s,url,v.count))>Date.now())){
          if(!s.cached.has(url)){s.cached.add(url);st.cached=(st.cached||0)+1}
          continue;
        }
        c.meta??={};
        s.queuedIds.add(id);
        // A known link in the post tells us nothing about new replies.
        // Defer this thread, but retain it until the replies are actually read.
        const knownOnly=s.cfg.recheckX===false&&v.urls?.length>0&&v.urls.every(u=>s.skipX.has(u));
        const prior=!!(s.previousX.has(id)||knownOnly);
        if(knownOnly)st.deferred=(st.deferred||0)+1;
        if(!prior){
          // Keep an active or partially read thread at the head.
          const start=s.readers.has("X-post")||c.inner>0?1:0;
          const old=c.queue.findIndex((u,i)=>i>=start&&c.meta[u]?.prior);
          if(old>=0)position=old;
        }
        c.meta[url]={term:r.term,count:v.count,prior,knownOnly,roundId:r.roundId};
        if(s.previousX.has(id))st.revisited=(st.revisited||0)+1;
      }
      if(r.name!=="X"&&c.queue.length>=70)continue;
      c.queue.splice(position,0,url);c.seen.push(url);
      if(r.name!=="X"&&c.seen.length>120)c.seen.shift();
    }
    st.queuedPosts=c.queue.length;
    for(let n=0;n<links.length;n+=200){
      s.writing++;
      const items=links.slice(n,n+200);
      // A stop can arrive before the next pulse, even between two batches.
      const xStats=r.name==="X"?{blocks:st.blocks,excluded:st.excluded||0,filtered:st.filtered||0,repeated:st.repeated||0,
        candidates:st.candidates-(links.length-n-items.length)}:undefined;
      rpc({cmd:"discover",job:s.id,term:r.term,roundId:r.roundId,items,xStats}).catch(()=>{if(alive(s))halt()}).finally(()=>s.writing--);
    }
  }
  async function openReader(s,name,child=false){
    const c=s.cursor[name],st=s.sources[name];
    const round=!child&&name==="X"?s.xRounds[c.index]:null;
    const url=child?Invite.thread(c.queue[0],name):round?.url||query(name,c.index);
    if(!url){if(child)c.queue.shift();return}
    const r={name,url,child,at:Date.now(),term:round?.term||c.meta?.[url]?.term,resumed:child&&c.inner>0};
    if(name==="X"){
      r.roundId=child?c.meta?.[url]?.roundId:c.index;
      const log=st.diagnostics??={search:[],thread:[]};
      const history=child?log.thread:log.search;
      // Keep all search attempts and a short rolling trail of thread reads
      // to avoid growing the native messaging payload with the comment queue.
      if(child&&history.length>=16)history.shift();
      r.trace={start:r.at,number:child?(st.posts||0)+1:c.index+1,result:"reading",blocks:0,http:{}};
      history.push(r.trace);
    }
    // Space search and thread navigations, including after resume.
    if(name==="X")c.openAfter=r.at+jitter(1500,2000);
    if(round){
      st.totalRounds=s.xRounds.length;
      st.ranges??={};
      const {since,until,term,replies,variant}=round;
      const range=st.ranges[c.index]??={since,until,term,replies,variant,blocks:0,passed:0};
      range.result="reading";
      st.term=round.term;st.replies=round.replies;st.round=c.index+1;
      st.searches??={};
      if(!c.attempt&&!c.y)st.searches[r.term]=(st.searches[r.term]||0)+1;
    }
    s.readers.set(name+(child?"-post":""),r);
    if(!child)st.status=c.attempt?"Đang thử lại "+c.attempt+"/2":name==="Reddit"?"Đang kiểm tra kết nối":"Đang mở trang";
    if(!child&&name==="Reddit"){
      const [type,sort]=Invite.redditModes[c.index];
      st.page=(type==="posts"?"Bài viết":"Bình luận")+(sort==="new"?" mới nhất":" liên quan");
    }
    try{
      if(name==="X"&&!s.checkedAccess){
        const url=["https://x.com/account/access*","https://www.x.com/account/access*","https://twitter.com/account/access*"];
        const open=await chrome.tabs.query({url});
        if(!alive(s)||r.closed)return;
        s.checkedAccess=true;
        if(open.some(t=>!t.incognito&&Invite.xTabAccess(t)))
          return complete(s,r,"X đang mở trang xác minh. Hoàn tất và đóng tab xác minh trước khi tìm lại","access");
      }
      const light=s.cfg.light!==false;
      const tab=await sourceTab(s,r,light?"about:blank":url);
      if(!tab)return;
      r.id=tab.id;
      r.navigated=!light;
      if(!alive(s)||r.closed){
        const t=await chrome.tabs.get(r.id).catch(()=>null);
        if(t&&!t.active&&!Invite.xTabAccess(t)&&(!t.pendingUrl||t.pendingUrl===url||t.pendingUrl==="about:blank")&&
          (t.url===url||t.pendingUrl===url||(light&&(!t.url||t.url==="about:blank"))))await chrome.tabs.remove(r.id).catch(()=>{});
        return;
      }
      if(light){
        await lighten(r);
        if(!alive(s)||r.closed)return;
        const t=await chrome.tabs.get(r.id);
        if(t.active||(t.pendingUrl||t.url)&&(t.pendingUrl||t.url)!=="about:blank")return complete(s,r,"Tab đã được sử dụng");
        await chrome.tabs.update(r.id,{url});
        r.navigated=true;
      }
      // Read only our tab, after the destination has loaded and passed a network check.
      let ready=false;
      for(let n=0;n<(child?32:60);n++){
        await wait(500);
        if(!alive(s)||r.closed)return;
        const t=await chrome.tabs.get(r.id).catch(()=>null);
        if(!t)return complete(s,r,"Tab nguồn đã đóng");
        if(stopForAccess(s,r,t))return;
        if(t.active){r.keepTab=true;return complete(s,r,"Tab đã được sử dụng","partial")}
        if(t.status!=="complete"){
          if(n===15&&!child)st.status="Trang tải chậm, đang đợi nội dung";
          if(n<3||n%3!==0||Invite.source(t.url)!==name)continue;
          // The feed can already be usable while an unrelated subresource is slow.
          const doc=await chrome.scripting.executeScript({target:{tabId:r.id},injectImmediately:true,
            func:()=>document.readyState!=="loading"&&!!document.body}).catch(()=>null);
          if(!doc?.[0]?.result)continue;
        }
        if(!t.url||Invite.source(t.url)!==name)return complete(s,r,network(name));
        ready=true;break;
      }
      if(!ready)return complete(s,r,network(name)+" · Hết thời gian chờ","transient");
      if(r.trace)r.trace.readyMs=Date.now()-r.trace.start;
      const target={tabId:r.id};
      const [{result:probe}]=await chrome.scripting.executeScript({target,injectImmediately:true,func:()=>{
        const nav=performance.getEntriesByType("navigation")[0];
        const status=nav?.responseStatus||0;
        const text=(document.body?.innerText||"").slice(0,1800);
        if(status===429)return {status,error:"Bị giới hạn truy cập",issue:"access"};
        if(status===401||/\/(?:login|checkpoint|i\/flow\/login)(?:[/.]|$)/.test(location.pathname))return {status,error:"Cần đăng nhập hoặc xác minh",issue:"access"};
        if(status===403||/blocked by network security|access denied|verify you are human|just a moment|you.ve been blocked/i.test(text))return {status,error:"Bị chặn hoặc cần xác minh",issue:"access"};
        if(status>=400)return {status,error:"Lỗi HTTP "+status,issue:[408,502,503,504].includes(status)?"transient":""};
        return {status};
      }});
      if(!alive(s)||r.closed)return;
      if(r.trace&&probe?.status)recordNetwork({tabId:r.id,type:"main_frame"},probe.status);
      if(probe?.error)return complete(s,r,probe.error+(name==="Reddit"&&probe.issue==="access"?" · Bỏ qua Reddit":""),probe.issue);
      await chrome.scripting.executeScript({target,files:["core.js","scan.js"],injectImmediately:true});
      if(!alive(s)||r.closed)return;
      r.port=chrome.tabs.connect(r.id,{name:"invite-watch"});
      r.port.onMessage.addListener(m=>{
        onData(s,r,m);
        // A hidden panel's interval may run only once a minute. Real reader
        // events can still checkpoint the cursor without another poll timer.
        if(alive(s)&&Date.now()-s.lastPulse>15000)void tick();
      });
      r.port.onDisconnect.addListener(()=>{void chrome.runtime.lastError;disconnected(s,r,"Tab đã đóng hoặc chuyển trang")});
      const expected=child&&name==="X"?c.meta?.[url]?.count:null;
      if(r.trace&&expected>0)r.trace.expected=expected;
      r.port.postMessage({kind:name,child,expected,scroll:true,position:child?c.inner:c.y,
        referralSearch:round?.term==="url",discovery:s.cfg.xPlan===5,threads:s.cfg.threads&&!c.stopPosts,more:s.cfg.more,
        wide:name==="X"?(s.cfg.wideX??s.cfg.wide):s.cfg.wide});
      if(!child)st.status="Đã kết nối, chờ bài";
    }catch{await disconnected(s,r,network(name))}
  }
  // X may return a rate limit while loading more posts after the page loaded.
  const xRequests={urls:["https://x.com/*","https://www.x.com/*","https://twitter.com/*"],types:["main_frame","xmlhttprequest"]};
  chrome.webRequest.onCompleted?.addListener(details=>{
    const r=recordNetwork(details,details.statusCode);
    if(r&&details.statusCode===429)complete(session,r,"X giới hạn truy cập (HTTP 429)","access");
  },xRequests);
  chrome.webRequest.onErrorOccurred.addListener(details=>{
    if(details.error!=="net::ERR_ABORTED")recordNetwork(details,/^net::ERR_[A-Z_0-9]+$/.test(details.error)?details.error.slice(5):"failed");
  },xRequests);
  chrome.webRequest.onErrorOccurred.addListener(details=>{
    if(!session||details.frameId!==0||details.error==="net::ERR_ABORTED")return;
    const r=[...session.readers.values()].find(r=>r.id===details.tabId);
    const transient=/^net::ERR_(?:CONNECTION_TIMED_OUT|TIMED_OUT|CONNECTION_RESET|NETWORK_CHANGED)$/.test(details.error);
    if(r)complete(session,r,network(r.name)+" · "+details.error.replace(/^net::/,""),transient?"transient":"");
  },{urls:["https://www.reddit.com/*","https://x.com/*","https://www.facebook.com/*"],types:["main_frame"]});
  function adjustSearch(s,feedback){
    const c=s.cursor.X,i=c.index;
    const ranges=s.sources.X.ranges,prev=ranges?.[i-1];
    if(feedback.yieldRound!==i-1||feedback.added!==0||feedback.awaiting!==0||s.writing||
       !prev?.candidates||prev.result!=="read"||ranges[i]||c.ended||c.disabled||c.y||c.moves?.[i]!=null)return;
    // Promote an unstarted reply search from a less repeated date range.
    // Keep the rest of the queue, including the displaced search, intact.
    // Keep the paired query on the same dates even after a duplicate-only read.
    const next=s.xRounds[i];
    if(s.cfg.replyFirst&&next?.variant==="referral"&&
       (next.replies||prev.replies&&next.since===prev.since&&next.until===prev.until))return;
    const preferred=prev.term==="url"?"pass":"url";
    let best=i,cost=Infinity;
    for(let n=i;n<s.xRounds.length;n++){
      const r=s.xRounds[n];
      if((!r.replies&&!(s.cfg.fieldTest&&preferred==="pass"))||
         (r.variant!==preferred&&!(s.cfg.fieldTest&&preferred==="url"&&r.variant==="referral"))||r.until===prev.until||
         r.until<=Invite.cutoff(s.cfg.months+6,s.started))continue;
      let repeat=0;
      for(const prior of Object.values(ranges)){
        if(prior.result!=="read"||prior.until<=r.since||prior.since>=r.until)continue;
        repeat+=((prior.excluded||0)+(prior.repeated||0))/Math.max(1,prior.candidates||0)
          +(prior.previous||0)/Math.max(1,prior.blocks+(prior.replyBlocks||0));
      }
      if(repeat<cost){best=n;cost=repeat}
      if(!cost)break;
    }
    if(best!==i){
      (c.moves??={})[i]=best;
      [s.xRounds[i],s.xRounds[best]]=[s.xRounds[best],s.xRounds[i]];
    }
  }
  function scan(s){
    for(const r of s.readers.values()){
      if(Date.now()-r.at>(r.child?45000:150000)){
        if(r.name==="X")complete(s,r,"Chưa đọc xong trang trước khi hết thời gian chờ",r.port?"partial":"transient");
        else complete(s,r,r.port?null:"Hết thời gian chờ",r.port?"":"transient");
      }
    }
    for(const name of s.cfg.sources){
      const c=s.cursor[name];
      // A thread owns its original roundId. It need not hold the next
      // search open. Keep the shared navigation delay and one tab per role.
      if(fresh(s,name)&&!s.readers.has(name)&&!(c.next>Date.now())&&!(c.openAfter>Date.now()))openReader(s,name);
    }
    if(![...s.readers.values()].some(r=>r.child)){
      const names=s.cfg.sources;
      for(let i=0;i<names.length;i++){
        const name=names[s.rotate++%names.length];
        const c=s.cursor[name];
        if(name==="X"&&s.cfg.xPlan===5&&!c.ended){
          const main=s.readers.get(name);
          const meta=c.meta?.[c.queue[0]];
          if(main&&!main.advanced)continue;
          if(main&&!c.inner&&meta?.knownOnly&&meta.roundId===c.index)continue;
        }
        if(c.queue.length&&!c.disabled&&!(c.childNext>Date.now())&&!(c.openAfter>Date.now())&&
            (c.ended||s.readers.get(name)?.port||((name==="X"||c.emptySearches)&&c.next>Date.now()))){openReader(s,name,true);break}
      }
    }
  }
  async function step(s){
    if(checking||!alive(s))return;
    checking=true;
    let advance=false;
    try{
      const task=s.cfg.partner?{}:await rpc({cmd:"next",job:s.id});
      if(!alive(s)||task.inactive||task.busy)return;
      if(!task.id){
        if(s.cfg.sources&&!s.readers.size&&!s.writing&&s.cfg.sources.every(n=>!fresh(s,n)&&!s.cursor[n].queue.length)){
          const bad=s.cfg.sources.every(n=>!s.sources[n].blocks&&!s.sources[n].candidates);
          const hasErrors=s.cfg.sources.some(n=>s.cursor[n].disabled||s.cursor[n].attempt||s.sources[n].lastError||s.sources[n].searchError);
          const only=s.cfg.sources.length===1&&s.sources[s.cfg.sources[0]];
          const reason=only?.blocked?only.status:only&&s.cursor.X?.emptySearches>=3?s.sources.X.searchError:
            !hasErrors?"Đã đọc hết nội dung tải được":bad?"Không đọc được nguồn nào, xem chi tiết từng nguồn":"Đã xử lý các link tìm được. Một số nguồn gặp lỗi";
          await rpc({cmd:"control",job:s.id,action:"fail",reason,sources:s.sources});
        }
        return;
      }
      s.current=task.id;
      let res;
      const grant={job:s.id,id:task.id,url:task.url,claim:task.claim};
      if(task.claim&&s.cfg.engine!=="dedicated"){
        if(await rpc({cmd:"launch",...grant})!==true||!alive(s))return;
      }
      if(s.cfg.engine==="headless")res=await nativeCheck(task.url,s.cfg.recheckX===false?s.id:null);
      else if(s.cfg.engine==="private")res=await checkOne(task.url,()=>!alive(s),()=>{},s.skipX);
      else res=await chrome.runtime.sendNativeMessage("local.claude.invites",{op:"isolated",...grant});
      if(!alive(s)||res?.cancelled)return;
      if(!res||res.halt){
        await rpc({cmd:"control",job:s.id,action:"pause",reason:res?.halt||"Mất kết nối bộ kiểm tra"});
        if(alive(s))halt();
        return;
      }
      if(s.cfg.recheckX===false&&res.dest)s.skipX.add(res.dest);
      const stored=await rpc({cmd:"result",job:s.id,id:task.id,claim:task.claim,dest:res.dest,state:res.state,reason:res.reason,
        signal:res.signal,throttle:res.throttle===true});
      // Ask the store for the latest job state before dispatching the next
      // ticket. Chrome may coalesce the panel's background timer for a minute.
      advance=!!s.cfg.goal&&stored?.saved===true&&!res.throttle;
      if(res.throttle===true&&alive(s))halt();
    }catch{
      if(alive(s))await rpc({cmd:"control",job:s.id,action:"pause",reason:"Lỗi bộ kiểm tra, giữ hàng đợi"}).catch(()=>halt());
    }finally{s.current=null;checking=false}
    if(advance&&alive(s))void tick();
  }
  function create(j){
    const s={id:j.id,cfg:j.config,readers:new Map(),sources:j.progress.sources||{},cursor:j.progress.cursor||{},
      skipX:new Set(j.skipX||[]),verifiedX:j.verifiedX||{},
      started:new Date(j.started),links:new Map(),cached:new Set(),previousX:new Set(j.previousX||[]),
      cutoff:Invite.cutoff(j.config.months,new Date(j.started)),rotate:0,current:null,writing:0};
    for(const n of j.config.sources||[]){
      s.sources[n]??={blocks:0,candidates:0};
      s.cursor[n]??={index:0,y:0,inner:0,seen:[],queue:[]};
      const c=s.cursor[n];
      if(n==="X"&&!c.plan){
        // 3.2.0 interleaved two trial searches in every six rounds.
        // Preserve the current period, reply mode and scroll offset on resume.
        if(j.config.includeTrial===undefined&&s.sources[n].term){
          const slot=c.index%6;
          c.index=Math.floor(c.index/6)*4+Math.min(slot,4);
          if(slot>=4){c.y=0;c.attempt=0;c.next=0}
          if(c.index>=Invite.xLimit(false))c.ended=true;
        }
        c.plan=s.sources[n].term?2:(s.cfg.xPlan||4);
        for(const url of c.queue){
          c.meta??={};
          c.meta[url]??={};
          c.meta[url].prior=s.previousX.has(url.split("/").pop());
        }
        const fixed=c.inner>0?1:0;
        const rest=c.queue.slice(fixed);
        c.queue=c.queue.slice(0,fixed).concat(rest.filter(u=>!c.meta[u].prior),rest.filter(u=>c.meta[u].prior));
      }
      if(n==="X"){
        c.readPosts??=[];
        s.queuedIds=new Set([...c.seen,...c.queue].map(url=>url.split("/").pop()));
        const months=s.cfg.months||3;
        s.xCutoff=Invite.cutoff(months,s.started);
        s.xRounds=s.cfg.fieldTest?Invite.fieldPlan(months,s.started,c,s.cfg.partner,j.coverageX,s.cfg.replyFirst):
          c.plan===5?Invite.discoveryPlan(months,s.started,s.cfg.includeTrial,c,j.coverageX,s.cfg.replyFirst):
          Invite.xSchedule(months,s.started,s.cfg.includeTrial,c,j.previousXMonths);
        for(const [i,n] of Object.entries(c.moves||{})){
          [s.xRounds[i],s.xRounds[n]]=[s.xRounds[n],s.xRounds[i]];
        }
      }
      if(s.cursor[n].disabled&&!s.sources[n].blocked){s.cursor[n].disabled=false;s.cursor[n].ended=false}
    }
    return s;
  }
  async function tick(){
    if(working||finished)return;
    working=true;
    try{
      let s=session;
      const c=s?.cursor.X;
      const yieldRound=s?.cfg.resolveX&&c?.index>0&&!c.ended&&!s.readers.has("X")&&
        !s.sources.X.ranges?.[c.index]&&s.sources.X.ranges?.[c.index-1]?.result==="read"?c.index-1:undefined;
      const j=await rpc({cmd:"pulse",job:s?.id,takeover:!s,yieldRound,progress:s?{sources:s.sources,cursor:s.cursor,current:s.current}:{}});
      if(!j||j.status!=="running"||finished){halt();return}
      if(s?.id!==j.id){halt();session=s=create(j)}
      if(j.yieldRound!=null)adjustSearch(s,j);
      s.lastPulse=Date.now();
      if(s.cfg.sources)scan(s);
      step(s);
    }catch{halt()}
    finally{working=false}
  }
  window.addEventListener("pagehide",()=>{finished=true;halt()});
  navigator.locks.request("claude-invite-v3",async()=>{
    if(finished)return;
    if(!window.partnerReader)await clearGuards(true).catch(()=>{});
    const timer=setInterval(tick,1400);tick();
    await new Promise(resolve=>window.addEventListener("pagehide",resolve,{once:true}));
    clearInterval(timer);
  });
})();
