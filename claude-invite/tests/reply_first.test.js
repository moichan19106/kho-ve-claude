const {test}=require("node:test");
const assert=require("node:assert/strict");
require("../extension/core.js");

const today=new Date(2026,11,27);
const urls=a=>a.map(q=>q.url).sort();
for(const kind of ["ordinary","primary","partner"]){
  const plan=(cursor,enable,history=[])=>kind==="ordinary"?
    Invite.discoveryPlan(3,today,false,cursor,history,enable):
    Invite.fieldPlan(3,today,cursor,kind==="partner",history,enable);
  test(kind+": reply priority, paired control and unchanged set of queries",()=>{
    const c={},old={},base=plan(old,false),next=plan(c,true);
    assert.deepEqual(urls(base),urls(next));
    assert.deepEqual(plan(old,true),base);
    assert.deepEqual(plan(c,false),next);
    assert.match(new URL(next[0].url).searchParams.get("q"),/^url:"claude\.ai\/referral".* filter:replies$/);
    for(const pos of [0,3,6]){
      const r=next[pos],p=next[pos+1];
      assert.equal(r.replies,true);
      assert.equal(p.replies,false);
      assert.equal(r.since,p.since);
      assert.equal(r.until,p.until);
      assert.equal(r.until>"2026-06-01"&&r.since<"2026-09-01",pos<6);
    }
    const sample=next[0],history=[["referral",sample.since,sample.until,true,"partial",0,0,9,9,31,28]];
    assert.notEqual(plan({},true,history)[0].since,sample.since);
    assert.deepEqual(plan(c,true,history),next);
  });
}
test("Vietnamese referral unavailable message is a verdict, not a login",()=>{
  assert.equal(Invite.classify("Liên kết giới thiệu này không còn hợp lệ").state,"dead");
});
test("after August 2026 is outside the configured window no old date is injected",()=>{
  const now=new Date(2028,11,30);
  const plan=Invite.fieldPlan(3,now,{},false,[],true);
  assert.ok(plan.every(q=>q.since>="2028-03-31"&&q.until<="2028-10-01"));
});
