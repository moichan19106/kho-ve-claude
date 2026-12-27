(() => {
  // Inline vectors work in the extension and the offline WebView2 document.
  const paths={
    ticket:"M3 5H21V9a3 3 0 0 0 0 6v4H3v-4a3 3 0 0 0 0-6ZM15 5v2m0 4v2m0 4v2",
    archive:"M3 4h18v5H3z M5 9v11h14V9 M10 13h4",
    history:"M3 11a9 9 0 1 1 2 7M3 5v6h6m3-4v5l3 2",
    help:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M9.2 9a2.9 2.9 0 1 1 4.3 2.6Q12 12.4 12 14m0 3h.01",
    sun:"M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5",
    moon:"M20.6 14A9 9 0 0 1 10 3.4 9 9 0 1 0 20.6 14Z",
    refresh:"M20 10a8 8 0 0 0-14-4L3 9m0-5v5h5m-4 5a8 8 0 0 0 14 4l3-3m0 5v-5h-5",
    plus:"M5 12h14M12 5v14",
    search:"M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 0 1 13 0ZM15 15l6 6",
    scan:"M3 8V5a2 2 0 0 1 2-2h3m8 0h3q2 0 2 2v3m0 8v3q0 2-2 2h-3m-8 0H5q-2 0-2-2v-3M3 12h18",
    copy:"M10 9h9q2 0 2 2v8q0 2-2 2h-9q-2 0-2-2v-8q0-2 2-2ZM4 15q-1-1-1-2V5q0-2 2-2h8q2 0 2 2",
    upload:"M12 16V3m-5 5 5-5 5 5M3 15v4q0 2 2 2h14q2 0 2-2v-4",
    download:"M12 3v13m-5-5 5 5 5-5M3 15v4q0 2 2 2h14q2 0 2-2v-4",
    ok:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M8 12l2.8 2.8L16.5 9",
    clock:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2",
    dead:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M6 6l12 12",
    broken:"M14 6l1-1a4 4 0 1 1 5 6l-2 2M6 11l-2 2a4 4 0 1 0 6 6l2-2M3 3l18 18M10 2v3M2 10h3m14 4h3m-8 5v3",
    close:"M6 6l12 12M18 6 6 18",
    clear:"M3 5h18M6 10h8M9 15h2m5-1 6 6m0-6-6 6",
    left:"M15 6l-6 6 6 6",right:"M9 6l6 6-6 6",
    up:"M5 12l7-7 7 7m-7-7v15",
    restore:"M9 5l-6 6 6 6m-6-6h11a6 6 0 0 1 6 6v2",
    play:"M6 4l14 8-14 8Z",pause:"M8 5v14m8-14v14",stop:"M5 5h14v14H5z",
    signal:"M3 8q9-8 18 0M6 12q6-5.5 12 0m-9 4q3-3 6 0m-3 3h.01",
    info:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 11v5m0-9v.4",
    X:"M3 3h5.7L21 21h-5.7zM3 21l7.6-8.3M13.4 10L20 3",
    Facebook:"M14 22V13h3l.5-3H14V8q0-2 2-2h2V2h-3q-5 0-5 5v3H7v3h3v9",
    Reddit:"M21 14a9 6 0 1 1-18 0 9 6 0 0 1 18 0M12 8l1-5 5 1m3 0a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0M8 13h.5m7 0h.5m-7 3q3 2 6 0"
  };
  window.uiIcon=(name,size=17)=>{
    const ns="http://www.w3.org/2000/svg";
    const svg=document.createElementNS(ns,"svg");
    for(const [key,value] of Object.entries({width:size,height:size,viewBox:"0 0 24 24",fill:"none",stroke:"currentColor","stroke-width":1.85,"stroke-linecap":"round","stroke-linejoin":"round","aria-hidden":"true",class:"ico"}))svg.setAttribute(key,value);
    const path=document.createElementNS(ns,"path");
    path.setAttribute("d",paths[name]||paths.info);
    svg.append(path);
    return svg;
  };
})();
