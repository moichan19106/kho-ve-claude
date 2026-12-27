(nodes, {urlQuery, wide}) => {
  // Run the same parser as the extension without installing a page global.
  const globalThis = {};
  /* shared core */
  const {Invite} = globalThis;
  const result = [];
  for (const article of nodes) {
    const stamp = article.querySelector('a[href*="/status/"] time[datetime]');
    const anchor = stamp?.closest("a");
    const status = anchor?.pathname.match(/^\/\w+\/status\/(\d+)\/?$/);
    if (!status || Invite.source(anchor.href) !== "X") continue;
    const body = article.querySelector('[data-testid="tweetText"]');
    const text = body?.innerText || "";
    const items = new Set();
    for (const a of article.querySelectorAll("a[href]")) {
      if (a.closest('[aria-hidden="true"],[hidden],nav,form,article') !== article) continue;
      const labels = [a.title, a.getAttribute("data-expanded-url"), a.getAttribute("aria-label"), a.innerText]
          .filter(Boolean);
      const href = Invite.parse(a.href);
      const expanded = Invite.extract(labels.join(" "), false)[0];
      const dest = href && !href.short ? href : expanded || href;
      if (!dest) continue;
      if (dest.short && urlQuery) {
        for (const span of a.querySelectorAll("span")) {
          if (/^(?:From|Từ)\s+claude\.ai$/i.test(span.textContent.trim())) labels.push(span.textContent);
        }
      }
      if (!dest.short || Invite.shortAllowed(text, labels, wide, urlQuery)) items.add(dest.url);
    }
    if (body) {
      const plain = body.cloneNode(true);
      for (const a of plain.querySelectorAll('a,script,style,[hidden],[aria-hidden="true"]')) a.remove();
      for (const link of Invite.extract(plain.textContent, false)) items.add(link.url);
    }
    const reply = article.querySelector('[data-testid="reply"]');
    const amount = (reply?.getAttribute("aria-label") || reply?.innerText || "").match(/^\s*(\d+)(?:\s|$)/);
    result.push({id: status[1], date: stamp.dateTime, items: [...items], text, count:amount ? Number(amount[1]) : null,
      thread: !!reply && amount?.[1] !== "0" && (items.size > 0 || Invite.inviteContext(text))});
  }
  return result;
}
