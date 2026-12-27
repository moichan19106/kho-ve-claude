const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
const enabled = () => new Promise(resolve => chrome.extension.isAllowedIncognitoAccess(resolve));
const privateWindows = async () => (await chrome.windows.getAll({windowTypes:["normal","popup"]})).filter(w => w.incognito);
const dnr = chrome.declarativeNetRequest;
async function clearGuards(resetReaders=false) {
  const rules = (await dnr.getSessionRules()).filter(r=>r.id===1||r.id===2||(resetReaders&&r.id>=1000));
  if (rules.length) await dnr.updateSessionRules({removeRuleIds:rules.map(r => r.id)});
}
async function guard(tabId) {
  const hosts = ["claude.ai", ...Invite.shorts].map(h => h.replaceAll(".", "\\.")).join("|");
  const target = {tabIds:[tabId], resourceTypes:["main_frame"]};
  await dnr.updateSessionRules({addRules:[
    {id:1, priority:1, action:{type:"block"}, condition:target},
    {id:2, priority:2, action:{type:"allow"}, condition:{...target,regexFilter:"^https://(www\\.)?("+hosts+")/"}}
  ]});
}
function readNotice() {
  if (!/^https:\/\/(?:www\.)?claude\.ai$/.test(location.origin) ||
      !/^\/(?:(?:referral|ref)(?:\/[\w-]+)?\/?|login\/?|signup\/?|new\/?|onboarding\/?|upgrade\/?)?$/.test(location.pathname)) return null;
  // Only the verdict leaves the isolated script. Never return the page body.
  const status=performance.getEntriesByType("navigation")[0]?.responseStatus||0;
  return Invite.classify((document.title+" "+(document.body?.innerText||"")).slice(0,16000),location.pathname,status);
}
// Only in the newly-created private tab. Observe a copy of the matching
// response; never issue an extra request or forward the body to the panel.
function observeReferral(code) {
  if(!/^https:\/\/(?:www\.)?claude\.ai$/.test(location.origin)||
     location.pathname.replace(/\/$/,"")!=="/referral/"+code)return;
  const original=window.fetch;
  return new Promise(resolve=>{
    function finish(signal){
      clearTimeout(timer);
      if(window.fetch===watch)window.fetch=original;
      resolve(signal);
    }
    function watch(...args){
      const result=Reflect.apply(original,this,args);
      result.then(res=>{
        const u=new URL(res.url);
        if(res.status!==200||u.origin!==location.origin||u.pathname.replace(/\/$/,"")!=="/api/referral/code/"+code)return;
        return res.clone().json().then(body=>{
          if(body===null)return finish("noRecord");
          if(!body||typeof body.is_valid!=="boolean")return finish();
          if(body.code!==code)return finish("conflict");
          if(body.campaign==="claude_invite_contest")return finish("contest");
          if(!["claude_code_guest_pass","claude_code_guest_pass_a47c"].includes(body.campaign))return finish("otherCampaign");
          finish(body.is_valid?"guestValid":"guestInvalid");
        });
      }).catch(()=>{});
      return result;
    }
    const timer=setTimeout(()=>finish(),15000);
    window.fetch=watch;
  });
}
async function checkOne(raw, stopped, progress, known) {
  const input = Invite.parse(raw);
  const unknown = reason => ({state:"unknown",reason});
  if (!input) return unknown("Địa chỉ không hợp lệ");
  let id, winId, dest = input.short ? null : input.url;
  let ambiguous = false, interrupted, signal, observed=false, watching=false;
  function onNavigation(tabId,change,tab){
    if(tabId!==id||!tab.incognito||tab.windowId!==winId||!dest||watching||
       (!change.url&&change.status!=="loading")||Invite.parse(tab.url)?.url!==dest||!dest.includes("/referral/"))return;
    watching=true;
    chrome.scripting.executeScript({target:{tabId:id},world:"MAIN",injectImmediately:true,
      func:observeReferral,args:[dest.split("/").pop()]}).then(rows=>{
        if(rows[0]?.result)signal=rows[0].result;
      }).catch(()=>{}); // A navigation can finish before the response is available.
  }
  function onHeaders(req) {
    if(req.tabId!==id)return;
    const match=req.frameId===0&&dest&&req.type==="xmlhttprequest"&&
      new URL(req.url).pathname.replace(/\/$/,"")==="/api/referral/code/"+dest.split("/").pop();
    if(match&&req.statusCode===200)observed=true;
    if(!match&&req.type!=="main_frame"&&req.statusCode!==429)return;
    const verdict=Invite.classify("","",req.statusCode);
    if(verdict.throttle)interrupted=verdict;
  }
  function closeOnExit() {
    if (id != null) chrome.tabs.remove(id).catch(()=>{});
  }
  function observe(req) {
    const ref = Invite.parse(req.url);
    if (ref && !ref.short) {
      if (dest && dest.split("/").pop() !== ref.url.split("/").pop()) ambiguous = true;
      dest = ref.url;
    }
  }
  try {
    if (!await enabled()) return {halt:"Vào Chi tiết của tiện ích và bật Cho phép ở chế độ ẩn danh."};
    if ((await privateWindows()).length) return {halt:"Đang có cửa sổ ẩn danh. Đóng cửa sổ đó rồi bấm Kiểm tra để tiếp tục."};
    if (stopped()) return {cancelled:true};
    const win = await chrome.windows.create({incognito:true, type:"popup", focused:false, state:"minimized", url:"about:blank"});
    winId = win.id;
    id = win.tabs?.[0]?.id ?? (await chrome.tabs.query({windowId:winId}))[0]?.id;
    if (!win.incognito || id == null) return {halt:"Chrome chưa tạo được tab ẩn danh."};
    window.addEventListener("pagehide",closeOnExit,{once:true});
    // Some builds ignore the initial state of a new popup. Keep it blank
    // until Chrome confirms that the window is minimized.
    for(let attempt=0;attempt<10;attempt++){
      const current=await chrome.windows.get(winId);
      if(current.state==="minimized"&&!current.focused)break;
      if(attempt===9)return {halt:"Chrome không thu nhỏ được cửa sổ ẩn danh. Chưa tải vé."};
      if(attempt===0||attempt===3)await chrome.windows.update(winId,{state:"minimized",focused:false});
      await pause(100);
    }
    await guard(id);
    chrome.tabs.onUpdated.addListener(onNavigation);
    chrome.webRequest.onBeforeRequest.addListener(observe, {
      urls:["https://claude.ai/*","https://www.claude.ai/*"], types:["main_frame"], tabId:id
    });
    chrome.webRequest.onHeadersReceived.addListener(onHeaders,{
      urls:["https://claude.ai/*","https://www.claude.ai/*"], types:["main_frame","xmlhttprequest"],tabId:id
    });
    if (stopped()) return {cancelled:true};
    await chrome.tabs.update(id,{url:input.url});
    let last = unknown("Không đến được trang vé Claude"), previous="", repeats=0, loginAt=0;
    const start = Date.now();
    while (Date.now()-start < 32000) {
      await pause(350);
      if (stopped()) return {cancelled:true};
      if(interrupted)return interrupted;
      const wins = await privateWindows();
      if (wins.some(w => w.id !== winId) || (await chrome.tabs.query({windowId:winId})).length > 1)
        return {halt:"Phiên ẩn danh vừa thay đổi. Đóng các cửa sổ ẩn danh rồi kiểm tra lại."};
      const tab = await chrome.tabs.get(id);
      if (!tab.incognito || tab.windowId !== winId) return unknown("Tab kiểm tra đã thay đổi");
      if (!tab.url || !/^https:\/\/(?:www\.)?claude\.ai\//i.test(tab.url)) {
        previous="";
        if (tab.status === "complete" && Date.now()-start > 8500) break;
        continue;
      }
      observe({url:tab.url});
      if(input.short&&dest&&!ambiguous&&known?.has(dest))
        return {...unknown("Đích đã có trong kho"),dest};
      if (ambiguous) return unknown("Chuyển sang mã vé khác");
      try {
        const target={tabId:id};
        await chrome.scripting.executeScript({target, files:["core.js"],injectImmediately:true});
        const [{result}] = await chrome.scripting.executeScript({target,func:readNotice,injectImmediately:true});
        if (!result) {
          previous="";
          if(tab.status==="complete" && Date.now()-start>5000)break;
          continue;
        }
        if (!dest && !["login","broken"].includes(result.state) && !result.throttle) {
          last=unknown("Chưa xác nhận được đích của link rút gọn");
          previous="";
          if(tab.status==="complete" && Date.now()-start>5000)break;
          continue;
        }
        last = result;
        if (interrupted)return interrupted;
        if (last.throttle&&last.block!=="challenge") return last;
        if (last.state === "unknown") {
          previous="";
          if (last.block==="challenge") progress("Chờ xác minh trong cửa sổ ẩn danh…");
          else if (Date.now()-start > 7500) break;
          continue;
        }
        if(last.state==="login" && previous!=="login") loginAt=Date.now();
        repeats = last.state === previous ? repeats+1 : 1;
        previous = last.state;
        if (repeats >= 2 && tab.status === "complete" && (last.state!=="login" || Date.now()-loginAt>1800))
          return {...last,dest,signal:observed?signal:undefined};
      } catch { previous=""; } // The document may have navigated during injection.
    }
    return {...(last.state === "unknown" ? last : unknown("Thông báo chưa ổn định")),dest,signal:observed?signal:undefined};
  } catch {
    return {halt:"Tab bị đóng hoặc Chrome không đọc được trang. Đã giữ vé trong hàng đợi."};
  } finally {
    window.removeEventListener("pagehide",closeOnExit);
    chrome.tabs.onUpdated.removeListener(onNavigation);
    chrome.webRequest.onBeforeRequest.removeListener(observe);
    chrome.webRequest.onHeadersReceived.removeListener(onHeaders);
    if (id != null) {
      const tab = await chrome.tabs.get(id).catch(()=>null);
      if (tab?.incognito && tab.windowId === winId) await chrome.tabs.remove(id).catch(()=>{});
    }
    await clearGuards();
  }
}
