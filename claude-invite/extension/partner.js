// The second profile only reads public posts. The primary panel owns the
// heartbeat, duration, inventory queue, checks and controls.
(()=>{
  const job=Number(location.hash.slice(1));
  if(!Number.isSafeInteger(job)||job<1)return;
  window.partnerReader=true;
  const pending=new Map(),port=chrome.runtime.connectNative("local.claude.invites");
  let seq=0,ended=false;
  const note=text=>document.getElementById("progress").textContent="#"+job+" · "+text;
  function close(){
    if(ended)return;
    ended=true;
    note("Đã ngừng đọc");
    setTimeout(()=>window.close(),2000);
  }
  port.onMessage.addListener(r=>{
    const op=pending.get(r.seq);
    if(!op)return;
    pending.delete(r.seq);
    if(r.error)op.reject(Error(r.error));else op.resolve(r.data);
  });
  port.onDisconnect.addListener(()=>{
    for(const op of pending.values())op.reject(Error("Mất kết nối"));
    pending.clear();close();
  });
  function call(request){
    return new Promise((resolve,reject)=>{
      pending.set(++seq,{resolve,reject});
      port.postMessage({op:"store",seq,request});
    });
  }
  window.InviteDB=async m=>{
    if(ended)return null;
    if(m.cmd==="pulse"||m.cmd==="control"){
      const source=m.progress?.sources?.X||m.sources?.X;
      if(source)note((source.status||"Đang đọc")+" · "+source.blocks+" mục · "+source.candidates+" lượt link");
      const result=await call({cmd:"partnerPulse",job,source,ended:m.cmd==="control"});
      if(!result||result.inactive||m.cmd==="control"){close();return null}
      return result;
    }
    if(m.cmd==="seenX")return call({...m,job});
    if(m.cmd==="discover")return call({cmd:"discover",job,term:m.term,origin:"agent",items:m.items});
    throw Error("Hồ sơ phụ chỉ đọc X");
  };
})();
