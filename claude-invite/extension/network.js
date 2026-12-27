(() => {
  const $=id=>document.getElementById(id);
  const names={"X":"X",posts:"Reddit · Bài viết",comments:"Reddit · Bình luận"};
  const tabs=new Map();
  const wait=ms=>new Promise(done=>setTimeout(done,ms));
  let stopped=false;
  function inspect(){
    const text=(document.body?.innerText||"").slice(0,2000);
    const code=performance.getEntriesByType("navigation")[0]?.responseStatus||0;
    if(code===429||/too many requests|rate limit exceeded/i.test(text))return {error:"Giới hạn truy cập"};
    if(code===403||/blocked by network security|verify you are human|just a moment/i.test(text))return {error:"Bị chặn hoặc cần xác minh"};
    if(code===401||/\/(?:login|i\/flow\/login)(?:\/|$)/.test(location.pathname))return {error:"Cần đăng nhập"};
    if(code>=400)return {error:"HTTP "+code};
    const count=selector=>document.querySelectorAll(selector).length;
    const n=count('article,shreddit-post,shreddit-comment,shreddit-search-post,shreddit-search-comment,search-telemetry-tracker,[data-testid="tweet"],[data-testid="post-container"],[data-testid="comment"],[data-testid="comment-container"],[data-testid="search-post"],[data-testid="search-comment"],[data-testid="search-result-post"],[data-testid="search-result-comment"]');
    const links=new Set([...document.querySelectorAll('a[href*="/comments/"]')].map(a=>a.pathname)).size;
    return {n,links};
  }
  function row(name){
    const tr=$("body").insertRow();tr.insertCell().textContent=names[name];
    const state=tr.insertCell(),number=tr.insertCell();
    state.textContent="Đang kết nối…";number.textContent="—";
    return (status,detail="—")=>{state.textContent=status;number.textContent=detail};
  }
  async function close(id){
    const info=tabs.get(id);if(!info)return;
    tabs.delete(id);
    const t=await chrome.tabs.get(id).catch(()=>null);
    if(t&&!t.active&&!Invite.xTabAccess(t)&&(t.url===info.url||t.pendingUrl===info.url))await chrome.tabs.remove(id).catch(()=>{});
  }
  chrome.webRequest.onErrorOccurred.addListener(d=>{
    const info=tabs.get(d.tabId);
    if(info&&d.frameId===0&&d.error!=="net::ERR_ABORTED")info.error=d.error.replace(/^net::/,"");
  },{urls:["https://www.reddit.com/*","https://x.com/*"],types:["main_frame"]});
  async function probe(name){
    const render=row(name),site=name==="X"?"X":"Reddit";
    const url=site==="X"?Invite.xSearch(1):Invite.redditSearch(name==="comments"?1:0);
    let id;
    try{
      const tab=await chrome.tabs.create({url,active:false});
      id=tab.id;
      const info={url};tabs.set(id,info);
      let ready=0;
      for(let i=0;i<52&&!stopped;i++){
        await wait(430);
        if(info.error){render(info.error);return false}
        const t=await chrome.tabs.get(id).catch(()=>null);
        if(!t){render("Tab đã đóng");return false}
        const access=site==="X"&&Invite.xTabAccess(t);
        if(access){render(access);return false}
        if(t.status!=="complete")continue;
        if(Invite.source(t.url)!==site){render("Không tới được trang");return false}
        const [{result}]=await chrome.scripting.executeScript({target:{tabId:id},func:inspect});
        if(result.error){render(result.error);return false}
        if(result.n||result.links){
          render("Đọc được",result.n+" mục"+(site==="Reddit"?" · "+result.links+" đường dẫn thảo luận":""));return true;
        }
        if(++ready>=15){render("Đã kết nối, chưa thấy bài");return true}
      }
      render("Hết thời gian kết nối");
    }catch{render(tabs.get(id)?.error||"Chrome không đọc được trang")}
    finally{if(id!=null)await close(id)}
    return false;
  }
  async function run(){
    $("retry").disabled=true;$("body").replaceChildren();
    $("status").textContent="Đang thử các trang tìm kiếm trong tab nền…";
    const x=probe("X");
    const reddit=await probe("posts");
    if(!stopped&&reddit)await probe("comments");
    else if(!stopped)row("comments")("Bỏ qua do lỗi kết nối Reddit");
    await x;
    $("status").textContent="Đã thử xong. Có thể đóng tab này.";
    $("retry").disabled=false;
  }
  window.addEventListener("pagehide",()=>{stopped=true;for(const id of tabs.keys())close(id)});
  $("home").onclick=async()=>{
    const url=chrome.runtime.getURL("panel.html");
    const t=(await chrome.tabs.query({currentWindow:true})).find(t=>t.url===url);
    if(t)await chrome.tabs.update(t.id,{active:true});else location.href=url;
  };
  $("retry").onclick=run;
  run();
})();
