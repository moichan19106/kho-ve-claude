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
      /\bguest\s*pass(?:es)?\b|\b(?:referral|invite|invitation)\s+link\b|\b(?:pro\s+trial|free\s+trial|trial\s+(?:link|pass))\b|vé mời|lời mời|mã giới thiệu|dùng thử/i.test(text)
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
      if(referralSearch&&/^(?:(?:from|từ)\s+)?(?:www\.)?claude\.ai\/?$/i.test(s)){preview=true;continue}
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
  function classify(text,path="") {
    const s = text.normalize("NFD").replace(/\p{M}/gu,"").toLowerCase().replace(/đ/g,"d").replace(/[’']/g,"'").replace(/\s+/g," ");
    const unknown = reason => ({state:"unknown",reason});
    if (/checking your browser|verify (?:that )?you are human|performing security verification|just a moment|challenges\.cloudflare|xac minh ban la nguoi|xac minh bao mat|verify you are not a bot|security check|xac minh ban la con nguoi/.test(s))
      return {...unknown("Cần xác minh trình duyệt"),throttle:true,block:"challenge"};
    if (/too many requests|rate limit|qua nhieu yeu cau/.test(s)) return {...unknown("Trang giới hạn yêu cầu"),throttle:true,block:"rate"};
    if(/^\/(?:referral|ref)\/?$/i.test(path))return {state:"broken",reason:"Thiếu mã sau /referral/ hoặc /ref/"};
    if(/\bpage not found\b|\b404 not found\b|khong tim thay trang|trang khong ton tai/.test(s))
      return {state:"broken",reason:"Trang không tồn tại (404)"};
    if (/not (?:available|eligible) for (?:you|your account)|not eligible|isn't available (?:to|for) you|khong du dieu kien|khong kha dung (?:cho|voi) (?:ban|tai khoan)/.test(s))
      return unknown("Tài khoản có thể không đủ điều kiện");
    const dead = /\b(?:link|referral|invite|invitation|guest pass|pass|offer|trial|promotion)\b (?:is |has |was |has been |has already been |is currently |is now )?(?:unavailable|unvailable|not available|no longer (?:available|valid|active)|expired|invalid|already (?:used|redeemed|claimed)|fully claimed|redeemed|used up|claimed)\b|\b(?:invalid|expired) (?:referral |invite |invitation )?(?:link|pass|invitation)\b|(?:no|out of) (?:more )?guest passes (?:left|available|remaining)|all (?:the )?(?:guest )?passes (?:have been |have already been |are )?(?:claimed|used|redeemed)|(?:lien ket|duong dan|loi moi|ve|uu dai|ma gioi thieu)(?: nay)? (?:hien |da |da duoc )?(?:khong (?:con )?(?:kha dung|hop le|san co)|het han|het luot|su dung|duoc su dung)/.test(s)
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
  globalThis.Invite = {parse,extract,source,xAccess,xTabAccess,classify,shorts,contextRE,inviteContext,shortAllowed,cutoff,day,thread};
})();
