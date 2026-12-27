(() => {
  if (globalThis.inviteListening) return;
  globalThis.inviteListening=true;
  const post='article,[role="article"],[data-testid="tweet"],shreddit-post,shreddit-comment,.thing.comment,.thing.link,[aria-label^="Comment by"],[aria-label^="Bình luận của"]'+
    (Invite.source(location.href)==="Facebook"?',[role="feed"] > div,[data-pagelet^="FeedUnit_"],[data-ad-rendering-role="comment"]':"")+
    (Invite.source(location.href)==="Reddit"?',shreddit-search-post,shreddit-search-comment,search-telemetry-tracker,[data-testid="search-post"],[data-testid="search-comment"],[data-testid="post-container"],[data-testid="comment"],[data-testid="comment-container"],[data-testid="search-result-post"],[data-testid="search-result-comment"]':"");
  const extra='[data-testid="tweetText"],[data-ad-preview="message"],[slot="comment"],[data-click-id="text"],.usertext-body';
  const link='a[href],[data-expanded-url],a[data-href],[role="link"][title],[role="link"][aria-label]';
  const selectors=[post,extra,link].join(",");
  const excluded='[contenteditable="true"],[role="textbox"],[aria-hidden="true"],[hidden],[role="navigation"],[data-pagelet*="ChatTab"],[data-testid="DMDrawer"],[data-testid="chat"]';
  const owned=(el,root)=>el.closest(post)===root;
  function stamp(root) {
    if(!root) return "";
    let value=root.getAttribute("created-timestamp")||root.getAttribute("created")||root.getAttribute("created-utc");
    if(!value) {
      const time=root.querySelector("time[datetime],[data-utime],faceplate-timeago[ts]");
      if(time && owned(time,root)) value=time.dateTime || time.getAttribute("ts") || time.getAttribute("data-utime");
    }
    if(!value) return "";
    const date=new Date(/^\d+$/.test(value)?Number(value)*(value.length<=10?1000:1):value);
    return Number.isNaN(date.getTime())?"":Invite.day(date);
  }
  chrome.runtime.onConnect.addListener(port=>{
    if(port.name!=="invite-watch" || port.sender.id!==chrome.runtime.id)return;
    let opts={}, stopped=false, timer, nextStep, quiet=0, bottom=-1, ticks=0, loaded=0;
    let started=0, idleSince=null, newPosts=0, expanded=false, lastHeight=-1;
    const rootId=location.pathname.match(/\/status\/(\d+)/)?.[1];
    const repliesSeen=new Set();
    let lastReplyAt=0;
    const postLinks=new Map();
    const seen=new Set(), opened=new WeakSet(), pending=new Set(), counted=new WeakSet(), xPosts=new Set();
    const observer=new MutationObserver(records=>{
      for(const r of records) {
        if (r.type==="childList") for(const node of r.addedNodes) {
          if(node.nodeType===1) pending.add(node);
        }
        const el=r.target.nodeType===1?r.target:r.target.parentElement;
        if(el) {
          const parent=el.closest(post)||el.closest(extra+","+link);
          if(parent) pending.add(parent);
          else if(r.type==="attributes")pending.add(el);
        }
      }
      if(pending.size && !timer) timer=setTimeout(flush,55);
    });
    function close() {
      stopped=true; observer.disconnect();clearTimeout(timer);clearTimeout(nextStep);pending.clear();
    }
    function flush() {
      timer=null;
      const kind=Invite.source(location.href);
      if(!kind || stopped) {pending.clear();return;}
      if(kind!==opts.kind || (kind==="X"&&Invite.xAccess(location.href)) || problem()){pending.clear();return;}
      const elements=new Set(), dates=new Map(), list=[], threads=[],threadOptions=[],relevant=new Set(),observed=[];
      let read=0,ignored=0,cards=0;
      const referralSearch=kind==="X"&&!opts.child&&opts.referralSearch&&location.pathname==="/search"&&
        /url:"claude\.ai\/ref(?:erral|\/)"/.test(new URL(location.href).searchParams.get("q")||"");
      for(const node of pending) {
        if(node.matches(selectors)) elements.add(node);
        node.querySelectorAll(selectors).forEach(el=>elements.add(el));
      }
      pending.clear();
      // X recycles article elements. Read the status ID and date together
      // on every flush, never from a nested quote or from the parent thread.
      const identities=new Map();
      function identity(root){
        if(!identities.has(root)){
          identities.set(root,null);
          for(const time of root.querySelectorAll("time[datetime]")){
            if(!owned(time,root))continue;
            const anchor=time.closest("a[href]");
            const path=anchor?.pathname.match(/^\/(\w+)\/status\/(\d{1,22})\/?$/);
            if(!path||Invite.source(anchor.href)!=="X")continue;
            const date=new Date(time.dateTime);
            if(!Number.isNaN(date.getTime())){
              identities.set(root,path);
              dates.set(root,Invite.day(date));
            }
            break;
          }
        }
        return identities.get(root);
      }
      function record(item,root,context,labels=[],evidence="text") {
        if(!item || (kind==="X"&&!root))return;
        const id=kind==="X"&&opts.discovery?identity(root)?.[2]:null;
        if(kind==="X"&&opts.discovery&&!id)return;
        let recovered=false;
        if(item.short){
          const ordinary=kind==="X"?Invite.shortAllowed(context,labels,opts.wide):opts.wide||Invite.contextRE.test(context);
          recovered=!ordinary&&referralSearch&&Invite.shortAllowed(context,labels,opts.wide,true);
          const keep=ordinary||recovered;
          if(!keep){
            const k="ignored|"+item.url;
            if(!seen.has(k)){seen.add(k);ignored++}
            return;
          }
        }
        relevant.add(root);
        if(kind==="X"&&!opts.child&&root){
          const owner=id||root;
          if(!postLinks.has(owner))postLinks.set(owner,new Set());
          postLinks.get(owner).add(item.url);
        }
        if(!dates.has(root)) dates.set(root,stamp(root));
        const date=dates.get(root);
        const key=(id||"")+"|"+item.url+"|"+date;
        if(seen.has(key))return;
        seen.add(key);
        if(recovered)cards++;
        list.push({url:item.url,date,...(id?{id,evidence}:{})});
      }
      for(const el of elements) {
        const root=el.closest(post);
        const card=kind==="X"&&root&&el.matches(link)&&!root.closest(excluded)&&
          !el.closest('[contenteditable="true"],[role="textbox"],[role="navigation"],[data-testid="DMDrawer"],[data-testid="chat"]');
        if(el.closest(excluded)&&!card)continue;
        if(kind==="X"&&opts.discovery&&(!root||root.closest('[data-testid="sidebarColumn"]')||!identity(root)))continue;
        if(el.matches(link)) {
          const actual=Invite.parse(el.href)||Invite.parse(el.getAttribute("data-href"));
          const labels=[el.getAttribute("data-expanded-url"),el.title,el.getAttribute("aria-label")].filter(Boolean);
          const hint=labels.join(" ");
          const expanded=Invite.extract(hint,false)[0];
          const value=actual&&!actual.short?actual:expanded||actual||Invite.extract(hint)[0]||Invite.extract(el.textContent)[0];
          if(value?.short&&referralSearch&&el.querySelector('[data-testid="card.layoutLarge.media"],[data-testid="card.layoutSmall.media"]')){
            const source=Array.from(el.querySelectorAll('span')).find(s=>/^(?:From|Từ)\s+claude\.ai$/i.test(s.textContent.trim()));
            if(source)labels.push(source.textContent);
          }
          if(value && (!value.short || root))record(value,root,value.short?(root?.textContent||"")+" "+hint:"",[...labels,el.textContent],
            value===actual?"href":value===expanded?"metadata":"label");
          continue;
        }
        if(root && root!==el)continue;
        if(kind!=="X"||!opts.discovery){
          if(!counted.has(el)){counted.add(el);read++;}
        }
        if(kind==="X" && (opts.discovery||opts.threads||opts.child)) {
          const path=opts.discovery?identity(el):el.querySelector("time")?.closest("a[href]")?.pathname.match(/^\/(\w+)\/status\/(\d+)\/?$/);
          if(path){
            const date=dates.get(el)||stamp(el);
            if(opts.discovery&&!date)continue;
            if(opts.discovery&&!xPosts.has(path[2]))read++;
            // Ancestors above a conversation's focal post are not replies.
            if(opts.child&&rootId&&path[2]!==rootId&&xPosts.has(rootId)&&
               !xPosts.has(path[2])&&!el.closest('[data-testid="sidebarColumn"]')){
              repliesSeen.add(path[2]);
              lastReplyAt=Date.now();
            }
            xPosts.add(path[2]);
            const key="observed|"+path[2];
            if(opts.discovery&&date&&!seen.has(key)){
              seen.add(key);
              observed.push({id:path[2],date});
            }
          }
          const replies=el.querySelector('[data-testid="reply"]');
          if(opts.threads&&!opts.child && path && replies && !seen.has(path[2]) && !/\/status\/\d+/.test(location.pathname)) {
            const label=replies.getAttribute("aria-label")||"";
            const digits=label.match(/^\s*(\d+)(?=\s|$)/)?.[1]??replies.textContent.trim();
            const count=/^\d+$/.test(digits)?Number(digits):null;
            if(count!==0)threadOptions.push({el,path,count});
          }
        }
        const walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);
        const parts=[];
        let n;
        while((n=walker.nextNode())) {
          const parent=n.parentElement;
          if(!parent.closest("a,script,style,textarea,"+excluded) && owned(parent,root))parts.push(n.nodeValue);
        }
        const body=parts.join(" ");
        const content=kind==="Reddit"?el.getAttribute("content-href")||el.getAttribute("href"):"";
        if(content)record(Invite.parse(content),root,el.textContent+" "+(el.getAttribute("post-title")||""));
        if(opts.threads&&!opts.child&&kind!=="X"&&Invite.contextRE.test(el.textContent+" "+(el.getAttribute("post-title")||""))){
          const hrefs=[el.getAttribute("permalink"),...Array.from(el.querySelectorAll("a[href]"),a=>a.href)];
          for(const href of hrefs){
            if(!href)continue;
            let url;
            try{url=Invite.thread(new URL(href,location.href).href,kind)}catch{continue}
            if(!url)continue;
            if(!seen.has(url)){seen.add(url);threads.push({url,date:stamp(el)})}
            break;
          }
        }
        for(const v of Invite.extract(body))record(v,root,body);
      }
      for(const {el,path,count} of threadOptions){
        if(seen.has(path[2]))continue;
        if(!relevant.has(el)&&!Invite.inviteContext(el.textContent)&&
           !(opts.discovery&&/claude/i.test(el.textContent)&&/guest pass|\binvite\b|\breferral\b|vé mời|tặng pass/i.test(el.textContent)))continue;
        const date=dates.get(el)||stamp(el);
        if(!date)continue; // A lazy timestamp may arrive in a later DOM update.
        seen.add(path[2]);
        threads.push({url:"https://x.com/"+path[1]+"/status/"+path[2],date,count,urls:[...(postLinks.get(opts.discovery?path[2]:el)||[])]});
      }
      loaded+=read+(kind==="X"&&opts.discovery?0:list.length);
      if(kind==="X"&&(read||list.length||threads.length)){
        idleSince=null;
        newPosts+=read;
      }
      if(read||list.length||threads.length||ignored||observed.length)port.postMessage({kind,list,threads,read,ignored,cards,observed});
    }
    function problem(){
      return /\/(?:login|checkpoint|i\/flow\/login)(?:[/.]|$)/.test(location.pathname) ||
        !!document.querySelector('form[action*="/login"] input[type="password"],[role="dialog"] input[type="password"]');
    }
    const limited=/too many requests|rate limit|temporarily blocked|tạm thời bị chặn|giới hạn truy cập|quá nhiều yêu cầu|vượt quá giới hạn|you have reached your daily limit/i;
    function advance() {
      const kind=Invite.source(location.href);
      if(stopped)return;
      function fail(error,issue,keepTab=false){
        const page=kind==="X"?{hidden:document.hidden,hasArticle:!!document.querySelector(post),
          loading:Array.from(document.querySelectorAll('[role="progressbar"]')).some(el=>el.getClientRects().length)||
            /^(?:loading|đang tải)[.\s…]*$/i.test((document.body?.innerText||"").trim())}:undefined;
        port.postMessage({error,issue,keepTab,page});close();
      }
      if(!kind||kind!==opts.kind)return fail("Tab đã đổi trang");
      const access=kind==="X"&&Invite.xAccess(location.href);
      if(access)return fail(access,"access",true);
      if(problem())return fail("Cần đăng nhập hoặc xác minh","access");
      if(kind==="X"){
        // X may leave earlier posts visible behind a new access prompt.
        for(const el of document.querySelectorAll('[role="alert"],[role="dialog"]')){
          if(el.closest(post+","+excluded)||el.querySelector(post)||!el.getClientRects().length)continue;
          const text=(el.innerText||"").slice(0,2000);
          const challenge=Invite.xAccess(location.href,text);
          if(challenge)return fail(challenge,"access",true);
          if(limited.test(text))return fail("Bị giới hạn truy cập","access");
          if(/something went wrong|đã xảy ra lỗi|đã xảy ra sự cố/i.test(text))
            return fail("X báo lỗi khi tải kết quả",loaded?"partial":"markup");
        }
      }
      ticks++;
      if(ticks===1 || (!loaded&&(kind==="X"||ticks%4===0))){
        const text=(document.body?.innerText||"").slice(0,4000);
        if(!loaded&&kind==="X"&&!document.querySelector(post)){
          const challenge=Invite.xAccess(location.href,text);
          if(challenge)return fail(challenge,"access",true);
        }
        // News links in the sidebar can mention rate limits on unrelated sites.
        // Keep alerts, dialogs and explicit rate-limit errors page-wide.
        const primary=kind==="X"&&document.querySelector('[data-testid="primaryColumn"]');
        const feedText=primary?(primary.innerText||"").slice(0,4000):text;
        if(!loaded&&(limited.test(feedText)||/rate limit exceeded|too many requests|you have reached your daily limit|quá nhiều yêu cầu|giới hạn truy cập/i.test(text)))
          return fail("Bị giới hạn truy cập","access");
        if(!loaded&&/blocked by network security|access denied|security check|verify you are human|just a moment|xác minh danh tính/i.test(text))return fail("Bị chặn hoặc cần xác minh","access");
        if(!loaded&&/log in to (?:x|facebook|continue)|đăng nhập (?:vào facebook|để tiếp tục)/i.test(text))return fail("Cần đăng nhập","access");
        if(!loaded&&/no results (?:found|for)|không (?:có|tìm thấy) kết quả/i.test(text))return fail("Không có kết quả");
        if(!loaded&&kind==="X"&&opts.child&&/this (?:post|tweet) is unavailable|this (?:post|tweet) was deleted|bài đăng này không khả dụng/i.test(text))return fail("Bài đã gỡ hoặc không khả dụng","missing");
        if(!loaded&&(kind==="X"?Date.now()-started>=13200:ticks>=12)){
          if(kind==="X"){
            if(/something went wrong.{0,45}(?:retry|try reloading|try again)|đã xảy ra (?:lỗi|sự cố).{0,60}thử lại/i.test(text.replace(/\s+/g," ")))
              return fail("X báo lỗi tải trang và yêu cầu thử lại","markup");
            const loading=/^(?:loading|đang tải)[.\s…]*$/i.test(text.trim())||
              Array.from(document.querySelectorAll('[role="progressbar"]')).some(el=>el.getClientRects().length);
            if(loading){
              if(Date.now()-started<(opts.child?30000:60000))return;
              return fail("X vẫn đang tải, chưa hiển thị bài","markup");
            }
          }
          return fail("Trang đã tải, chưa thấy cấu trúc bài viết","markup");
        }
      }
      if(kind==="X"&&!loaded)return;
      const thread=kind==="X"&&opts.child;
      const primary=thread&&document.querySelector('[data-testid="primaryColumn"]');
      const modal=document.querySelector('[role="dialog"]');
      const area=modal || primary || document.querySelector('main,[role="main"]') || document.body;
      if(kind==="X"){
        // A timeline may end with an inline error outside the alert region.
        for(const btn of area.querySelectorAll?.('button,[role="button"]')||[]){
          if(!/^(retry|try again|thử lại)$/i.test((btn.textContent||"").trim()))continue;
          if(btn.closest(post+","+excluded)||!btn.getClientRects().length)continue;
          const msg=(btn.parentElement?.parentElement?.innerText||btn.parentElement?.innerText||"").slice(0,750);
          if(limited.test(msg))return fail("Bị giới hạn truy cập","access");
          if(/something went wrong|đã xảy ra (lỗi|sự cố)/i.test(msg))return fail("X báo lỗi trong lúc tải thêm bài","partial");
        }
      }
      let scroller=document.scrollingElement;
      if(thread&&!modal){
        // Some layouts scroll a timeline inside the primary column. Never
        // move a sidebar, the selected tab or an unrelated dialog.
        for(let el=area.querySelector?.(post)?.parentElement;el&&el!==document.body;el=el.parentElement){
          if(el.clientHeight>130&&el.scrollHeight>el.clientHeight&&
             /auto|scroll/.test(getComputedStyle(el).overflowY)){scroller=el;break}
        }
      }else if(modal){
        let height=0;
        for(const el of [modal,...modal.querySelectorAll("div,section")]){
          const h=el.scrollHeight-el.clientHeight;
          if(h>height&&el.clientHeight>130&&/auto|scroll/.test(getComputedStyle(el).overflowY)){scroller=el;height=h}
        }
        if(!height)scroller=modal;
      }
      if(!scroller)return;
      if(!thread)port.postMessage({position:scroller.scrollTop});
      if(opts.more) {
        const caption=/^(?:(?:view|load|show|see) (?:all |more |previous |older |additional )?(?:\d+ (?:more )?)?(?:comments|replies|reply|responses)|(?:\d+ )?more (?:replies|comments)|xem (?:tất cả |thêm |các )?(?:\d+ )?(?:bình luận|phản hồi|câu trả lời)(?: khác| trước)?)$/i;
        for(const btn of area.querySelectorAll('[role="button"],button,faceplate-partial button')) {
          const text=(btn.textContent.trim()||(thread&&btn.getAttribute("aria-label"))||"").replace(/\s+/g," ").trim();
          if(thread&&btn.closest('[data-testid="reply"],[data-testid="tweetTextarea_0"]'))continue;
          if(btn.disabled||btn.getAttribute?.("aria-disabled")==="true"||opened.has(btn)||btn.closest("a,form,"+excluded)||!(caption.test(text)||/^(?:xem (?:thêm )?\d+ (?:phản hồi|bình luận) khác|view \d+ more (?:replies|comments)|xem thêm bình luận trước đó)$/i.test(text)))continue;
          const rect=btn.getBoundingClientRect();
          if(rect.width && rect.bottom>0 && rect.top<innerHeight) {
            opened.add(btn);btn.click();quiet=0;idleSince=null;expanded=true;return;
          }
        }
      }
      if(opts.scroll&&scroller) {
        const pos=scroller.scrollTop;
        const atEnd=pos+scroller.clientHeight>=scroller.scrollHeight-8;
        quiet=(pos===bottom && atEnd)?quiet+1:0;
        bottom=pos;
        // Preserve overlap and the existing idle windows even when callbacks vary.
        const x=kind==="X";
        if(x){
          const loading=atEnd&&Array.from(area.querySelectorAll?.('[role="progressbar"],[aria-busy="true"]')||[])
            .some(el=>!el.closest(post+","+excluded)&&Array.from(el.getClientRects()).some(rect=>rect.bottom>0&&rect.top<innerHeight));
          if(thread){
            // Flush virtualized rows before the next scroll. Unrelated page
            // mutations should not keep resetting the thread's idle window.
            if(pending.size){clearTimeout(timer);flush()}
            port.postMessage({position:pos,replies:repliesSeen.size,loading,hidden:document.hidden});
          }
          if(!atEnd||pending.size||loading||scroller.scrollHeight!==lastHeight)idleSince=null;
          else idleSince??=Date.now();
          lastHeight=scroller.scrollHeight;
        }
        const step=x ? .60+Math.random()*.30 : .84;
        if(!x||!atEnd){
          let next=pos+Math.round(scroller.clientHeight*step);
          if(x&&opts.discovery){
            const visible=Array.from(area.querySelectorAll(post)).map(el=>el.getBoundingClientRect())
              .filter(rect=>rect.top>scroller.clientHeight*.45&&rect.top<scroller.clientHeight*.9);
            if(visible.length)next=pos+Math.round(visible.at(-1).top);
          }
          scroller.scrollTop=Math.max(opts.position||0,next);
        }
        if(pos>=opts.position)opts.position=0;
        const idle=x?idleSince!==null&&Date.now()-idleSince>=(opts.child?3300:7700):quiet>=(opts.child?3:7);
        if(loaded&&idle){
          if(x){
            pending.add(document.documentElement);
            clearTimeout(timer);flush();
            if(idleSince===null||stopped)return;
          }
          const replies=rootId&&xPosts.has(rootId)?repliesSeen.size:null;
          if(thread&&opts.expected>0&&replies!==opts.expected){
            // A quiet first render may contain only the parent. Wait for
            // lazy replies, without treating a short page as fully read.
            if((replies??0)<opts.expected&&Date.now()-Math.max(started,lastReplyAt)<13200)return;
            return fail("Số phản hồi đọc được chưa khớp với bài","partial");
          }
          port.postMessage({done:true,replies});close();
        }
      }
    }
    function schedule(){
      if(stopped||(!opts.scroll&&!opts.more))return;
      let delay=1100;
      if(opts.kind==="X"){
        // One timer only. Leave more time for new results or an expanded thread.
        const extra=expanded?900:Math.min(newPosts,6)*170;
        delay=Math.round(1000+Math.random()*1050+extra);
        newPosts=0;expanded=false;
      }
      nextStep=setTimeout(()=>{
        advance();
        schedule();
      },delay);
    }
    port.onMessage.addListener(options=>{
      if(opts.threads && !options.threads)for(const key of seen)if(/^\d+$/.test(key))seen.delete(key);
      opts=options;
      if(stopped)return;
      observer.observe(document.documentElement,{subtree:true,childList:true,characterData:true,attributes:true,
        attributeFilter:["href","title","aria-label","content-href","permalink","post-title","data-href","data-expanded-url","datetime","created-timestamp","data-utime","aria-hidden","hidden"]});
      pending.add(document.documentElement);
      clearTimeout(timer);flush();
      started=Date.now();
      clearTimeout(nextStep);
      schedule();
    });
    port.onDisconnect.addListener(close);
  });
})()
