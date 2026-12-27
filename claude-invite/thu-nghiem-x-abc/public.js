// Operates only in an extension-owned, background X search or discussion tab.
// Observe responses already requested by the page. Never make a request.
function xPublic(method,expected,first,last){
 if(location.origin!=="https://x.com"||location.href!==expected)return null;
 const name="__kvcPublicRead";
 if(method==="get"){
   const s=window[name];return s?{rows:s.rows.splice(0),responses:s.responses,limit:s.limit}:null;
 }
 if(method==="end"){window[name]?.end();return true}
 if(window[name])return true;
 const state=window[name]={rows:[],responses:0,limit:false};
 const isPublic=url=>{
   try{
     const u=new URL(url,location.href);
     return u.origin===location.origin&&/\/(SearchTimeline|TweetDetail|TweetResultByRestId)$/.test(u.pathname);
   }catch{return false}
 };
 function parse(obj){
   if(!document.hidden||location.href!==expected||!obj||window[name]!==state)return;
   if(obj.errors?.some?.(e=>e.code===88))state.limit=true;
   state.responses++;
   const list=[obj.data],seen=new Set();
   while(list.length){
     const t=list.pop();
     if(!t||typeof t!=="object")continue;
     if(t.__typename==="Tweet"&&t.legacy){
       const u=t.core?.user_results?.result, x=t.legacy;
       if(!u||u.privacy?.protected===true||u.legacy?.protected===true||t.tombstone||x.retweeted_status_result||t.limitedActionResults?.limited_actions?.some?.(a=>a.action==='View'))continue;
       const id=t.rest_id,screen=u.core?.screen_name||u.legacy?.screen_name;
       if(!/^\d{15,22}$/.test(id)||!/^\w{1,32}$/.test(screen)||seen.has(id))continue;
       seen.add(id);
       const stamp=new Date(x.created_at);
       if(!Number.isFinite(stamp.getTime()))continue;
       const day=new Date(stamp.getTime()+7*3600000).toISOString().slice(0,10);
       if(day<first||day>last)continue;
       const note=t.note_tweet?.note_tweet_results?.result, text=note?.text||x.full_text||'';
       const out=new Set();
       for(const e of [...(x.entities?.urls||[]),...(note?.entity_set?.urls||[])]){
         if(typeof e.expanded_url==='string'&&/^https:\/\/(?:www\.)?claude\.ai\/(?:referral|ref)\/[\w-]{6,100}\/?(?:[?#]|$)/i.test(e.expanded_url))out.add(e.expanded_url.split(/[?#]/)[0].replace(/\/$/,''));
       }
       for(const m of text.matchAll(/(?:^|[\s([])(?:https?:\/\/)?(?:www\.)?claude\.ai\/(referral|ref)\/([A-Za-z0-9_-]{6,100})(?=$|[\s/?#),!])/gi))out.add('https://claude.ai/'+m[1]+'/'+m[2]);
       const views=Number(t.views?.count);
       state.rows.push({id,day,path:'/'+screen+'/status/'+id,urls:[...out],views:Number.isFinite(views)?views:null,shares:x.retweet_count??null,replies:x.reply_count??null,reply:!!x.in_reply_to_status_id_str,lang:x.lang||'',via:'net'});
       continue;
     }
     if(t.promotedMetadata||t.promoted_metadata)continue;
     for(const k in t)if(!/^(promotedMetadata|quoted_status_result|retweeted_status_result|user_results|core|legacy)$/.test(k))list.push(t[k]);
   }
 }
 const oldSend=XMLHttpRequest.prototype.send;
 function send(...args){
   this.addEventListener('load',()=>{
     try{
       if(this.status!==200||!isPublic(this.responseURL))return;
       parse(this.responseType==='json'?this.response:JSON.parse(this.responseText));
     }catch{}
   },{once:true});
   return Reflect.apply(oldSend,this,args);
 }
 XMLHttpRequest.prototype.send=send;
 const oldFetch=window.fetch;
 function fetchObserved(...args){
   const p=Reflect.apply(oldFetch,this,args);
   p.then(r=>{if(r.status===200&&isPublic(r.url))return r.clone().json().then(parse)}).catch(()=>{});
   return p;
 }
 window.fetch=fetchObserved;
 state.end=()=>{
   if(XMLHttpRequest.prototype.send===send)XMLHttpRequest.prototype.send=oldSend;
   if(window.fetch===fetchObserved)window.fetch=oldFetch;
   delete window[name];
 };
 window.addEventListener("pagehide",state.end,{once:true});
 document.addEventListener("visibilitychange",()=>{if(!document.hidden&&window[name]===state)state.end()},{once:true});
 return true;
}
