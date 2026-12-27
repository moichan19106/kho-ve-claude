const {test}=require("node:test");
const assert=require("node:assert/strict");
require("../ui/core.js");
const direct="https://claude.ai/referral/Ab-cD_6789";
test("X human checks match the actual page or prompt, not redirects embedded in queries",()=>{
  const url="https://x.com/account/access?flow=1";
  const message=Invite.xAccess(url);
  assert.match(message,/xác minh người thật/);
  assert.equal(Invite.xTabAccess({url:"https://x.com/search",pendingUrl:url}),message);
  assert.equal(Invite.xAccess("https://x.com/search","Let’s confirm you are a human"),message);
  assert.equal(Invite.xAccess("https://www.x.com/account/access/"),message);
  assert.equal(Invite.xAccess("https://x.com/search?q=/account/access"),"");
  assert.equal(Invite.xAccess("https://x.com/account/accessory"),"");
  assert.equal(Invite.xAccess("https://x.com.example.org/account/access"),"");
  assert.equal(Invite.xAccess("https://www.reddit.com/","Let's confirm you are a human"),"");
});
test("verification and rate limits set explicit throttle flags",()=>{
  assert.equal(Invite.classify("Verify you are human").throttle,true);
  assert.equal(Invite.classify("Too many requests").throttle,true);
  assert.equal(!!Invite.classify("Chưa xác minh được vé").throttle,false);
});
test("broken referral is different from used, login, and verification",()=>{
  assert.equal(Invite.classify("Page not found - Claude","/referral/").state,"broken");
  assert.match(Invite.classify("Page not found","/ref/").reason,/Thiếu mã/);
  assert.equal(Invite.classify("Page not found","/referral/Example99").state,"broken");
  assert.equal(Invite.classify("Checking your browser","/referral/").state,"unknown");
  assert.equal(Invite.extract("https://claude.ai/referral/").length,0);
});
test("Reddit posts and comments, known hosts only",()=>{
  assert.equal(Invite.thread("https://www.reddit.com/r/Claude/comments/abc/title/xyz/?context=1","Reddit"),"https://www.reddit.com/r/Claude/comments/abc/title/xyz/");
  assert.equal(Invite.thread("https://example.org/r/Claude/comments/abc/title/xyz/","Reddit"),"");
});
test("normalize, keep case, deduplicate, preserve /ref",()=>{
  assert.deepEqual(Invite.extract("Bài: "+direct+"?s=123\n"+direct+"! (claude.ai/ref/Abcdef)"),
    [{url:direct,short:false},{url:"https://claude.ai/ref/Abcdef",short:false}]);
});
test("Facebook and shortened",()=>{
  assert.equal(Invite.parse("https://l.facebook.com/l.php?u="+encodeURIComponent(direct+"?s=234")+"&h=123").url,direct);
  assert.equal(Invite.extract("https://t.co/ABCDe01X")[0].short,true);
  assert.equal(Invite.extract("https://t.co/ABCDe01X",false).length,0);
});
test("avoid lookalikes, truncation, embedded destinations",()=>{
  for (const fake of ["https://evilclaude.ai/referral/ABCDEFG","https://claude.ai.example.com/referral/ABCDEFG",
    "https://evil.org/"+direct,"https://claude.ai@evil.org/referral/ABCDEFG",direct+"…",direct+"...",direct+"/anything",
    "https://claude.ai/share/ABCDEFG","https://claude.ai/referral/aa","https://evil.com?url="+direct]) assert.deepEqual(Invite.extract(fake),[],fake);
});
test("exclude inbox",()=>{
  assert.equal(Invite.source("https://x.com/messages/foo"),"");
  assert.equal(Invite.source("https://www.facebook.com/messages/"),"");
});
test("calendar month cutoff, date search, login state",()=>{
  assert.equal(Invite.cutoff(1,new Date(2026,2,31)),"2026-02-28");
  assert.equal(Invite.cutoff(1,new Date(2026,11,24)),"2026-11-24");
  assert.equal(Invite.classify("Sign in","/login").state,"login");
  assert.equal(Invite.classify("Đăng nhập bằng email").state,"login");
  assert.equal(Invite.classify("Continue with Google. Guest pass applied","/login").state,"ok");
  assert.equal(Invite.classify("Sign in. Link unavailable","/login").state,"dead");
  assert.equal(Invite.classify("Performing security verification. Log in","/login").state,"unknown");
});
test("different trial length or unrelated credit",()=>{
  assert.equal(Invite.classify("Guest pass applied. 14-day free trial").state,"unknown");
  assert.equal(Invite.classify("Guest pass applied. 7-day free trial").state,"ok");
  assert.equal(Invite.classify("Credit applied").state,"unknown");
});
test("standalone app has no direct X search URL or active extension runner",()=>{
  const fs=require("node:fs"),path=require("node:path");
  for(const name of ["ui/core.js","ui/app.js","native/x_reader.py","native/collection.py","native/worker.py"]){
    const source=fs.readFileSync(path.resolve(__dirname,"..",name),"utf8");
    assert.doesNotMatch(source,/x\.com\/search|chrome\.tabs|chrome\.runtime|\.fill\(query\)/i);
  }
  assert.equal(Invite.xSearch,undefined);
});
test("X ignores unrelated short URLs and keeps genuine referral previews",()=>{
  assert.equal(Invite.shortAllowed("From claude.ai",["From claude.ai"]),false);
  assert.equal(Invite.shortAllowed("From claude.ai",["From claude.ai"],false,true),true);
  assert.equal(Invite.shortAllowed("Từ claude.ai",["Từ claude.ai"],false,true),true);
  assert.equal(Invite.shortAllowed("From claude.ai",["From claude.ai","https://claude.ai/share/ABC"],false,true),false);
  assert.equal(Invite.shortAllowed("From claude.ai.fake.org",["From claude.ai.fake.org"],false,true),false);
  assert.equal(Invite.shortAllowed("Claude released news",["t.co/example"]),false);
  assert.equal(Invite.shortAllowed("Claude guest pass",["claude.ai/share/ExampleID"]),false);
  assert.equal(Invite.shortAllowed("Claude guest pass",["https://example.org/news"]),false);
  assert.equal(Invite.shortAllowed("Claude guest pass",["https://claude.ai/referral/"]),false);
  assert.equal(Invite.shortAllowed("Claude",["claude.ai/referral/examp…"]),true);
  assert.equal(Invite.shortAllowed("Claude guest passes",["Get here"]),true);
  assert.equal(Invite.shortAllowed("guest passes",["claude.ai.fake.com/referral/123456"]),false);
  assert.equal(Invite.shortAllowed("Claude",["t.co/example"],true),true);
  assert.equal(Invite.shortAllowed("Claude",["https://example.org"],true),false);
});
test("additional notices, ambiguity and account restrictions",()=>{
  for(const text of ["This referral link isn't valid","All guest passes have been claimed",
    "This referral program has ended","Invite has already been used","Vé mời đã hết lượt"]){
    assert.equal(Invite.classify(text).state,"dead",text);
  }
  assert.equal(Invite.classify("This invitation isn't available for you").state,"unknown");
  assert.equal(Invite.classify("Liên kết không khả dụng cho tài khoản của bạn").state,"unknown");
  assert.equal(Invite.classify("Guest pass applied. This invite has expired.").state,"unknown");
  assert.equal(Invite.classify("Continue with email").state,"login");
  assert.equal(Invite.classify("This guest pass isn't expired").state,"unknown");
});
for (const [state,strings] of Object.entries({
  ok:["Guest pass applied","Your guest pass has been applied","Invitation successfully applied","Vé đã apply","Vé mời đã được áp dụng","Đã áp dụng vé mời"],
  dead:["This link is unavailable","Referral link unavailable","Link unvailable","This invitation has expired","This link is no longer valid","Liên kết không khả dụng","Liên kết này đã hết hạn","Liên kết này không còn khả dụng"],
  unknown:["Cloudflare – Performing security verification","Sign in to Claude","Try Claude Pro for 7 days","Link unavailable\nGuest pass applied","This promotion is not available for your account","Too many requests","Your invite could not be applied","This link may be unavailable",""]
})) test(state,()=>{for(const s of strings) assert.equal(Invite.classify(s).state,state,s)});
