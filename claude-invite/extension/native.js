let pipe, handler, idle;
function disconnectNative(){
  clearTimeout(idle);
  const old=pipe;
  pipe=null;
  if(old)old.disconnect();
  if(handler)handler({cancelled:true});
}
function nativeCheck(url,job=null){
  if(!chrome.runtime.connectNative)return Promise.resolve({halt:"Tải lại tiện ích ở chrome://extensions để cập nhật quyền headless."});
  if(handler)return Promise.resolve({halt:"Đang kết nối bộ kiểm tra. Vui lòng thử lại."});
  return new Promise(resolve=>{
    clearTimeout(idle);
    if(!pipe) {
      pipe=chrome.runtime.connectNative("local.claude.invites");
      const active=pipe;
      active.onMessage.addListener(result=>{ if(pipe===active && handler)handler(result); });
      active.onDisconnect.addListener(()=>{
        void chrome.runtime.lastError;
        if(pipe!==active)return;
        pipe=null;
        if(handler)handler({halt:"Chưa kết nối được headless. Chạy python native/setup.py "+chrome.runtime.id+" hoặc chọn Ẩn danh."});
      });
    }
    const timer=setTimeout(()=>{
      handler({halt:"Headless không phản hồi. Đã dừng."});
      disconnectNative();
    },25000);
    handler=r=>{
      clearTimeout(timer);
      handler=null;
      idle=setTimeout(disconnectNative,25000);
      resolve(r);
    };
    pipe.postMessage(url?{op:"check",url,job}:{op:"ping"});
  });
}
