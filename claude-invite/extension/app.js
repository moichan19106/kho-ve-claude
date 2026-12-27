(() => {
"use strict";
const $=id=>document.getElementById(id);
const icon=window.uiIcon;
const statusIcons={all:"ticket",ok:"ok",todo:"clock",pending:"clock",unknown:"help",login:"info",broken:"broken",dead:"dead",other:"info"};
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
const extension=location.protocol==="chrome-extension:";
// A redirect lookup must never block a stop, a heartbeat or a new batch.
const mainPipe={waiting:new Map()},nextPipe={waiting:new Map()};
let seq=0;
function rpc(request){
  if(!extension)return window.pywebview.api.call(request).then(r=>{
    if(r.error)throw Error(r.error);
    return r.data;
  });
  return new Promise((resolve,reject)=>{
    const pipe=request.cmd==="next"?nextPipe:mainPipe;
    const {waiting}=pipe;
    if(!pipe.port){
      const p=pipe.port=chrome.runtime.connectNative("local.claude.invites");
      p.onMessage.addListener(r=>{
        const w=waiting.get(r.seq);
        if(!w)return;
        waiting.delete(r.seq);
        if(r.error)w.reject(Error(r.error));else w.resolve(r.data);
      });
      p.onDisconnect.addListener(()=>{
        void chrome.runtime.lastError;
        if(pipe.port===p)pipe.port=null;
        for(const w of waiting.values())w.reject(Error("Không kết nối được kho. Kiểm tra cài đặt V3."));
        waiting.clear();
      });
    }
    waiting.set(++seq,{resolve,reject});
    pipe.port.postMessage({op:"store",seq,request});
  });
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
const names={all:"Tất cả",ok:"Đã áp dụng",todo:"Cần kiểm tra",dead:"Không khả dụng",broken:"Link lỗi",pending:"Chờ kiểm tra",login:"Chỉ đăng nhập",unknown:"Chưa rõ",other:"Khác chương trình"};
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
const termLabels={url:"URL /referral/ và /ref/",pass:"Vé mời và từ khóa đa ngôn ngữ",trial:"Claude Pro trial"};
const variantLabels=Object.fromEntries(Invite.variants.map(([id,,text])=>[id,text]));
function feeds(j,target){
  target.replaceChildren();
  if(j.progress.referralSignals){
    const labels={guestValid:"Mã Guest Pass hợp lệ",guestInvalid:"Mã Guest Pass không hợp lệ",contest:"Cuộc thi",
      noRecord:"Phản hồi null",otherCampaign:"Chưa rõ chương trình",conflict:"Mâu thuẫn",unseen:"Thiếu phản hồi mã"};
    target.append(node("div",Object.entries(j.progress.referralSignals).map(([k,n])=>labels[k]+" · "+n).join("   |   "),"sub"));
  }
  if(j.config.goal){
    const t=totals(j);
    target.append(node("div","Mục tiêu · "+t.fresh+"/"+j.config.goal+" vé mới đã áp dụng","sub"));
  }
  if(j.config.webOnly)target.append(node("div","Nguồn web công khai · Không mở X","sub"));
  if(j.progress.partner){
    const p=j.progress.partner;
    target.append(node("div","X · Hồ sơ phụ · "+p.blocks+" mục · "+p.candidates+" lượt link · "+(p.status||""),"sub"));
  }
  for(const [name,stats] of Object.entries(j.progress.feeds||{})){
    const t=totals(j,name);
    target.append(node("div",name+" · "+(stats.added||0)+" mới · "+t.pending+" chờ · "+t.fresh+" đã áp dụng","sub"));
  }
  for(const hit of j.progress.feedApplied||[]){
    target.append(node("div",hit.source+" · Vé mới "+label(hit.ticket)+" · Đã áp dụng lúc "+when(hit.checked),"ok"));
  }
  for(const name of j.config.sources||[]){
    const s=j.progress.sources?.[name]||{},t=totals(j,name);
    const line=node("div");
    const rounds=s.totalRounds||Invite.xLimit(j.config.includeTrial??true);
    const range=s.ranges?.[s.round-1];
    const period=range?" · "+(range.since?"Từ "+range.since+" đến trước ":"Trước ")+range.until:"";
    const scope=s.replies===null?"Bài và phản hồi":s.replies?"Trả lời":"Bài gốc";
    const mode=name==="Reddit"&&s.page?" · "+s.page:s.term?
      " · Lượt "+s.round+"/"+rounds+(j.status==="done"?"":" · "+(variantLabels[range?.variant]||termLabels[s.term])+" · "+scope+period):"";
    const extra=(s.excluded?"  ·  "+s.excluded+" link có sẵn bỏ qua trước khi gửi":"")+(s.repeated?"  ·  "+s.repeated+" lượt trùng trong phiên":"")+(s.filtered?"  ·  "+s.filtered+" loại theo ngày":"")+
      (s.ignored?"  ·  "+s.ignored+" link rút gọn bị lọc":"")+(s.cached?"  ·  "+s.cached+" bài đã đọc đủ":"")+
      (s.deferred?"  ·  "+s.deferred+" bài có link cũ xếp sau":"")+(s.revisited?"  ·  "+s.revisited+" bài từng gặp":"")+(s.failed?"  ·  "+s.failed+" bài lỗi":"");
    const partial=name==="X"&&s.round&&s.round<rounds&&s.status==="Đã đọc hết nội dung tải được";
    const status=s.blocked&&s.status?s.status:j.status==="paused"?"Đã tạm dừng":j.status==="done"&&s.searchError?"Có lượt tìm không đọc được":
      j.status==="done"&&name==="X"&&j.reason==="Đủ thời gian"?"Đã hết thời gian":
      j.status==="done"&&partial?"Kết thúc trước khi tìm đủ lượt":s.status||"Chờ Chrome";
    line.append(node("b",name+"  ·  "+t.added+" link mới  ·  "+t.fresh+" đã áp dụng"),
      node("span",mode+"  ·  "+status,"sub"));
    target.append(line);
    if(name==="X"&&t.all>t.added)target.append(node("div",(t.all-t.added)+" link cũ trong lượt kiểm tra · "+(t.ok-t.fresh)+" đã áp dụng","sub"));
    if(s.partialRounds?.length)target.append(node("div","Lượt chưa đọc hết "+s.partialRounds.join(", "),"danger"));
    if(s.background)target.append(node("div","Có lượt đọc ở tab nền. X có thể chỉ tải một phần kết quả.","sub"));
    target.append(node("div",(s.blocks||0)+" mục đọc  ·  "+(s.candidates||0)+" lượt thấy link (gồm trùng)"+extra,"sub"));
    if(name==="X"&&j.progress.xInputs){
      const {panel=0,agent=0,unmarked=0}=j.progress.xInputs;
      target.append(node("div","Lượt gửi vào kho · Tiện ích "+panel+" · Agent "+agent+
        (unmarked?" · Chưa phân loại "+unmarked:""),"sub"));
    }
    if(name==="X")for(const hit of j.progress.xApplied||[]){
      target.append(node("div","Vé mới "+label(hit.ticket)+" · Đã áp dụng lúc "+when(hit.checked),"ok"));
    }
    const inventory=j.progress.inventory?.[name],passed=Math.max(0,(s.candidates||0)-(s.filtered||0)-(s.repeated||0)-(s.excluded||0));
    if(passed||inventory){
      const parts=[passed+" lượt qua lọc"];
      if(inventory){
        parts.push((inventory.known||0)+" đã có trong kho",(inventory.archived||0)+" đã lưu trữ");
        if(inventory.invalid)parts.push(inventory.invalid+" địa chỉ sai định dạng");
        if(inventory.ineligible)parts.push(inventory.ineligible+" bị kho loại theo ngày");
        if(inventory.merged)parts.push(inventory.merged+" đích trùng sau chuyển hướng");
        if(inventory.mergedArchived)parts.push(inventory.mergedArchived+" đích đã lưu trữ");
        for(const [key,label] of Object.entries({awaiting:"chờ phân giải",repeatedShort:"link rút gọn lặp",
          outside:"đích ngoài",notInvite:"đích không phải vé",unresolved:"chưa rõ đích",redirectBlocked:"lần bị chặn khi phân giải"})){
          if(inventory[key])parts.push(inventory[key]+" "+label);
        }
      }else if(j.status==="done"&&!t.added)parts.push("Phiên cũ chưa ghi riêng số trùng trong kho");
      target.append(node("div",parts.join("  ·  "),"sub"));
    }
    if(s.historyError)target.append(node("div","Chưa lưu được một phần lịch sử bài và phản hồi.","danger"));
    if(s.searchError)target.append(node("div",s.searchError+" · Lượt bị bỏ qua "+s.blankRounds.join(", "),"danger"));
    if(name==="X"&&s.diagnostics){
      for(const [kind,label] of [["search","Tìm kiếm"],["thread","Bình luận"]]){
        const d=s.diagnostics[kind]?.at(-1);
        if(!d)continue;
        const codes=Object.entries(d.http).map(([key,n])=>key+(n>1?" ×"+n:""));
        const timing=d.firstMs!=null?"Bài đầu sau "+(d.firstMs/1000).toFixed(1)+" giây":
          d.elapsedMs!=null?"Chờ "+(d.elapsedMs/1000).toFixed(1)+" giây":"";
        target.append(node("div",[label+" #"+d.number,...codes,timing,d.hidden?"Tab nền":"",d.error].filter(Boolean).join(" · "),"sub"));
      }
    }
    if(s.posts||s.queuedPosts||s.cards||s.skipped){
      const info=[];
      if(s.cards)info.push(s.cards+" thẻ chỉ hiện tên miền Claude");
      if(s.posts)info.push("Bình luận · "+(s.posts-(s.failed||0))+"/"+s.posts+" bài đọc được");
      if(s.queuedPosts&&j.status!=="done"&&!s.blocked)info.push(s.queuedPosts+" bài chờ");
      if(s.skipped)info.push(s.skipped+" bài chưa đọc do lỗi hoặc giới hạn truy cập");
      target.append(node("div",info.join("  ·  "),"sub"));
    }
    if(name==="X"&&s.searches){
      const info=[];
      for(const [term,label] of Object.entries(termLabels)){
        if(!s.searches[term])continue;
        const a=j.keywords?.find(k=>k.term===term);
        info.push(label+" · "+(a?.added||0)+" mới, "+(a?.ok||0)+" đã áp dụng");
      }
      if(j.config.xPlan===5){
        const speed=j.elapsed?(60000*t.added/j.elapsed).toFixed(2):"0";
        info.push(speed+" vé mới/phút", (j.elapsed?60000*t.fresh/j.elapsed:0).toFixed(2)+" áp dụng mới/phút");
        if(j.status!=="running"){
          const table=node("details");
          table.append(node("summary","Hiệu quả từng lượt X"));
          for(const [idx,r] of Object.entries(s.ranges||{})){
            const result=j.perRound?.[idx];
            const label=variantLabels[r.variant]||termLabels[r.term];
            const scope=r.replies===null?"Tất cả":r.replies?"Phản hồi":"Bài gốc";
            table.append(node("div","#"+(+idx+1)+" · "+label+" · "+scope+" · "+(r.since||"…")+" đến trước "+r.until+
              " · "+(r.blocks+(r.replyBlocks||0))+" mục · "+(r.previous||0)+" bài gặp lại · "+(r.candidates||0)+" link · "+(r.excluded||0)+" đã có · "+
              (result?.added||0)+" mới · "+(result?.ok||0)+" đã áp dụng","sub"));
          }
          target.append(table);
        }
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
  $("find").disabled=$("review").disabled=busy;
  $("session").hidden=!j||!busy;
  if(!busy)return;
  const t=totals(j),paused=j.status==="paused";
  $("resumeOptions").hidden=!paused;
  const picker=$("resumeEngine");
  if(paused&&picker.dataset.job!==String(j.id)){
    picker.replaceChildren(...Array.from($("engine").options,o=>o.cloneNode(true)));
    picker.value=j.config.engine||"private";
    picker.dataset.job=String(j.id);
  }
  if(!paused)delete picker.dataset.job;
  $("session").classList.toggle("paused",paused);
  $("sessionName").textContent=modes[j.mode]+" #"+j.id+(paused?" · Tạm dừng":"")+(j.mode==="find"&&j.config.light!==false?" · Tải nhẹ":"");
  $("time").textContent=elapsed(j.elapsed)+(j.config.minutes?" / "+j.config.minutes+" phút":"");
  caption($("toggle"),paused?"play":"pause",paused?"Tiếp tục":"Tạm dừng");
  $("progress").value=j.mode==="find"?100*j.elapsed/(j.config.minutes*60000):100*(t.all-t.pending)/(t.all||1);
  const pauseText=j.mode==="find"&&!t.pending&&t.archived?"Hàng đợi đã trống. Bấm Tiếp tục để đọc từ vị trí đã lưu":j.reason;
  const held=paused&&/xác minh|giới hạn yêu cầu/i.test(j.reason)&&t.pending;
  const info=paused?pauseText+(held?" · Chưa có kết quả mới. Kho giữ lần kiểm tra trước.":""):j.progress.current?"Đang kiểm tra "+label(j.progress.current):j.progress.sources?"Đang chạy":"Đợi tab Kho vé trong Chrome…";
  $("summary").textContent=info+"  ·  "+(t.all-t.pending-t.archived)+" đã kiểm tra  ·  "+t.pending+" chờ  ·  "+t.ok+" đã áp dụng"+(t.archived?"  ·  "+t.archived+" đã gỡ":"");
  feeds(j,$("feed"));
}
function renderCards(counts){
  const t=k=>counts[k]||0;
  $("archCount").textContent=t("archive");
  $("cards").hidden=view!=="home";
  if(view!=="home")return;
  const todo=t("pending")+t("login")+t("unknown");
  $("cards").replaceChildren(...Object.entries({all:todo+t("ok")+t("dead")+t("broken")+t("other"),ok:t("ok"),todo,dead:t("dead"),broken:t("broken")}).map(([key,n])=>{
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
  const key=JSON.stringify([view,offset,busy,data.items,data.total,job?.progress?.current]);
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
        [/^Máy chủ trả null/,"Phản hồi null"],[/^Mâu thuẫn|^Phản hồi không khớp/,"Mâu thuẫn"],[/^Chưa nhận diện/,"Chưa rõ chương trình"],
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
      check.disabled=busy;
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
  const sources=[...document.querySelectorAll('[name="sources"]')];
  for(const b of sources)b.checked=cfg.sources.includes(b.value);
  $("months").value=String(cfg.months??3);
  $("duration").value=[15,30,60].includes(cfg.minutes)?String(cfg.minutes):"custom";
  $("minutes").value=cfg.minutes;
  $("duration").onchange();
  $("engine").value=cfg.engine||"private";
  for(const key of ["threads","more","light","unknownDates","wide","includeTrial","recheckX"]){
    $(key).checked=cfg[key]??$(key).defaultChecked;
  }
  $("wideX").checked=cfg.wideX??cfg.wide??true;
  sources[0].onchange();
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
  if(!data.jobs.length)runs.append(node("p","Chưa có phiên chạy nào trên V3."));
  for(const j of data.jobs){
    const line=node("div","","entry"),t=totals(j),sources=node("div");
    line.append(node("b","#"+j.id+" · "+modes[j.mode]+" · "+when(j.started)+" · "+elapsed(j.elapsed)),
      node("div",(j.status==="paused"?"Tạm dừng · ":j.status==="running"?"Đang chạy · ":"Kết thúc · ")+j.reason+" · "+t.ok+" đã áp dụng · "+t.pending+" chờ"));
    feeds(j,sources);line.append(sources);
    if(j.mode==="find"){
      const cfg=j.config,info=node("div","","bar runSettings");
      const repeat=button("Dùng lại cài đặt",()=>reuseSearch(cfg),"","restore");
      repeat.disabled=busy;
      repeat.title="Mở biểu mẫu với cài đặt của phiên này";
      info.append(node("span",cfg.minutes+" phút  ·  "+(cfg.months?"Từ "+cfg.months+" tháng":"Mọi thời điểm")+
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
let findEngine="private",checkEngine="private";
async function refresh(){
  const current=++gen;
  try{
    const data=await rpc({cmd:"list",archive:view==="vault",query:$("query").value,source:$("source").value,state:$("state").value,offset});
    if(current!==gen)return;
    if(data.findEngine)findEngine=data.findEngine;
    setTheme(data.theme||"light");
    $("clearFilters").disabled=!$("query").value&&!$("source").value&&$("state").value==="all";
    if(!data.items.length&&offset>0){offset=Math.max(0,offset-50);return refresh()}
    $("connection").className="ready";$("connection").textContent=extension?"Đã nối với kho":"Lưu trên máy";
    if(active(job)&&data.job?.status==="done")toast(data.job.reason+" · "+totals(data.job).ok+" vé đã áp dụng");
    session(data.job);renderCards(data.counts);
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
  if(mode!=="find")$("engine").value=checkEngine;
  $("formTitle").textContent=mode==="single"?"Kiểm tra vé "+label(id):modes[mode];
  $("searchFields").hidden=$("advancedSearch").hidden=mode!=="find";
  $("reviewFields").hidden=mode!=="review";
  $("minutes").disabled=mode!=="find"||$("duration").value!=="custom";
  caption($("go"),mode==="find"?"play":"scan",mode==="find"?"Bắt đầu":"Kiểm tra");
  $("setup").showModal();
}
async function start(){
  const inputs=[...document.querySelectorAll('[name="sources"]:checked')].map(x=>x.value);
  if(formMode==="find"&&!inputs.length)return toast("Chọn ít nhất một nguồn.");
  $("go").disabled=true;
  try{
    const result=await rpc({cmd:"start",mode:formMode,id:oneId,scope:$("scope").value,sources:inputs,
      engine:$("engine").value,minutes:Number($("duration").value==="custom"?$("minutes").value:$("duration").value),
      months:Number($("months").value),unknownDates:$("unknownDates").checked,wide:$("wide").checked,wideX:$("wideX").checked,recheckX:$("recheckX").checked,
      includeTrial:$("includeTrial").checked,more:$("more").checked,threads:$("threads").checked,light:$("light").checked});
    if(formMode!=="find")checkEngine=$("engine").value;
    $("setup").close();session(result);await refresh();window.scrollTo(0,0);
  }finally{$("go").disabled=false}
}
async function control(action){
  const engine=action==="resume"?$("resumeEngine").value:undefined;
  await rpc({cmd:"control",job:job.id,action,engine});await refresh();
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
  $("review").onclick=()=>showForm("review");
  $("find").onclick=()=>{$("engine").value=findEngine;showForm("find")};
  $("network").onclick=wrap(async()=>{
    if(extension)await chrome.tabs.create({url:chrome.runtime.getURL("network.html")});
    else await rpc({cmd:"network"});
  });
  $("duration").onchange=()=>{$("minutes").disabled=$("customField").hidden=$("duration").value!=="custom"};
  for(const c of document.querySelectorAll('[name="sources"]'))c.onchange=()=>{
    const x=document.querySelector('[value="X"][name]').checked;
    $("keywordHelp").hidden=!x;
    $("months").options[0].disabled=x;
    if(x&&$("months").value==="0")$("months").value="3";
    $("recheckX").disabled=!x;
    $("wideX").disabled=!x;
    $("unknownDates").disabled=x&&document.querySelectorAll('[name="sources"]:checked').length===1;
    $("sourceHelp").textContent="Giữ tab Kho vé mở. "+(document.querySelector('[value="Facebook"][name]').checked?"Facebook cần đăng nhập. ":"")+
      (document.querySelector('[value="Reddit"][name]').checked?"Nếu Reddit chặn truy cập, ứng dụng bỏ qua Reddit. Khi mạng chậm, có thể chỉ chọn X.":"Đăng nhập các nguồn đã chọn trong Chrome.");
  };
  document.querySelector('[value="X"][name]').onchange();
  $("options").onsubmit=e=>{e.preventDefault();wrap(start)()};
  $("toggle").onclick=wrap(()=>control(job.status==="paused"?"resume":"pause"));
  $("stop").onclick=wrap(()=>control("stop"));
  $("importBtn").onclick=()=>$("inputBox").showModal();$("ingest").onclick=wrap(ingest);
  $("exportBtn").onclick=wrap(async()=>{
    const r=await rpc({cmd:"export"});toast("Đã lưu "+r.count+" vé đã áp dụng vào Downloads / "+r.name);
  });
  if(extension){
    const {items=[],archived=[]}=await chrome.storage.session.get(["items","archived"]);
    try{
      await rpc({cmd:"bootstrap",items:[...archived.map(v=>({...v,archived:true})),...items]});
    }catch(e){toast(e.message)}
  }
  await refresh();
  let last=0;
  setInterval(()=>{if(!document.hidden&&(busy||Date.now()-last>6000)){last=Date.now();refresh()}},1800);
  document.addEventListener("visibilitychange",()=>{if(!document.hidden)refresh()});
}
if(extension){window.InviteDB=rpc;init()}
else if(window.pywebview?.api)init();
else window.addEventListener("pywebviewready",init);
})();
