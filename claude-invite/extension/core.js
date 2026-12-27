(() => {
  const shorts = ["t.co","bit.ly","tinyurl.com","shorturl.at","is.gd","cutt.ly","rebrand.ly","rb.gy","s.id","tiny.cc","buff.ly","v.gd"];
  const source = raw => {
    try {
      const u = new URL(raw);
      if (u.protocol !== "https:" || u.port) return "";
      if (["x.com","www.x.com","twitter.com"].includes(u.hostname) && !/^\/(?:messages|i\/chat|settings)(?:\/|$)/i.test(u.pathname)) return "X";
      if (["facebook.com","www.facebook.com","m.facebook.com"].includes(u.hostname) && !/^\/(?:messages|settings)(?:\/|$)/i.test(u.pathname)) return "Facebook";
      if (["reddit.com","www.reddit.com","old.reddit.com"].includes(u.hostname) && !/^\/(?:messages?|chat|settings|notifications)(?:\/|$)/i.test(u.pathname)) return "Reddit";
    } catch {}
    return "";
  };
  function xAccess(raw, text="") {
    if(!raw || source(raw)!=="X")return "";
    const path=new URL(raw).pathname;
    if(/^\/account\/access(?:\/|$)/i.test(path) ||
        /let['’]s confirm you are a human|scan code with a phone camera to continue/i.test(text))
      return "X yêu cầu xác minh người thật. Hoàn tất trên X rồi thử lại";
    return "";
  }
  const xTabAccess=tab=>xAccess(tab?.pendingUrl)||xAccess(tab?.url);
  function parse(raw, depth = 0) {
    if (depth > 3 || typeof raw !== "string" || raw.length > 4096 || /[\s\\]/.test(raw)) return;
    try {
      const u = new URL(/^https?:\/\//i.test(raw) ? raw : "https://" + raw);
      if (u.port || u.username || u.password) return;
      const h = u.hostname.replace(/^www\./,"");
      if (h==="out.reddit.com") return parse(u.searchParams.get("url"),depth+1);
      if (/^(?:l\.|lm\.|m\.)?facebook\.com$/.test(h) && /^\/(?:l\.php|flx\/warn\/?)$/.test(u.pathname))
        return parse(u.searchParams.get("u") || u.searchParams.get("url"), depth + 1);
      const match = u.pathname.match(/^\/(referral|ref)\/([a-zA-Z0-9_-]{6,100})\/?$/i);
      if (h === "claude.ai" && match)
        return {url:"https://claude.ai/"+match[1]+"/"+match[2], short:false};
      if (shorts.includes(h) && /^\/[\w-][\w./~-]{1,199}$/.test(u.pathname))
        return {url:"https://"+h+u.pathname, short:true};
    } catch {}
  }
  const contextRE = /claude|anthropic|guest\s*pass|pro\s*trial/i;
  const invitePreview=/(?:^|[\s("'“])(?:https?:\/\/)?(?:www\.)?claude\.ai\/(?:referral|ref)\/[\w….~-]/i;
  function inviteContext(text){
    return invitePreview.test(text)||(
      /\b(?:claude|anthropic)\b/i.test(text)&&
      /\bguest\s*pass(?:es)?\b|\b(?:referral|invite|invitation)\s+link\b|\b(?:pro\s+trial|free\s+trial|trial\s+(?:link|pass))\b|vé mời|lời mời|mã giới thiệu|dùng thử|free week|passes left|招待リンク|無料体験|초대 링크|무료 체험|邀请链接|免费试用|邀請連結|prueba gratis|invitación|convite|teste grátis|essai gratuit|kostenlos testen/i.test(text)
    )||(
      /claude|anthropic/i.test(text)&&/\b(?:7[ -]days?|giving away|anyone have)\b/i.test(text)&&
      /\b(?:free|trial|passes|pass|invite|referral|giveaway)\b/i.test(text)
    );
  }
  function shortAllowed(context,labels=[],wide=false,referralSearch=false){
    // The expanded destination and X's displayed address are stronger signals
    // than the surrounding post. Do not accept a sibling news/profile link.
    let preview=false;
    for(const label of labels){
      const s=(label||"").trim();
      if(invitePreview.test(s)){preview=true;continue}
      // X sometimes hides the full destination behind a domain-only card.
      // Only a URL-filtered results page can supply the missing context.
      if((referralSearch||wide)&&/^(?:(?:from|từ)\s+)?(?:www\.)?claude\.ai\/?$/i.test(s)){preview=true;continue}
      const host=s.match(/^(?:https?:\/\/)?(?:www\.)?([a-z0-9.-]+\.[a-z]{2,})(?=[/?#\s…]|$)/i)?.[1];
      if(host&&!shorts.includes(host.toLowerCase()))return false;
    }
    return preview||wide||inviteContext(context);
  }
  function extract(text, allowShort=true) {
    const clean = text.replace(/[\u200b-\u200d\ufeff]/g,"").replace(/&amp;/gi,"&");
    const links = new Map();
    const re=/(?:https?:\/\/|(?:www\.)?(?:claude\.ai|t\.co|bit\.ly|tinyurl\.com|shorturl\.at|is\.gd|cutt\.ly|rebrand\.ly|rb\.gy|s\.id|tiny\.cc|buff\.ly|v\.gd)\/)[^\s<>"'“”‘’()[\]{}]+/gi;
    for(const m of clean.matchAll(re)) {
      if (/[\w@./-]/.test(clean[m.index-1] || "") || /(?:…|\.{3})$/.test(m[0])) continue;
      const v=parse(m[0].replace(/[.,!?:;。，]+$/g,""));
      if(v && (!v.short || allowShort)) links.set(v.url,v);
    }
    return [...links.values()];
  }
  function classify(text,path="",status=0) {
    const s = text.normalize("NFD").replace(/\p{M}/gu,"").toLowerCase().replace(/đ/g,"d").replace(/[’']/g,"'").replace(/\s+/g," ");
    const unknown = reason => ({state:"unknown",reason});
    // Access failures describe the request, even when the page has no text.
    if(status===429)return {...unknown("Trang giới hạn yêu cầu (HTTP 429)"),throttle:true,block:"rate"};
    if(status===401||status===403)return {...unknown("Cần đăng nhập hoặc xác minh (HTTP "+status+")"),throttle:true,block:"access"};
    if(status===408||(status>=500&&status<600))
      return {...unknown("Không tải được trang vé (HTTP "+status+")"),throttle:true,block:"server"};
    if (/checking your browser|verify (?:that )?you are human|performing security verification|just a moment|challenges\.cloudflare|xac minh ban la nguoi|xac minh bao mat|verify you are not a bot|security check|xac minh ban la con nguoi/.test(s))
      return {...unknown("Cần xác minh trình duyệt"),throttle:true,block:"challenge"};
    if (/too many requests|rate limit|qua nhieu yeu cau/.test(s)) return {...unknown("Trang giới hạn yêu cầu"),throttle:true,block:"rate"};
    if(/^\/(?:referral|ref)\/?$/i.test(path))return {state:"broken",reason:"Thiếu mã sau /referral/ hoặc /ref/"};
    if(/\bpage not found\b|\b404 not found\b|khong tim thay trang|trang khong ton tai/.test(s))
      return {state:"broken",reason:"Trang không tồn tại (404)"};
    if (/not (?:available|eligible) for (?:you|your account)|not eligible|isn't available (?:to|for) you|khong du dieu kien|khong kha dung (?:cho|voi) (?:ban|tai khoan)/.test(s))
      return unknown("Tài khoản có thể không đủ điều kiện");
    const dead = /\b(?:link|referral|invite|invitation|guest pass|pass|offer|trial|promotion)\b (?:is |has |was |has been |has already been |is currently |is now )?(?:unavailable|unvailable|not available|no longer (?:available|valid|active)|expired|invalid|already (?:used|redeemed|claimed)|fully claimed|redeemed|used up|claimed)\b|\b(?:invalid|expired) (?:referral |invite |invitation )?(?:link|pass|invitation)\b|(?:no|out of) (?:more )?guest passes (?:left|available|remaining)|all (?:the )?(?:guest )?passes (?:have been |have already been |are )?(?:claimed|used|redeemed)|(?:lien ket(?: gioi thieu)?|duong dan|loi moi|ve|uu dai|ma gioi thieu)(?: nay)? (?:hien |da |da duoc )?(?:khong (?:con )?(?:kha dung|hop le|san co)|het han|het luot|su dung|duoc su dung)/.test(s)
      || /\b(?:link|pass|invitation|referral|invite) (?:isn't|is not) (?:available|valid)\b|\b(?:referral program|guest pass program|promotion|trial offer) (?:has )?ended\b|\b(?:link|pass|invitation|invite|referral) (?:has (?:already )?been|was) (?:used|claimed|redeemed)\b|(?:ve moi|lien ket|loi moi)(?: nay)? da (?:duoc )?(?:dung het|het luot|het han|su dung)/.test(s);
    const applied = /\b(?:guest pass|pass|invite|invitation|referral|promotion|promo code|trial|offer)(?: code| link| for claude pro)? (?:has been |was |is |has already been |has successfully been |has been successfully |successfully )?applied\b|(?:ve|loi moi|uu dai|phieu|ma gioi thieu|dung thu)(?: [\w-]+){0,7} da (?:duoc )?(?:ap dung|apply)\b|(?:da (?:duoc )?ap dung) (?:ve|loi moi|uu dai|ma gioi thieu)/.test(s);
    if (dead && applied) return unknown("Có cả hai thông báo");
    if (dead) return {state:"dead",reason:"Claude báo liên kết không khả dụng hoặc đã hết"};
    if (applied && /\b(?:(?!7\b)\d+[ -]?(?:days?|ngay)|(?!1\b)\d+[ -]?(?:weeks?|tuan)|\d+[ -]?(?:months?|thang))\b (?:free |pro )?(?:trial|dung thu)/.test(s))
      return unknown("Thời hạn hiển thị khác 7 ngày");
    if (applied) return {state:"ok",reason:"Claude báo đã áp dụng"};
    const login=/\b(?:sign in|log in|login|dang nhap|continue with google|tiep tuc voi google|continue with email|tiep tuc voi email)\b/.test(s);
    if (login && (/^\/(?:login|signup)\/?$/.test(path) || /(?:email|continue with google|tiep tuc voi google)/.test(s)))
      return {state:"login",reason:"Chỉ thấy đăng nhập, không có thông báo vé"};
    return unknown("Chưa thấy thông báo về vé");
  }
  function cutoff(months,now=new Date()) {
    if (!months) return "";
    const date=new Date(now.getFullYear(),now.getMonth()-months,1);
    date.setDate(Math.min(now.getDate(),new Date(date.getFullYear(),date.getMonth()+1,0).getDate()));
    return day(date);
  }
  function day(date) {
    return [date.getFullYear(),String(date.getMonth()+1).padStart(2,"0"),String(date.getDate()).padStart(2,"0")].join("-");
  }
  const terms={
    url:'(url:"claude.ai/referral" OR url:"claude.ai/ref/")',
    pass:'("Claude guest pass" OR "Claude guest passes")',
    trial:'"Claude Pro trial"'
  };
  function boundary(months,now){
    if(!months)return "";
    const d=new Date(cutoff(months,now)+"T12:00:00");
    d.setDate(d.getDate()+1);
    return day(d);
  }
  function xSearch(months,replies=false,{term,end,now=new Date()}={}) {
    let q=terms[term]||"("+Object.values(terms).join(" OR ")+")";
    if(end)q+=" since:"+boundary(end,now);
    if(months)q+=" until:"+boundary(months,now);
    if(replies)q+=" filter:replies";
    else if(term&&replies===false)q+=" -filter:replies";
    return "https://x.com/search?f=live&q="+encodeURIComponent(q);
  }
  // The optional, broader trial searches run after the two main groups.
  // Alternate older and newer periods. The oldest one has no lower date limit.
  const periods=[0,6,3,9], groups=Object.keys(terms);
  const xRounds=periods.length*groups.length*2;
  const xLimit=includeTrial=>includeTrial?xRounds:periods.length*4;
  function xRound(months,index,now=new Date(),interleaved=false){
    const trial=index>=xLimit(false);
    const slot=Math.floor(index/2);
    const offset=periods[!trial&&interleaved?Math.floor(slot/2):slot%periods.length];
    const term=trial?"trial":groups[interleaved?slot%2:Math.floor(slot/periods.length)];
    const replies=index%2===1;
    const end=offset===9?null:months+offset+3;
    return {term,replies,since:boundary(end,now),until:boundary(months+offset,now),
      url:xSearch(months+offset,replies,{term,end,now})};
  }
  // Monthly live results include posts and replies. Keep the wider, separate
  // queries too: X can return an empty page for a narrower date range.
  function xSchedule(months,now,includeTrial,cursor,completed=[]){
    const rounds=Array.from({length:xLimit(includeTrial)},(_,i)=>xRound(months,i,now,cursor.plan===2));
    if(cursor.plan===2)return rounds;
    // Keep the current query and its scroll offset if upgrading a paused run.
    const offsets=[3,0,4,1,5,2,6,7,8];
    if(cursor.monthlyAt==null){
      // On a newly requested search, spend the first rounds on ranges not
      // read recently. Only order the queries. All nine remain in the plan.
      if(cursor.plan===4&&cursor.index===0&&completed.length){
        const count=offset=>completed.filter(end=>
          Math.abs(Date.parse(end)-Date.parse(boundary(months+offset,now)))<=86400000).length;
        cursor.monthlyOrder=offsets.slice().sort((a,b)=>count(a)-count(b));
      }
      cursor.monthlyAt=cursor.plan===3?Math.min(rounds.length,2*(Math.floor(cursor.index/2)+1)):0;
    }
    cursor.plan=4;
    const monthly=(cursor.monthlyOrder||offsets).map(offset=>{
      const start=months+offset,end=start+1;
      return {term:"url",replies:null,since:boundary(end,now),until:boundary(start,now),
        url:xSearch(start,null,{term:"url",end,now})};
    });
    rounds.splice(cursor.monthlyAt,0,...monthly);
    return rounds;
  }
  // Keep indexes stable for a saved plan. New variants go at the end.
  const variants=[
    ["url","url",terms.url],
    ["pass","pass",terms.pass],
    ["invite","pass",'("Claude referral" OR "Claude invite link")'],
    ["week","pass",'Claude ("free week" OR ("7 days" (free OR trial OR pass)) OR "Claude Pro free")'],
    ["give","pass",'Claude ("passes left" OR ("giving away" (pass OR invite)) OR ("anyone have" "pass"))'],
    ["ja","pass",'Claude (招待リンク OR 無料体験)'],
    ["ko","pass",'Claude ("초대 링크" OR "무료 체험")'],
    ["zh","pass",'Claude (邀请链接 OR 免费试用 OR 邀請連結)'],
    ["es","pass",'Claude ("prueba gratis" OR invitación)'],
    ["pt","pass",'Claude (convite OR "teste grátis")'],
    ["fr","pass",'Claude "essai gratuit"'],
    ["de","pass",'Claude "kostenlos testen"'],
    ["vi","pass",'Claude ("vé mời" OR "dùng thử" OR "tặng pass")'],
    ["trial","trial",terms.trial],
    ["referral","url",'url:"claude.ai/referral"'],
    ["ref","url",'url:"claude.ai/ref/"']
  ];
  // Promote reply / original-post pairs, retaining all existing fallback queries.
  // Use a control interval after two historical high-yield intervals. Sort once
  // before persisting the plan so a later pulse cannot move a running reader.
  function prioritizeReplies(order,months,now,history,field){
    const first=boundary(months+6,now),last=boundary(months,now);
    const windows=new Map();
    for(const slot of order){
      const [key,mode,a,b]=field?[slot[0],null,slot[1],slot[2]]:slot;
      const reply=field?key==="reply":variants[key][0]==="referral"&&mode===1;
      const post=field?key==="post":variants[key][0]==="referral"&&mode===2;
      if((!reply&&!post)||a<first||b>last)continue;
      const id=a+"/"+b;
      if(!windows.has(id))windows.set(id,{a,b});
      windows.get(id)[reply?"reply":"post"]=slot;
    }
    const buckets=[[],[]];
    for(const w of windows.values()){
      if(!w.reply)continue;
      w.cost=0;
      for(const [v,a,b,mode,result,added=0,ok=0,excluded=0,total=0,read=0,previous=0] of history){
        if(!["referral","url"].includes(v)||mode===false||b<=w.a||a>=w.b)continue;
        if(!["read","empty"].includes(result)&&!read)continue;
        const overlap=(Date.parse(b<w.b?b:w.b)-Date.parse(a>w.a?a:w.a))/(Date.parse(w.b)-Date.parse(w.a));
        w.cost+=overlap*(1+excluded/Math.max(1,total)+previous/Math.max(1,read)-(ok?1:added?0.5:0));
      }
      const from=Date.parse(w.a),to=Date.parse(w.b);
      const focus=Math.min(to,Date.UTC(2026,8,1))-Math.max(from,Date.UTC(2026,5,1))>=(to-from)/2;
      buckets[focus?0:1].push(w);
    }
    for(const bucket of buckets)bucket.sort((a,b)=>a.cost-b.cost);
    const front=[];
    for(let i=0;buckets[0].length||buckets[1].length;i++){
      const w=buckets[i%3===2?1:0].shift()||buckets[0].shift()||buckets[1].shift();
      front.push(w.reply);
      if(w.post)front.push(w.post);
    }
    const promoted=new Set(front);
    const rest=order.filter(slot=>!promoted.has(slot));
    // Preserve a mix of broad, /ref/, and language searches all along the plan.
    const result=[];
    let j=0;
    for(let i=0;i<front.length;i++){
      result.push(front[i]);
      if(i%2===1&&j<rest.length)result.push(rest[j++]);
    }
    return result.concat(rest.slice(j));
  }
  function discoveryPlan(months,now,includeTrial,cursor,history=[],replyFirst=false){
    const modes=[null,true,false],ms=86400000;
    const offsets=[3,0,4,1,5,2,6,7,8];
    const stamp=t=>new Date(t).toISOString().slice(0,10);
    if(!cursor.order){
      const candidates=[];
      // Split covered spans progressively. Prefer days with the fewest
      // completed reads, then unfinished work and productive variants.
      const past=history.map(([key,a,b,mode,state,added,ok,excluded,total,scanned=0,previous=0])=>({
        key,a:Date.parse(a),b:Date.parse(b),mode,done:["read","empty"].includes(state),
        total,added,ok,
        // Keep interrupted queries eligible. Scale the penalty by the amount
        // read per new link, even if a long read yielded one unusable link.
        repeatCost:ok?0:Math.min(1,Math.max(scanned/(50*(1+added)),
          previous/Math.max(50,scanned),excluded/Math.max(1,total))),
        yield:Math.min(3,added)+ok*2-3*excluded/Math.max(1,total)
      }));
      for(const [v,[variant,term]] of variants.entries()){
        if(term==="trial"&&!includeTrial)continue;
        // Limit the influence of a single empty query. Learn across date
        // ranges, including when a language repeatedly yields no links.
        const samples=past.filter(p=>p.key===variant&&p.done);
        const misses=samples.filter(p=>!p.total&&!p.added).length;
        const useful=samples.filter(p=>p.added>0).length;
        const applied=samples.filter(p=>p.ok>0).length;
        const evidence=(32*misses-12*useful-18*applied)/(samples.length+2);
        for(const [m,mode] of modes.entries())for(const [i,offset] of offsets.entries()){
          const from=Date.parse(boundary(months+offset+1,now)),to=Date.parse(boundary(months+offset,now));
          const overlaps=past.filter(p=>p.b>from&&p.a<to);
          const same=overlaps.filter(p=>p.key===variant&&p.mode===mode);
          let start=from,end=to;
          for(const width of [14,7,1]){
            if(!same.some(p=>p.done&&p.b-p.a<=(end-start)*1.15&&Math.min(p.b,end)-Math.max(p.a,start)>=.9*(end-start)))break;
            let best=Infinity,chosen=start;
            for(let a=start;a<end;a+=width*ms){
              const b=Math.min(a+width*ms,end);
              const visits=same.reduce((n,p)=>n+(p.done?Math.max(0,Math.min(b,p.b)-Math.max(a,p.a))/(b-a):0),0);
              if(visits<best){best=visits;chosen=a}
            }
            start=chosen;end=Math.min(end,start+width*ms);
          }
          const hits=same.filter(p=>p.b>start&&p.a<end);
          const complete=hits.some(p=>p.done);
          // A mixed search can also return the same results as its narrower
          // reply-only and URL variants. Penalize overlap without recording
          // those variants as completed or dropping any part of the plan.
          const related=overlaps.filter(p=>(p.mode===mode||p.mode===null)&&
            (p.key===variant||(p.key==="url"&&term==="url")));
          const retry=related.reduce((cost,p)=>Math.max(cost,
            p.repeatCost*(Math.min(end,p.b)-Math.max(start,p.a))/(end-start)),0);
          const priority=term==="url"?(variant==="url"?0:6):variant==="pass"?1:v*2+8;
          const score=(offset>=6?50:0)+(complete?55:(hits.length?2:0))+30*retry+
            evidence+(overlaps.length?3:0)+i+((v+i)%6)*2+priority+(m===1?4:m*8)-
            (hits[0]?.yield||0);
          candidates.push({score,v,primary:term==="url"||variant==="pass"||useful>0,
            slot:[v,m,stamp(start),stamp(end)]});
        }
      }
      candidates.sort((a,b)=>a.score-b.score);
      cursor.order=[];
      // Save the placement of broad searches as well. Older cursors keep
      // the historical index mapping when resumed after an upgrade.
      cursor.wideOrder=Array.from({length:xLimit(includeTrial)},(_,i)=>i).map(i=>{
        const r=xRound(months,i,now);
        const prior=past.find(p=>p.key===r.term&&p.mode===r.replies&&p.a===Date.parse(r.since)&&p.b===Date.parse(r.until));
        const rank=(r.term==="trial"?100:0)+(!r.since||r.until<=boundary(months+6,now)?40:0)+
          (prior?.done?20:0)+10*(prior?.repeatCost||0)+i/2;
        return {i,rank};
      }).sort((a,b)=>a.rank-b.rank).map(r=>r.i);
      while(candidates.length){
        const prev=cursor.order.at(-1);
        const different=c=>!prev||c.v!==prev[0]&&c.slot[3]!==prev[3];
        // Interleave exploratory phrases with direct links and productive
        // phrases. Never let a run of untried languages crowd out both.
        let idx=cursor.order.length%3===2?-1:candidates.findIndex(c=>c.primary&&different(c));
        if(idx<0)idx=candidates.findIndex(different);
        cursor.order.push(candidates.splice(Math.max(0,idx),1)[0].slot);
      }
      if(replyFirst)cursor.order=prioritizeReplies(cursor.order,months,now,history,false);
    }
    const rounds=cursor.order.map(([v,m,since,until])=>{
      const [variant,term,text]=variants[v],replies=modes[m];
      const query=text+" since:"+since+" until:"+until+(replies===null?"":replies?" filter:replies":" -filter:replies");
      return {variant,term,replies,since,until,url:"https://x.com/search?f=live&q="+encodeURIComponent(query)};
    });
    // Retain the broad and open-ended queries for older posts.
    const wide=Array.from({length:xLimit(includeTrial)},(_,i)=>xRound(months,cursor.wideOrder?.[i]??i,now));
    wide.forEach((round,i)=>rounds.splice((i+1)*9,0,round));
    return rounds;
  }
  const redditModes=[["posts","relevance"],["comments","relevance"],["posts","new"],["comments","new"]];
  // Each profile owns alternating weeks. Persist subdivisions across resumes.
  function fieldPlan(months,now,cursor,partner=false,history=[],replyFirst=false){
    if(!cursor.fieldWindows){
      const ms=86400000,stamp=t=>new Date(t).toISOString().slice(0,10);
      const start=Date.parse(boundary(months+6,now)),end=Date.parse(boundary(months,now));
      const slots=["reply","post","ref","pass","post","reply","post","reply","pass","post",
        "post","reply","ref","post","week","reply","post","pass","reply","post"];
      const bands=[];
      for(let n=0,b=end;b>start;n++,b-=7*ms){
        if(Boolean(n%2)!==partner)continue;
        const a=Math.max(start,b-7*ms);
        const reads=history.filter(([key,l,r,,result])=>result==="read"&&
          ["referral","url","ref"].includes(key)&&Date.parse(l)<b&&Date.parse(r)>a);
        const width=reads.some(v=>v[5]>0)?1:reads.length?3:7;
        const band=[];
        for(let t=b;t>a;t-=width*ms)band.push([stamp(Math.max(a,t-width*ms)),stamp(t)]);
        bands.push(band);
      }
      const spans=[];
      for(let index=0;bands.some(b=>b[index]);index++)for(const b of bands)if(b[index])spans.push(b[index]);
      cursor.fieldWindows=[];
      const unique=new Set();
      for(let cycle=0;cycle<slots.length;cycle++)for(let j=0;j<spans.length;j++){
        const [since,until]=spans[j],kind=slots[(j+cycle)%slots.length];
        const key=kind+since;
        if(!unique.has(key)){unique.add(key);cursor.fieldWindows.push([kind,since,until])}
      }
      if(replyFirst)cursor.fieldWindows=prioritizeReplies(cursor.fieldWindows,months,now,history,true);
    }
    return cursor.fieldWindows.map(([kind,since,until])=>{
      const variant=kind==="reply"||kind==="post"?"referral":kind;
      const [,term,text]=variants.find(([id])=>id===variant);
      const replies=kind==="reply"?true:kind==="post"?false:null;
      const query=text+" since:"+since+" until:"+until+(replies===null?"":replies?" filter:replies":" -filter:replies");
      return {variant,term,replies,since,until,url:"https://x.com/search?f=live&q="+encodeURIComponent(query)};
    });
  }
  function redditSearch(index){
    const [type,sort]=redditModes[index]||redditModes[0];
    const url=new URL("https://www.reddit.com/search/");
    url.search=new URLSearchParams({q:"Claude guest pass",type,sort,t:"all"}).toString();
    return url.href;
  }
  function thread(raw,kind){
    try {
      const u=new URL(raw);
      if(!kind || source(u.href)!==kind || u.username || u.password)return "";
      const p=u.pathname.replace(/\/$/,"");
      if(kind==="X"&&/^\/\w{1,32}\/status\/\d+$/.test(p))return "https://x.com"+p;
      if(kind==="Facebook"){
        if(/^\/(?:groups\/[\w.-]+\/(?:posts|permalink)|[\w.-]+\/posts)\/[\w.-]+$/.test(p))
          return "https://www.facebook.com"+p;
        const story=u.searchParams.get("story_fbid"),id=u.searchParams.get("id");
        if(/^\/(?:permalink|story)\.php$/.test(p)&&story&&id&&/^[\w-]+$/.test(story)&&/^\d+$/.test(id))
          return "https://www.facebook.com"+p+"?story_fbid="+story+"&id="+id;
      }
      if(kind==="Reddit"&&/^\/(?:r\/\w+\/)?comments\/\w+(?:\/[\w%.-]+(?:\/\w+)?)?$/i.test(p))
        return "https://www.reddit.com"+p+"/";
    }catch{}
    return "";
  }
  globalThis.Invite = {parse,extract,source,xAccess,xTabAccess,classify,shorts,contextRE,inviteContext,shortAllowed,cutoff,day,xSearch,xRound,xRounds,xLimit,xSchedule,discoveryPlan,fieldPlan,variants,thread,redditSearch,redditModes};
})();
