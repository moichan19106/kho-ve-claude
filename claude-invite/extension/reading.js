// Chrome can omit an extension page's URL from tabs.get without the tabs
// permission. Confirm ownership in the page itself before closing anything.
chrome.tabs.getCurrent().then(tab=>chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
  if(sender.id!==chrome.runtime.id||sender.url!==chrome.runtime.getURL("panel.html")||
     msg?.cmd!=="readerAnchor"||location.href!==chrome.runtime.getURL("reading.html"))return;
  if(tab?.id!==msg.tabId||tab.windowId!==msg.windowId)return;
  reply(true);
  if(msg.close)window.close();
}));
