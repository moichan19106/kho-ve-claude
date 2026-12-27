chrome.action.onClicked.addListener(async () => {
  const url = chrome.runtime.getURL("panel.html");
  const existing = (await chrome.tabs.query({})).find(t => t.url === url && !t.incognito);
  if (existing) {
    await chrome.tabs.update(existing.id, {active: true});
    await chrome.windows.update(existing.windowId, {focused: true});
  } else {
    const normal = (await chrome.windows.getAll({windowTypes:["normal"]})).find(w => !w.incognito);
    if (normal) await chrome.tabs.create({windowId:normal.id, url});
    else await chrome.windows.create({incognito:false, url});
  }
});
