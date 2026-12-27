"""Local Chrome regression test. All page requests use synthetic fixtures."""
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ITEM = "https://claude.ai/referral/ExampleNotAKey"


def fixture(i, day="2026-06-25", protected=False):
    return {
        "__typename": "Tweet",
        "rest_id": str(1800000000000000000 + i),
        "legacy": {"created_at": day, "entities": {"urls": [{"expanded_url": ITEM}]}},
        "core": {"user_results": {"result": {
            "core": {"screen_name": "demo"}, "privacy": {"protected": protected}
        }}},
    }


def test_reader():
    def route(r):
        if r.request.resource_type == "document":
            return r.fulfill(status=200, content_type="text/html",
                             body='<main data-testid="primaryColumn"></main>')
        assert r.request.url.endswith("/sample/SearchTimeline")
        r.fulfill(status=200, json={"data": {"tweets": [
            fixture(0), fixture(1, "2026-10-27"), fixture(2, protected=True),
            fixture(3, "2026-03-26T17:00:00Z"), fixture(4, "2026-09-27T17:00:00Z"),
            {"promotedMetadata": {}, "content": fixture(5)},
            {"quoted_status_result": {"result": fixture(6)}},
            {**fixture(7), "tombstone": True}, fixture(0)
        ]}})

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(service_workers="block")
        context.route("**/*", route)
        page = context.new_page()
        page.goto("https://x.com/search?f=live")
        for f in (HERE.parent / "extension/core.js", HERE / "reader.js", HERE / "public.js"):
            page.add_script_tag(content=f.read_text(encoding="utf8"))
        result = page.evaluate("""async link => {
          const url=location.href, main=document.querySelector('main'), orig=window.fetch;
          Object.defineProperty(document,'hidden',{configurable:true,value:true});
          xPublic("start",url,'2026-03-27','2026-09-27');
          await fetch('/sample/SearchTimeline');
          observePublic(true);
          const a=document.createElement('article');a.dataset.testid='tweet';
          a.innerHTML='<a href="/demo/status/12345"><time datetime="2026-09-20"></time></a>'
            +'<div data-testid="tweetText"><span role="link">Link</span></div>';
          main.append(a);
          a.querySelector('span').setAttribute('data-expanded-url',link);
          // Remove a second post before the next timer fires.
          const fleeting=a.cloneNode(true);
          fleeting.querySelector('a').href='/demo/status/12346';
          main.append(fleeting);
          fleeting.remove();
          await new Promise(r=>setTimeout(r,250));
          a.remove();
          const s=xPublic('get',url);
          const kept=["12345","12346"].map(id=>kvcObserved.get(id)?.urls[0]===link);
          Object.defineProperty(document,'hidden',{value:false});
          document.dispatchEvent(new Event('visibilitychange'));
          return [s.responses,s.rows.map(x=>x.id).sort(),s.rows.every(x=>x.urls[0]===link),
            ...kept,orig===window.fetch,xPublic('get',url)===null && !kvcObserved.size];
        }""", ITEM)
        browser.close()
        expected = [1, [fixture(0)["rest_id"], fixture(3)["rest_id"]], True, True, True, True, True]
        assert result == expected, result


if __name__ == "__main__":
    test_reader()
    print("OK")
