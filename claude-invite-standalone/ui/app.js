(() => {
"use strict";
const $=id=>document.getElementById(id);
const icon=window.uiIcon;
const statusIcons={all:"ticket",ok:"ok",todo:"clock",pending:"clock",unknown:"help",login:"info",broken:"broken",dead:"dead"};
function caption(el,name,text){
  if(el.dataset.glyph===name&&el.textContent===text)return;
  el.dataset.glyph=name;
  el.replaceChildren(icon(name),text);
}
function setTheme(value){
  const dark=value==="dark";
  if(document.documentElement.dataset.theme===value)return;
  document.documentElement.dataset.theme=dark?"dark":"light";
  const btn=$("theme");
  btn.title=dark?"Chuyển sang giao diện sáng":"Chuyển sang giao diện tối";
  btn.setAttribute("aria-label",btn.title);
  btn.replaceChildren(icon(dark?"sun":"moon",18));
}
async function rpc(request){
  const r=await window.pywebview.api.call(request);
  if(r.error)throw Error(r.error);
  return r.data;
}
let holds={},checkingTicket=false;
async function confirmTicket(id){
  if(checkingTicket||!confirm("Mở Chrome ẩn danh để kiểm tra vé #"+id+"? Nếu có yêu cầu xác minh, hãy hoàn tất trong cửa sổ đó. Không cần nhận ưu đãi. Đóng cửa sổ để hủy."))return;
  checkingTicket=true;
  try{
    const result=await rpc({cmd:"confirm_ticket",id,confirmed:true});
    toast("Vé #"+id+" · "+names[result.state]);
  }finally{
    checkingTicket=false;
    await refresh();
  }
}
function showHolds(current,ticket,details={}){
  holds=current||{};
  const box=$("holds");
  box.replaceChildren();
  box.hidden=!Object.keys(holds).length;
  for(const [source,code] of Object.entries(holds)){
    const row=node("div","","bar");
    if(source==="claude.ai"&&ticket){
      const action=button("Xác minh vé #"+ticket,()=>confirmTicket(ticket));
      action.disabled=checkingTicket;
      row.append(node("span",checkingTicket?"Đang chờ trong Chrome ẩn danh…":"Claude yêu cầu xác minh · "+(details[source]||code),"danger"),action);
      box.append(row);
      continue;
    }
    row.append(node("span",source+" · "+(details[source]||String(code).replace(/^http_/,"HTTP "))+" · Tạm dừng truy cập","danger"),
      button("Xác nhận đã xử lý",async()=>{
        if(!confirm("Bạn đã xử lý xong yêu cầu của "+source+" và có thể truy cập lại? Không tự chạy lại phiên."))return;
        await rpc({cmd:"resolved",source,confirmed:true});await refresh();
      }));
    box.append(row);
  }
  $("network").disabled=!!holds.X&&!["login","http_401","verification"].includes(holds.X);
  $("warning").hidden=!holds.X&&!holds["claude.ai"];
  $("warning").textContent=holds.X?"X đang dừng · "+String(holds.X).replace(/^http_/,"HTTP ")+". Xem cảnh báo trên màn hình chính.":
    holds["claude.ai"]?"Chưa thể kiểm tra vé trên Claude. Tạm dừng tìm X.":"";
}
function node(tag,text,cls=""){
  const el=document.createElement(tag);
  if(cls)el.className=cls;
  if(text!=null)el.textContent=text;
  return el;
}
function button(text,fn,cls,glyph){
  const b=node("button",text,cls);
  if(glyph)b.prepend(icon(glyph,15));
  b.onclick=wrap(fn);
  return b;
}
const wrap=fn=>async(...args)=>{try{await fn(...args)}catch(e){toast(e.message||"Thao tác không thành công.")}};
let toastTimer;
function toast(text,undo){
  clearTimeout(toastTimer);
  const t=$("toast");
  (document.querySelector("dialog[open]")||document.body).append(t);
  t.textContent=text;t.hidden=false;
  if(undo)t.append(button("Hoàn tác",undo,"","restore"));
  toastTimer=setTimeout(()=>t.hidden=true,undo?9000:4700);
}
const names={all:"Tất cả",ok:"Đã áp dụng",todo:"Cần kiểm tra",dead:"Không khả dụng",broken:"Link lỗi",pending:"Chờ kiểm tra",login:"Chỉ đăng nhập",unknown:"Chưa rõ"};
const modes={find:"Tìm vé mới",review:"Kiểm tra lại kho",single:"Kiểm tra một vé"};
const title={home:"Kho vé",vault:"Lưu trữ",logs:"Lịch sử"};
const tips={home:"Bấm số vé để xem chi tiết. Chọn Gỡ để chuyển vé vào lưu trữ.",vault:"Khôi phục vé để kiểm tra lại hoặc đưa về kho.",logs:"Xem kết quả từng nguồn, lý do kết thúc và những thay đổi gần đây."};
const dateStr=s=>s?s.split("-").reverse().join("/"):"Chưa rõ";
const when=t=>t?new Date(t).toLocaleString("vi-VN",{hour:"2-digit",minute:"2-digit",day:"2-digit",month:"2-digit",year:"numeric"}):"—";
const elapsed=t=>[Math.floor(t/3600000),Math.floor(t/60000)%60,Math.floor(t/1000)%60].map(x=>String(x).padStart(2,"0")).join(":");
const label=id=>"#"+String(id).padStart(4,"0");
let view="home",offset=0,job,busy=false,drawKey="",gen=0,formMode,oneId;
const active=j=>j&&j.status!=="done";
function totals(j,source){
  const g={all:0,pending:0,ok:0,fresh:0,added:0,archived:0};
  for(const r of j.counts){
    if(source&&r.source!==source)continue;
    g.all+=r.n;g[r.state]=(g[r.state]||0)+r.n;
    if(r.fresh)g.added+=r.n;
    if(r.fresh&&r.state==="ok")g.fresh+=r.n;
  }
  return g;
}
const termLabels={url:"URL /referral/ và /ref/",pass:"Claude guest pass(es)",trial:"Claude Pro trial"};
function appliedText(j,t=totals(j)){
  return j.mode==="find"?t.fresh+" vé mới đã áp dụng · "+(t.ok-t.fresh)+" vé cũ kiểm tra lại đã áp dụng":t.ok+" đã áp dụng";
}
function feeds(j,target){
  target.replaceChildren();
  for(const name of j.config.sources||[]){
    const s=j.progress.sources?.[name]||{},t=totals(j,name);
    const line=node("div");
    const mode=name==="Reddit"&&s.page?" · "+s.page:s.term?
      " · Lượt "+s.round+"/"+(s.totalRounds||(j.config.includeTrial===false?16:24))+(j.status==="done"?"":" · "+termLabels[s.term]+" · "+(s.replies?"Trả lời":"Bài gốc")):"";
    const extra=(s.repeated?"  ·  "+s.repeated+" lượt trùng trong phiên":"")+(s.filtered?"  ·  "+s.filtered+" loại theo ngày":"")+
      (s.ignored?"  ·  "+s.ignored+" link rút gọn bị lọc":"")+(s.cached?"  ·  "+s.cached+" bài đã đọc gần đây":"")+
      (s.revisited?"  ·  "+s.revisited+" bài từng gặp":"")+(s.failed?"  ·  "+s.failed+" bài lỗi":"");
    const partial=name==="X"&&s.round&&s.round<(s.totalRounds||(j.config.includeTrial===false?16:24))&&s.status==="Đã đọc hết nội dung tải được";
    const status=s.blocked&&s.status?s.status:j.status==="paused"?"Đã tạm dừng":j.status==="done"&&s.searchError?"Có lượt tìm không đọc được":
      j.status==="done"&&partial?"Kết thúc trước khi tìm đủ lượt":s.status||"Chờ Chrome";
    line.append(node("b",name+"  ·  "+t.added+" link mới  ·  "+t.fresh+" đã áp dụng"),
      node("span",mode+"  ·  "+status,"sub"));
    target.append(line);
    target.append(node("div",(s.blocks||0)+" mục đọc  ·  "+(s.candidates||0)+" lượt thấy link (gồm trùng)"+extra,"sub"));
    if(name==="X"&&j.progress.xInputs){
      const {panel=0,reader=0,agent=0,unmarked=0}=j.progress.xInputs;
      target.append(node("div","Lượt gửi vào kho · "+(panel?"Tiện ích "+panel:"Trình duyệt riêng "+reader)+" · Agent "+agent+
        (unmarked?" · Chưa phân loại "+unmarked:""),"sub"));
    }
    if(s.newPosts||s.partial||s.empty)target.append(node("div",(s.newPosts||0)+" bài chưa gặp · "+(s.partial||0)+" lượt đọc một phần · "+(s.empty||0)+" lượt trống","sub"));
    const inventory=j.progress.inventory?.[name],passed=Math.max(0,(s.candidates||0)-(s.filtered||0)-(s.repeated||0));
    if(passed){
      const parts=[passed+" lượt qua lọc"];
      if(inventory){
        parts.push((inventory.known||0)+" đã có trong kho",(inventory.archived||0)+" đã lưu trữ");
        if(inventory.invalid)parts.push(inventory.invalid+" địa chỉ sai định dạng");
        if(inventory.merged)parts.push(inventory.merged+" đích trùng sau chuyển hướng");
        if(inventory.mergedArchived)parts.push(inventory.mergedArchived+" đích đã lưu trữ");
      }else if(j.status==="done"&&!t.added)parts.push("Phiên cũ chưa ghi riêng số trùng trong kho");
      target.append(node("div",parts.join("  ·  "),"sub"));
    }
    if(s.searchError)target.append(node("div",s.searchError+" · Lượt bị bỏ qua "+s.blankRounds.join(", "),"danger"));
    if(s.posts||s.queuedPosts||s.cards||s.failed||s.expanded){
      const info=[];
      if(s.failed)info.push(s.failed+" bài mở lỗi, chưa đọc đủ");
      if(s.expanded)info.push(s.expanded+" link t.co có đích Claude trong bài");
      if(s.cards)info.push(s.cards+" thẻ chỉ hiện tên miền Claude");
      if(s.completeThreads!=null){
        info.push("Đọc đủ phản hồi trực tiếp · "+s.completeThreads+"/"+s.posts+" bài");
        info.push(s.directReplies+" trực tiếp · "+s.nestedReplies+" lồng nhau");
        if(s.unknownReplies)info.push(s.unknownReplies+" mục chưa rõ bài cha");
      }else if(s.posts)info.push("Đã mở "+s.posts+" bài xem bình luận");
      if(s.queuedPosts&&j.status!=="done"&&!s.blocked)info.push(s.queuedPosts+" bài chờ");
      if(s.skipped)info.push(s.skipped+" bài chưa đọc do lỗi liên tiếp");
      target.append(node("div",info.join("  ·  "),"sub"));
    }
    if(name==="X"&&s.searches){
      const info=[];
      for(const [term,label] of Object.entries(termLabels)){
        if(!s.searches[term])continue;
        const a=j.keywords?.find(k=>k.term===term);
        info.push(label+" · "+(a?.added||0)+" mới, "+(a?.ok||0)+" đã áp dụng");
      }
      const detail=node("div",info.join("    |    "),"sub");
      detail.title="Tính theo nhóm tìm thấy link mới đầu tiên, gồm cả bình luận của bài đó.";
      target.append(detail);
    }
    if(j.status==="done"&&s.lastError&&s.lastError!==status)target.append(node("div","Lỗi gần nhất · "+s.lastError,"sub"));
  }
}
function session(j){
  job=j;busy=!!active(j);
  $("find").disabled=busy||!!holds["claude.ai"];
  $("find").title=holds["claude.ai"]?"Chưa thể kiểm tra vé · "+holds["claude.ai"]:"";
  $("review").disabled=busy||!!holds["claude.ai"];
  $("review").title=holds["claude.ai"]?"Kiểm tra vé đang dừng · "+holds["claude.ai"]:"";
  $("session").hidden=!j||!busy;
  if(!busy)return;
  const t=totals(j),paused=j.status==="paused";
  $("session").classList.toggle("paused",paused);
  $("sessionName").textContent=modes[j.mode]+" #"+j.id+(paused?" · Tạm dừng":"")+(j.mode==="find"&&j.config.light!==false?" · Tải nhẹ":"");
  $("time").textContent=elapsed(j.elapsed)+(j.config.untilFirst?" · Đến 1 vé mới":j.config.minutes?" / "+j.config.minutes+" phút":"");
  caption($("toggle"),paused?"play":"pause",paused?"Tiếp tục":"Tạm dừng");
  $("toggle").disabled=paused&&!!(holds["claude.ai"]||(j.mode==="find"&&holds.X));
  if(j.config.untilFirst)$("progress").removeAttribute("value");
  else $("progress").value=j.mode==="find"?100*j.elapsed/(j.config.minutes*60000):100*(t.all-t.pending)/(t.all||1);
  const info=paused?j.reason:holds["claude.ai"]?"Đang dừng phiên · Claude · "+holds["claude.ai"]:
    j.progress.current?"Đang kiểm tra "+label(j.progress.current):j.progress.sources?"Đang chạy":"Đang khởi động tiến trình riêng…";
  $("summary").textContent=info+"  ·  "+(t.all-t.pending-t.archived)+" đã kiểm tra  ·  "+t.pending+" chờ  ·  "+appliedText(j,t)+(t.archived?"  ·  "+t.archived+" đã gỡ":"");
  feeds(j,$("feed"));
}
function renderCards(counts){
  const t=k=>counts[k]||0;
  $("archCount").textContent=t("archive");
  $("cards").hidden=view!=="home";
  if(view!=="home")return;
  const todo=t("pending")+t("login")+t("unknown");
  $("cards").replaceChildren(...Object.entries({all:todo+t("ok")+t("dead")+t("broken"),ok:t("ok"),todo,dead:t("dead"),broken:t("broken")}).map(([key,n])=>{
    const b=button("",()=>{$("state").value=key;reset()},key+($("state").value===key?" active":""));
    b.setAttribute("aria-pressed",String($("state").value===key));
    b.append(node("span",key==="all"?"Tổng trong kho":names[key]),node("b",n),icon(statusIcons[key],22));
    return b;
  }));
}
async function archive(id,value){
  const res=await rpc({cmd:"archive",ids:[id],value});
  if(res.ids.length)toast((value?"Đã gỡ vé ":"Đã khôi phục vé ")+label(id),()=>archive(id,!value));
  await refresh();
}
async function copy(url){
  try{await navigator.clipboard.writeText(url)}
  catch{
    const area=node("textarea");area.value=url;document.body.append(area);area.select();
    const copied=document.execCommand("copy");area.remove();
    if(!copied)throw Error("Không thể chép link vào clipboard.");
  }
  toast("Đã chép link");
}
function showDetail(r,text){
  $("detailTitle").textContent="Vé "+label(r.id);
  const body=$("detailBody"), parsed=Invite.parse(r.url);
  const url=parsed?parsed.url.slice(0,parsed.url.lastIndexOf("/")+1)+"•••"+parsed.url.split("/").pop().slice(-5):"—";
  body.replaceChildren();
  for(const [key,value] of [["Liên kết",url],["Nguồn",r.source],["Ngày đăng",dateStr(r.posted)],["Lần kiểm tra",when(r.checked)],["Trạng thái",text]]){
    const row=node("div","","fact");
    row.append(node("span",key),node("b",value));body.append(row);
  }
  const note=node("p",r.reason||"Chưa có thông báo kiểm tra.","note");
  note.prepend(icon("info"));body.append(note);
  $("copyDetail").hidden=!!r.archived;
  $("copyDetail").onclick=wrap(()=>copy(r.url));
  $("detail").showModal();
}
function table(data){
  const key=JSON.stringify([view,offset,busy,data.items,data.total,job?.progress?.current,holds["claude.ai"]]);
  if(key===drawKey)return;
  drawKey=key;
  $("rows").replaceChildren(...data.items.map(r=>{
    const tr=node("tr"),id=node("td"),state=node("td"),actions=node("td","","right");
    const parsed=Invite.parse(r.url);
    const prefix=parsed&&!parsed.short?"/"+parsed.url.split("/")[3]+"/":parsed?new URL(parsed.url).hostname+"/":"";
    const snippet=node("code",prefix+"•••"+r.url.split("/").pop().slice(-5));
    snippet.title=parsed&&!parsed.short?"Đã có mã trong đường dẫn Claude":"Link rút gọn chưa xác nhận được mã Claude";
    const tag=node("span",busy&&job.status==="running"&&job.progress.current===r.id?"Đang kiểm tra":names[r.state],"badge "+r.state);
    if(r.state==="broken"&&tag.textContent===names.broken)tag.textContent=r.reason.startsWith("Thiếu mã")?"Thiếu mã":"Trang không tồn tại";
    if(r.state==="unknown"&&tag.textContent===names.unknown){
      const labels=[
        [/^Đích Claude|^Đích không phải/,"Sai đường dẫn"],[/^Đích ngoài|^Đã chặn đích/,"Đích khác"],
        [/^Cần xác minh/,"Cần xác minh"],[/giới hạn yêu cầu/,"Bị giới hạn"],[/đủ điều kiện/,"Điều kiện tài khoản"],
        [/^Chưa thấy thông báo/,"Thiếu thông báo"],[/^Không kết nối|^Lỗi mạng/,"Lỗi mạng"],
        [/^Hết thời gian/,"Quá thời gian"],[/^Không đọc được|^Không thấy cửa sổ/,"Không đọc được"],
        [/^Thời hạn/,"Khác 7 ngày"],[/^Có cả hai/,"Mâu thuẫn"],[/^Chuyển sang mã/,"Mã khác"],
        [/link rút gọn/,"Chưa rõ đích"]
      ];
      tag.textContent=labels.find(([pattern])=>pattern.test(r.reason))?.[1]||names.unknown;
    }
    const details=button(label(r.id),()=>showDetail(r,tag.textContent),"idBtn");
    details.title="Xem chi tiết vé "+label(r.id);
    details.append(snippet);id.append(details);
    tag.title=r.reason;tag.prepend(icon(statusIcons[r.state],14));state.append(tag);
    if(r.archived)actions.append(button("Khôi phục",()=>archive(r.id,false),"","restore"));
    else{
      const check=button("Kiểm tra",()=>showForm("single",r.id),"checkBtn","scan");
      check.disabled=busy||!!holds["claude.ai"];
      if(holds["claude.ai"])check.title="Kiểm tra vé đang dừng · "+holds["claude.ai"];
      const remove=button("Gỡ",()=>archive(r.id,true),"danger","archive");
      remove.title="Chuyển "+label(r.id)+" vào lưu trữ";
      actions.append(button("Chép",()=>copy(r.url),"copyBtn","copy"),check,remove);
    }
    const last=node("td",when(r.checked),"sub");
    if(!r.checked&&r.state!=="pending"){last.textContent="Từ V2";last.title="Không có thời điểm kiểm tra đầy đủ";}
    const source=node("td"),name=node("span",r.source,"source");
    if(["X","Facebook","Reddit"].includes(r.source)){
      name.dataset.site=r.source;
      name.prepend(icon(r.source,14));
    }else name.prepend(icon("upload",14));
    source.append(name);
    tr.append(id,source,node("td",dateStr(r.posted),"sub"),state,last,actions);
    return tr;
  }));
  $("range").textContent=data.total?(offset+1)+" – "+(offset+data.items.length)+" trong "+data.total+" vé":"0 vé";
  $("prev").disabled=offset===0;$("next").disabled=offset+50>=data.total;
  $("empty").hidden=!!data.items.length;
  $("empty").textContent="Không có vé phù hợp. Thử đổi bộ lọc hoặc từ khóa.";
}
function reuseSearch(cfg){
  if(busy)return;
  $("months").value=String(cfg.months);
  $("duration").value=cfg.untilFirst?"first":[15,30,60].includes(cfg.minutes)?String(cfg.minutes):"custom";
  $("minutes").value=cfg.minutes;
  $("duration").onchange();

  for(const key of ["threads","more","light","unknownDates","wide","includeTrial"]){
    $(key).checked=cfg[key]??$(key).defaultChecked;
  }
  showForm("find");
}
function history(data){
  const h=$("history");h.replaceChildren();
  function box(text){
    const el=node("div","","box"),heading=node("h2",text);
    heading.prepend(icon(["history","ticket","clock"][h.childElementCount],19));
    el.append(heading);h.append(el);return el;
  }
  const runs=box("20 phiên gần nhất");
  if(!data.jobs.length)runs.append(node("p","Chưa có phiên chạy nào."));
  for(const j of data.jobs){
    const line=node("div","","entry"),t=totals(j),sources=node("div");
    line.append(node("b","#"+j.id+" · "+modes[j.mode]+" · "+when(j.started)+" · "+elapsed(j.elapsed)),
      node("div",(j.status==="paused"?"Tạm dừng · ":j.status==="running"?"Đang chạy · ":"Kết thúc · ")+j.reason+" · "+appliedText(j,t)+" · "+t.pending+" chờ"));
    feeds(j,sources);line.append(sources);
    if(j.mode==="find"){
      const cfg=j.config,info=node("div","","bar runSettings");
      const repeat=button("Dùng lại cài đặt",()=>reuseSearch(cfg),"","restore");
      repeat.disabled=busy||!!holds["claude.ai"];
      repeat.title="Mở biểu mẫu với cài đặt của phiên này";
      info.append(node("span",(cfg.untilFirst?"Đến 1 vé mới":cfg.minutes+" phút")+"  ·  "+(cfg.months?"Từ "+cfg.months+" tháng":"Mọi thời điểm")+
        "  ·  "+(cfg.threads?"Mở bình luận":"Không mở bình luận")+"  ·  "+(cfg.unknownDates?"Giữ bài thiếu ngày":"Bỏ bài thiếu ngày"),"sub"),repeat);
      line.append(info);
    }
    runs.append(line);
  }
  const stats=box("Kho hiện tại theo nguồn và tuổi bài");
  for(const s of data.stats){
    const age={month:"Dưới 31 ngày",half:"31 – 182 ngày",older:"Từ 183 ngày",unknown:"Không rõ ngày"}[s.age];
    stats.append(node("div",s.source+" · "+age+"   —   "+s.ok+" / "+s.n+" đã áp dụng","entry"));
  }
  const events=box("Thao tác gần đây");
  for(const e of data.events)events.append(node("div",when(e.at)+"   ·   "+(e.ticket?label(e.ticket)+" · ":"")+e.detail,"entry"));
}
async function refresh(){
  const current=++gen;
  try{
    const data=await rpc({cmd:"list",archive:view==="vault",query:$("query").value,source:$("source").value,state:$("state").value,offset});
    if(current!==gen)return;
    setTheme(data.theme||"light");
    $("clearFilters").disabled=!$("query").value&&!$("source").value&&$("state").value==="all";
    if(!data.items.length&&offset>0){offset=Math.max(0,offset-50);return refresh()}
    $("connection").className="ready";$("connection").textContent="Kho riêng trên máy";
    if(active(job)&&data.job?.status==="done")toast(data.job.reason+" · "+appliedText(data.job));
    showHolds(data.holds,data.challengeTicket,data.holdDetails);session(data.job);renderCards(data.counts);
    if(view==="logs"){
      const h=await rpc({cmd:"history"});if(current===gen)history(h);
    }else table(data);
  }catch(e){
    $("connection").className="";$("connection").textContent="Mất kết nối kho";
    $("find").disabled=$("review").disabled=true;
    if(!drawKey)toast(e.message);
  }
}
function reset(){offset=0;refresh()}
function page(key){
  view=key;$("title").textContent=title[key];$("tip").textContent=tips[key];
  for(const k in title)$(k).classList.toggle("selected",key===k);
  $("history").hidden=key!=="logs";$("inventory").hidden=key==="logs";
  $("importBtn").hidden=$("exportBtn").hidden=key!=="home";
  $("state").value="all";$("source").value=$("query").value="";reset();
}
function showForm(mode,id){
  formMode=mode;oneId=id;
  $("formTitle").textContent=mode==="single"?"Kiểm tra vé "+label(id):modes[mode];
  $("searchFields").hidden=$("advancedSearch").hidden=mode!=="find";
  $("reviewFields").hidden=mode!=="review";
  $("minutes").disabled=mode!=="find"||$("duration").value!=="custom";
  caption($("go"),mode==="find"?"play":"scan",mode==="find"?"Bắt đầu":"Kiểm tra");
  $("setup").showModal();
}
async function start(){
  $("go").disabled=true;
  try{
    const result=await rpc({cmd:"start",mode:formMode,id:oneId,scope:$("scope").value,sources:["X"],
      untilFirst:$("duration").value==="first",
      minutes:Number($("duration").value==="custom"?$("minutes").value:$("duration").value)||0,
      months:Number($("months").value),unknownDates:$("unknownDates").checked,wide:$("wide").checked,
      includeTrial:$("includeTrial").checked,more:$("more").checked,threads:$("threads").checked,light:$("light").checked});
    $("setup").close();session(result);await refresh();window.scrollTo(0,0);
  }finally{$("go").disabled=false}
}
async function control(action){
  await rpc({cmd:"control",job:job.id,action});await refresh();
}
async function ingest(){
  const files=[...$("file").files];
  if(files.reduce((n,f)=>n+f.size,0)>2e6)throw Error("Mỗi lần nhập tối đa 2 MB.");
  const text=[$("paste").value,...await Promise.all(files.map(f=>f.text()))].join("\n");
  const items=Invite.extract(text).map(v=>({url:v.url,from:files.length?"File TXT":"Đã dán"}));
  if(!items.length)return toast(/claude\.ai\/(?:referral|ref)\/?(?:\s|$)/i.test(text)?"Link thiếu mã vé sau /referral/ hoặc /ref/.":"Không thấy link hỗ trợ.");
  let n=0;
  for(let i=0;i<items.length;i+=250)n+=(await rpc({cmd:"import",items:items.slice(i,i+250)})).added;
  $("inputBox").close();$("paste").value=$("file").value="";
  toast("Thêm "+n+" vé · Bỏ qua "+(items.length-n)+" link trùng hoặc đã gỡ");page("home");
}
let booted=false;
async function init(){
  if(booted)return;booted=true;
  setTheme("light");
  for(const [id,glyph] of Object.entries({home:"ticket",vault:"archive",logs:"history",help:"help",
    review:"refresh",find:"plus",reload:"refresh",importBtn:"upload",exportBtn:"download",clearFilters:"clear",
    prev:"left",next:"right",network:"signal",stop:"stop",copyDetail:"copy",ingest:"plus",toTop:"up"})){
    $(id).prepend(icon(glyph));
  }
  for(const b of document.querySelectorAll(".bar .close"))b.replaceChildren(icon("close",20));
  document.querySelector(".searchBox").prepend(icon("search",18));
  $("theme").onclick=wrap(async()=>{
    const value=document.documentElement.dataset.theme==="dark"?"light":"dark";
    const result=await rpc({cmd:"theme",value});
    setTheme(result.theme);
  });
  $("reload").onclick=wrap(async()=>{
    $("reload").classList.add("spin");
    try{await refresh()}finally{setTimeout(()=>$("reload").classList.remove("spin"),500)}
  });
  $("clearFilters").onclick=()=>page(view);
  $("toTop").onclick=()=>window.scrollTo({top:0,behavior:"smooth"});
  window.addEventListener("scroll",()=>{$("toTop").hidden=window.scrollY<400},{passive:true});
  document.addEventListener("keydown",e=>{
    if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"&&!document.querySelector("dialog[open]")){
      e.preventDefault();if(view==="logs")page("home");$("query").focus();$("query").select();
    }
  });
  for(const k in title)$(k).onclick=()=>page(k);
  for(const [k,v] of Object.entries(names))$("state").add(new Option(k==="all"?"Mọi trạng thái":v,k));
  for(let i=0;i<=12;i++)$("months").add(new Option(i?"Từ "+i+" tháng":"Mọi thời điểm",i,false,i===3));
  for(const b of document.querySelectorAll(".close"))b.onclick=()=>b.closest("dialog").close();
  $("source").onchange=$("state").onchange=reset;
  let timer;
  $("query").oninput=()=>{clearTimeout(timer);timer=setTimeout(reset,160)};
  $("prev").onclick=()=>{offset-=50;refresh()};$("next").onclick=()=>{offset+=50;refresh()};
  $("help").onclick=()=>$("guide").showModal();
  $("review").onclick=()=>showForm("review");$("find").onclick=()=>showForm("find");
  $("network").onclick=wrap(async()=>{
    await rpc({cmd:"profile"});toast("Đóng cửa sổ đăng nhập sau khi hoàn tất.");
  });
  $("duration").onchange=()=>{$("minutes").disabled=$("customField").hidden=$("duration").value!=="custom"};
  $("options").onsubmit=e=>{e.preventDefault();wrap(start)()};
  $("toggle").onclick=wrap(()=>control(job.status==="paused"?"resume":"pause"));
  $("stop").onclick=wrap(()=>control("stop"));
  $("importBtn").onclick=()=>$("inputBox").showModal();$("ingest").onclick=wrap(ingest);
  $("exportBtn").onclick=wrap(async()=>{
    const r=await rpc({cmd:"export"});toast("Đã lưu "+r.count+" vé đã áp dụng vào Downloads / "+r.name);
  });
  await refresh();
  let last=0;
  setInterval(()=>{if(!document.hidden&&(busy||Date.now()-last>6000)){last=Date.now();refresh()}},1800);
  document.addEventListener("visibilitychange",()=>{if(!document.hidden)refresh()});
}
if(window.pywebview?.api)init();
else window.addEventListener("pywebviewready",init);
})();
