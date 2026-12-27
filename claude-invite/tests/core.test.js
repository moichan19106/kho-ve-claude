const {test}=require("node:test");
const assert=require("node:assert/strict");
require("../extension/core.js");
const direct="https://claude.ai/referral/Ab-cD_6789";
test("unproductive phrases yield to direct and reply queries without losing old resume positions",()=>{
  const now=new Date(2026,11,26);
  const base=Invite.discoveryPlan(3,now,false,{});
  const history=base.filter(r=>r.variant==="ko").map(r=>["ko",r.since,r.until,r.replies,"read",0,0,0,0,20,0]);
  const c={},plan=Invite.discoveryPlan(3,now,false,c,history);
  assert.equal(plan.length,base.length);
  assert.ok(plan.slice(0,9).filter(r=>r.term==="url"||r.variant==="pass").length>=6);
  assert.ok(plan.slice(0,18).some(r=>r.replies===true));
  assert.ok(!plan.slice(0,18).some(r=>r.variant==="ko"));
  assert.deepEqual(Invite.discoveryPlan(3,now,false,c,[]),plan);
  const legacy=Invite.discoveryPlan(3,now,false,{order:c.order});
  assert.deepEqual(legacy[18],Invite.xRound(3,1,now));
  assert.deepEqual(legacy.map(r=>r.url).sort(),plan.map(r=>r.url).sort());
});
test("a time period alone does not make a Claude post about invitations",()=>{
  assert.equal(Invite.inviteContext("I've been coding with Claude for 7 days"),false);
  assert.equal(Invite.inviteContext("Claude Pro free for 7 days"),true);
  assert.equal(Invite.inviteContext("Anyone have a Claude pass?"),true);
});
test("discovery mixes languages and reply modes, narrows covered months, preserves plan on resume",()=>{
  const now=new Date(2026,11,26),c={};
  const initial=Invite.discoveryPlan(3,now,false,{});
  assert.equal(initial[0].variant,"url");
  assert.ok(initial.every(r=>r.until<="2026-09-27"&&(!r.since||r.since<r.until)&&r.term!=="trial"));
  for(const key of ["vi","ja","es","pt","ko","zh","fr","de","give"]){
    assert.equal(new Set(initial.filter(r=>r.variant===key).map(r=>r.replies)).size,3);
  }
  const first=initial[0];
  const history=[["url",first.since,first.until,null,"read",0,0,50,50]];
  const next=Invite.discoveryPlan(3,now,true,c,history);
  assert.ok(next.some(r=>r.term==="trial"));
  assert.ok(next.some(r=>r.variant==="url"&&r.since===first.since&&Date.parse(r.until)-Date.parse(r.since)===14*86400000));
  assert.deepEqual(Invite.discoveryPlan(3,now,true,c,[]),next);
});
test("long interrupted searches with few new links move back without losing coverage",()=>{
  const now=new Date(2026,11,26);
  const base=Invite.discoveryPlan(3,now,true,{});
  const {variant,since,until,replies}=base[0];
  const rank=(...stats)=>{
    const history=[[variant,since,until,replies,...stats]];
    const plan=Invite.discoveryPlan(3,now,true,{},history);
    assert.deepEqual(plan.map(r=>r.url).sort(),base.map(r=>r.url).sort());
    return plan.findIndex(r=>r.url===base[0].url);
  };
  assert.ok(rank("access",1,0,7,11,181,0)>9);
  assert.ok(rank("interrupted",0,0,9,11,237,135)>9);
  assert.ok(rank("partial",5,0,0,5,60,56)>9);
  assert.ok(rank("access",0,0,0,0,0,0)<9);
  assert.ok(rank("partial",1,1,0,1,181,100)<9);
});
test("mixed searches returning only known links lower the rank of overlapping reply searches",()=>{
  const now=new Date(2026,11,26),base=Invite.discoveryPlan(3,now,false,{});
  const {since,until}=base[0];
  const rank=plan=>plan.findIndex(r=>r.variant==="url"&&r.replies===true&&r.since===since&&r.until===until);
  const next=Invite.discoveryPlan(3,now,false,{},[["url",since,until,null,"partial",0,0,7,7,7,0]]);
  assert.ok(rank(next)>rank(base));
  assert.equal(next.length,base.length);
});
test("new searches order monthly ranges by coverage, with stable order even across midnight",()=>{
  const before=Invite.xSchedule(3,new Date(2026,11,25),true,{plan:4,index:0});
  const now=new Date(2026,11,26);
  const ordinary=Invite.xSchedule(3,now,true,{plan:4,index:0});
  const cursor={plan:4,index:0};
  const plan=Invite.xSchedule(3,now,true,cursor,before.slice(0,6).map(v=>v.until));
  assert.deepEqual(plan.slice(0,3),ordinary.slice(6,9));
  assert.deepEqual(plan.slice(3,9),ordinary.slice(0,6));
  assert.deepEqual(plan.slice(9),ordinary.slice(9));
  cursor.index=1;
  assert.deepEqual(Invite.xSchedule(3,now,true,cursor,[]),plan);
});
test("monthly X searches cover adjacent periods, with separate wide searches preserved on resume",()=>{
  const now=new Date(2026,11,31);
  const cursor={plan:4,index:0};
  const rounds=Invite.xSchedule(3,now,true,cursor);
  assert.equal(rounds.length,33);
  const monthly=rounds.slice(0,9).sort((a,b)=>a.since.localeCompare(b.since));
  assert.equal(monthly[0].since,"2026-01-01");
  assert.equal(monthly.at(-1).until,"2026-10-01");
  monthly.forEach(({url,since,until,replies},i)=>{
    if(i)assert.equal(since,monthly[i-1].until);
    assert.equal(replies,null);
    const u=new URL(url);
    assert.equal(u.searchParams.get("f"),"live");
    assert.ok(u.searchParams.get("q").endsWith("since:"+since+" until:"+until));
  });
  const saved={plan:3,index:6,y:1234};
  const upgraded=Invite.xSchedule(3,now,false,saved);
  assert.deepEqual(upgraded[6],Invite.xRound(3,6,now));
  assert.equal(saved.y,1234);
  assert.equal(upgraded.length,25);
  assert.equal(upgraded[8].replies,null);
  saved.index=12;
  assert.deepEqual(Invite.xSchedule(3,now,false,saved),upgraded);
});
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
  const queries=Invite.redditModes.map((_,i)=>new URL(Invite.redditSearch(i)));
  assert.deepEqual(queries.map(q=>q.searchParams.get("type")),["posts","comments","posts","comments"]);
  assert.equal(Invite.thread("https://www.reddit.com/r/Claude/comments/abc/title/xyz/?context=1","Reddit"),"https://www.reddit.com/r/Claude/comments/abc/title/xyz/");
  assert.equal(Invite.thread("https://example.org/r/Claude/comments/abc/title/xyz/","Reddit"),"");
});
test("two field readers cover separate dates, preserve the plan and use 1, 3 and 7 day windows",()=>{
  const now=new Date(2026,11,26),cursor={};
  const history=[["url","2026-09-20","2026-09-27",null,"read",1],
                 ["url","2026-09-06","2026-09-13",null,"read",0]];
  const a=Invite.fieldPlan(3,now,cursor,false,history),b=Invite.fieldPlan(3,now,{},true,history);
  assert.deepEqual(a,Invite.fieldPlan(3,now,cursor,false,[]));
  assert.equal(new Set([...a,...b].map(r=>r.url)).size,a.length+b.length);
  const days=rounds=>new Set(rounds.flatMap(r=>{
    const span=(Date.parse(r.until)-Date.parse(r.since))/86400000;
    return Array.from({length:span},(_,i)=>Date.parse(r.since)+i*86400000);
  }));
  const left=days(a),right=days(b);
  assert.ok([...left].every(d=>!right.has(d)));
  assert.equal(left.size+right.size,(Date.parse("2026-09-27")-Date.parse("2026-03-27"))/86400000);
  for(const n of [1,3,7])assert.ok(a.some(r=>Date.parse(r.until)-Date.parse(r.since)===n*86400000));
  const first=a.slice(0,20);
  assert.equal(first.filter(v=>v.variant==="referral"&&v.replies===false).length,8);
  assert.equal(first.filter(v=>v.replies).length,6);
  assert.equal(first.filter(v=>v.variant==="ref").length,2);
  assert.equal(first.filter(v=>v.variant==="pass").length,3);
  assert.equal(first.filter(v=>v.variant==="week").length,1);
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
  assert.match(new URL(Invite.xSearch(1,true)).searchParams.get("q"),/until:\d{4}-\d\d-\d\d filter:replies/);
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
test("X groups cover each day once per group and post type, including the oldest posts",()=>{
  const now=new Date(2026,2,31,12);
  const rounds=Array.from({length:Invite.xRounds},(_,i)=>Invite.xRound(1,i,now));
  assert.equal(rounds.length,24);
  assert.equal(Invite.xLimit(false),16);
  assert.equal(Invite.xLimit(true),24);
  assert.ok(rounds.slice(0,16).every(r=>r.term!=="trial"));
  assert.ok(rounds.slice(16).every(r=>r.term==="trial"));
  assert.ok(rounds.slice(0,8).every(r=>r.term==="url"));
  assert.ok(rounds.slice(8,16).every(r=>r.term==="pass"));
  assert.equal(new Set(rounds.map(r=>r.url)).size,24);
  for(const term of ["url","pass","trial"])for(const replies of [false,true]){
    const ranges=rounds.filter(r=>r.term===term&&r.replies===replies).map(r=>{
      const q=new URL(r.url).searchParams.get("q");
      assert.equal(q.endsWith(replies?" filter:replies":" -filter:replies"),true);
      assert.equal(q.includes("guest pass"),term==="pass");
      assert.equal(q.includes("Pro trial"),term==="trial");
      assert.equal(q.includes("url:"),term==="url");
      return [q.match(/since:(\S+)/)?.[1]||"",q.match(/until:(\S+)/)[1]];
    }).sort();
    assert.equal(ranges[0][0],"");
    assert.equal(ranges.at(-1)[1],"2026-03-01");
    for(let i=1;i<ranges.length;i++)assert.equal(ranges[i][0],ranges[i-1][1]);
  }
  assert.doesNotMatch(new URL(Invite.xRound(0,0,now).url).searchParams.get("q"),/until:/);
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
