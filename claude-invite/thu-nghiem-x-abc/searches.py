from datetime import date,timedelta

def searches(first,last):
    tasks=[]
    def add(expr,day,kind="reply",term="url",start=None):
        end=min(day,last)
        if end<first:return
        suffix=(' since:'+max(start,first) if start else '')+' until:'+str(date.fromisoformat(end)+timedelta(days=1))
        tasks.append(dict(arm='A' if start else 'B',kind=kind,term=term,q=expr+suffix,block=len(tasks)+1,sec=90))
    ref='url:"claude.ai/referral"'
    add(ref+' filter:replies','2026-07-19')
    add('("claude.ai/referral" OR "claude.ai/ref") filter:links filter:replies','2026-08-31')
    add('Claude ("guest pass" OR "guest passes") filter:links filter:replies','2026-07-31',term="pass")
    # Include replies at the upper date boundary in the search results.
    add(ref+' filter:replies',last)
    add(ref+' filter:replies','2026-06-25')
    add('url:"claude.ai" ("1 week" OR "7 days" OR "free week") filter:replies','2026-08-30')
    add(ref+' -filter:replies','2026-07-14','post')
    for lang in ['ja','tr','ko','es','fr','zh','pt','id','vi','ar','de','ru','th','it','hi']:
        add(ref+' lang:'+lang,'2026-09-27','mixed')
    for day in ['2026-08-24','2026-07-08','2026-06-19','2026-08-09','2026-09-11','2026-06-05','2026-05-28','2026-04-30']:
        for mode in ['filter:replies','-filter:replies']:
            add(ref+' '+mode,day,'reply' if mode[0]=='f' else 'post')
    for expr in ['"claude.ai/referral/"','"Claude" ("pass left" OR "free passes" OR "guest pass") filter:links',
                 '"claude code" ("7 days" OR "one week") filter:links','"claude pro" ("try" OR "trial") filter:links',
                 'Claude ("招待" OR "お試し" OR "一週間" OR "ゲストパス") filter:links',
                 'Claude ("ücretsiz" OR "davetiye" OR "haftalık") filter:links','Claude ("invitación" OR "prueba gratis") filter:links',
                 'Claude ("dùng thử" OR "vé mời" OR "tặng" OR "ai cần") filter:links',
                 'Claude ("免费" OR "邀请" OR "体验") filter:links',
                 'Claude ("무료" OR "체험") filter:links']:
        for day in ['2026-08-31','2026-06-30']:
            add(expr,day,'mixed','pass','2026-03-27')
    return tasks
