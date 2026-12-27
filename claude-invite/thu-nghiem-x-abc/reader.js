// Inject only into the background tab created for this observation.
function sample(scroll, urlMode, removed) {
  const root=document.querySelector('[data-testid="primaryColumn"]')||document.body;
  if(!root)return {rows:[]};
  const article='article[data-testid="tweet"],article[role="article"]';
  const posts=removed||Array.from(root.querySelectorAll(article));
  const notice=Array.from(document.querySelectorAll('[role="alert"],[role="dialog"]')).filter(a=>!a.closest(article)).map(a=>a.innerText).join(" ");
  const txt=notice+" "+(posts.length?"":root.innerText.slice(0,2600));
  if(Invite.xAccess(location.href,txt)||/\/(?:login|checkpoint|i\/flow\/login)(?:[/.]|$)/.test(location.pathname)||
    /sign in to x|log in to x|đăng nhập vào x|verify you are human|verify your identity/i.test(txt))return {stop:"Đăng nhập hoặc xác minh"};
  if(/too many requests|rate limit|tạm thời bị chặn|giới hạn truy cập|quá nhiều yêu cầu|vượt quá giới hạn|daily limit/i.test(txt))return {stop:"X giới hạn truy cập"};
  const rows=[];
  for(const a of posts){
    const own=n=>n.closest(article)===a&&!n.closest('[data-testid="quoteTweet"],[data-testid="card.wrapper"] [data-testid="tweetText"]');
    const time=Array.from(a.querySelectorAll('time[datetime]')).find(own);
    const path=time?.closest('a[href]')?.pathname;
    const m=path?.match(/^\/\w+\/status\/(\d+)\/?$/);
    if(!m||!Number.isFinite(Date.parse(time.dateTime)))continue;
    const id=m[1],day=Invite.day(new Date(time.dateTime));
    const text=Array.from(a.querySelectorAll('[data-testid="tweetText"]')).filter(own).map(t=>t.innerText).join(' ');
    const urls=new Set();
    for(const el of Array.from(a.querySelectorAll("a[href],[data-expanded-url],[data-href],[role=link][title],[role=link][aria-label]")).filter(own)){
      const raw=Invite.parse(el.href)||Invite.parse(el.getAttribute("data-href"));
      const labels=[el.title,el.getAttribute('data-expanded-url'),el.getAttribute('aria-label'),el.innerText].filter(Boolean);
      const full=Invite.extract(labels.join(' '),false).find(v=>!v.short);
      if(raw&&!raw.short)urls.add(raw.url);
      else if(full)urls.add(full.url);
      else if(raw?.short && (Invite.shortAllowed(text,labels,false,urlMode) ||
         (urlMode&&/claude\.ai/i.test(a.innerText)&&!/https?:\/\/(?!claude\.ai|t\.co|www\.claude\.ai)/i.test(labels.join(' ')))))urls.add(raw.url);
    }
    for(const el of Array.from(a.querySelectorAll('[data-testid="tweetText"]')).filter(own)){
      const plain=el.cloneNode(true);
      plain.querySelectorAll("a").forEach(n=>n.replaceWith(" "));
      for (const v of Invite.extract(plain.textContent,false))urls.add(v.url);
    }
    const metric=sel=>{
      const el=a.querySelector(sel);if(!el)return null;
      const value=el.getAttribute("aria-label")||"";
      const n=value.match(/^\s*(\d[\d.,\s]*)\s+(?![KM]\b)/i);
      return n?Number(n[1].replace(/\D/g,'')):null;
    };
    rows.push({id,day,path,urls:[...urls],views:metric('a[href$="/analytics"]'),shares:metric('[data-testid="retweet"],[data-testid="unretweet"]'),replies:metric('[data-testid="reply"]'),
      reply:/replying to|đang trả lời|trả lời @/i.test(a.innerText),lang:a.querySelector('[data-testid="tweetText"]')?.lang||''});
  }
  const doc=document.scrollingElement;
  const end=/no results for|không có kết quả|no results found/i.test(txt);
  const err=/something went wrong|đã xảy ra lỗi|đã xảy ra sự cố/i.test(txt);
  if(scroll&&rows.length&&doc)doc.scrollBy(0,Math.max(450,Math.floor(innerHeight*.83)));
  return {rows,empty:end,err,loading:!!root.querySelector('[role="progressbar"]'),y:doc?.scrollTop||0};
}

// In the extension's isolated world. Keep briefly rendered posts until the next read.
function observePublic(urlMode){
  if(globalThis.kvcObserved)return;
  const buffer=new Map();
  globalThis.kvcObserved=buffer;
  let timer;
  const collect=(removed)=>{
    if(!document.hidden)return;
    const snapshot=sample(false,urlMode,removed);
    for(const r of snapshot.rows||[]){
      const prior=buffer.get(r.id);
      r.urls=[...new Set([...(prior?.urls||[]),...r.urls])];
      buffer.set(r.id,r);
    }
  };
  const selector='article[data-testid="tweet"],article[role="article"]';
  const watcher=new MutationObserver(records=>{
    if(!document.hidden)return;
    const gone=new Set();
    const root=document.querySelector('[data-testid="primaryColumn"]')||document.body;
    for(const r of records){
      if(!r.removedNodes.length||!root?.contains(r.target))continue;
      for(const node of r.removedNodes){
        if(node.nodeType!==1||node.isConnected)continue;
        if(node.matches(selector))gone.add(node);
        else for(const post of node.querySelectorAll(selector))gone.add(post);
      }
    }
    if(gone.size)collect([...gone]);
    if(!timer)timer=setTimeout(()=>{timer=null;collect()},45);
  });
  watcher.observe(document.documentElement,{subtree:true,childList:true,characterData:true,attributes:true,
    attributeFilter:["href","title","datetime","data-href","data-expanded-url","aria-label"]});
  const stop=()=>{watcher.disconnect();clearTimeout(timer);buffer.clear()};
  window.addEventListener("pagehide",stop,{once:true});
  document.addEventListener("visibilitychange",()=>{if(!document.hidden)stop()},{once:true});
  collect();
}
