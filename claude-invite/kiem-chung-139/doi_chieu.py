"""Reproduce the aggregate comparisons through job 139. No browser or network."""
import hashlib
import json
import os
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import date
from pathlib import Path


def compare(rows):
    counts = {}
    for group in ("X", "Khác", "Nhập"):
        selected = [r for r in rows if r["grp"] == group]
        if selected:
            counts[group] = f"{sum(r['result'] == 'ok' for r in selected)}/{len(selected)}"
    return counts


def same_days(rows):
    days = [{r["posted"] for r in rows if r["grp"] == g} for g in ("X", "Khác")]
    both = days[0] & days[1]
    pairs = [r for r in rows if r["posted"] in both and r["grp"] != "Nhập"]
    return len(both), compare(pairs), sorted({r["job"] for r in pairs})


def early_links(db):
    print("Tới 30/06/2025 · kho hiện tại, gồm cả lưu trữ")
    for archived, state, n in db.execute("""
        SELECT archived,state,count(*) FROM tickets
        WHERE posted BETWEEN '0001-01-01' AND '2025-06-30'
        GROUP BY archived,state ORDER BY archived,state
    """):
        print("Lưu trữ" if archived else "Đang giữ", state, n)
    print("Login đang giữ · tất cả, tới 30/06, từ 22/05 tới 04/06", tuple(db.execute("""
        SELECT count(*),sum(posted BETWEEN '0001-01-01' AND '2025-06-30'),
               sum(posted BETWEEN '2025-05-22' AND '2025-06-04')
        FROM tickets WHERE archived=0 AND state='login'
    """).fetchone()))
    print("Tới 30/06 · số vé từng kiểm tra, từng áp dụng, kết quả đầu khớp hiện tại",
          tuple(db.execute("""
        WITH checks AS (
            SELECT ticket,result,t.state,
                   row_number() OVER (PARTITION BY ticket ORDER BY job) AS rn
            FROM queue AS q JOIN tickets AS t ON t.id=q.ticket
            WHERE job<=139 AND t.posted BETWEEN '0001-01-01' AND '2025-06-30'
              AND result IS NOT NULL AND result<>'archived'
        )
        SELECT count(DISTINCT ticket),count(DISTINCT CASE WHEN result='ok' THEN ticket END),
               sum(rn=1 AND result=state) FROM checks
    """).fetchone()))
    # These files record redacted Network observations and the final DOM, not Console output.
    folder = Path(__file__).resolve().parents[2] / "kiem-chung-link-x-123" / "thu-nghiem-128"
    contest = hashlib.sha256(b"claude_invite_contest").hexdigest()[:16].upper()
    ids = [r[0] for r in db.execute(
        "SELECT ticket FROM queue WHERE job=128 AND result='login' ORDER BY ticket")]
    for tid in ids:
        page_suffix = "-keep" if tid == 1019 else ""
        net = json.loads((folder / f"network-{tid}.json").read_text(encoding="utf-8-sig"))
        page = json.loads((folder / f"page-{tid}{page_suffix}.json").read_text(encoding="utf-8-sig"))
        chain = [(s["kind"], s["http"]) for s in page["network"]]
        if not (net["id"] == page["id"] == tid and net["requestMatched"] and net["matchedCode"]
                and net["http"] == 200 and net["is_valid"] is True
                and net["campaignFingerprint"] == contest and page["dom"]["login"]
                and page["dom"]["path"] == "/login" and page["dom"]["ready"] == "complete"
                and chain == [("document", 200), ("invite", 200), ("document", 302), ("document", 200)]):
            raise ValueError(f"Bằng chứng khác báo cáo tại #{tid}")
    print("#128 · bộ Network và DOM đã khớp với cuộc thi", ids)


def report(db):
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA query_only=ON")
    db.execute("BEGIN")
    print("Phiên cuối hiện có", db.execute("SELECT max(id) FROM jobs").fetchone()[0])
    rows = list(db.execute("""
        SELECT q.job, q.ticket, q.result, q.source, t.posted,
               json_extract(j.config,'$.engine') AS engine,
               CASE WHEN q.source='X' THEN 'X'
                    WHEN q.source IN ('Nhập tay','Đã dán') THEN 'Nhập'
                    ELSE 'Khác' END AS grp
        FROM queue AS q JOIN tickets AS t ON t.id=q.ticket JOIN jobs AS j ON j.id=q.job
        WHERE q.job<=139 AND q.fresh=1 AND q.result IS NOT NULL AND q.result<>'archived'
    """))
    if len({r["ticket"] for r in rows}) != len(rows):
        raise ValueError("Có vé trùng giữa các hàng mới. Cần đối chiếu lại mẫu.")
    print("Mẫu mới có kết quả", compare(rows))
    first = [r for r in rows if r["job"] == 63 and r["grp"] == "X"]
    print("#63 · ngày chạy, tuổi tối thiểu", tuple(db.execute("""
        SELECT date(started/1000,'unixepoch','+7 hours'),json_extract(config,'$.months')
        FROM jobs WHERE id=63
    """).fetchone()))
    print("#63 · 3–9 tháng", compare([r for r in first if "2026-03-25" <= r["posted"] <= "2026-09-25"]))
    print("#63 · dưới 3 tháng", compare([r for r in first if r["posted"] > "2026-09-25"]))
    print("Nhãn nhóm khác", dict(Counter(r["source"] for r in rows if r["grp"] == "Khác")))
    summer = [r for r in rows if "2026-06-01" <= (r["posted"] or "") <= "2026-08-31"]
    print("Tháng 6–8", compare(summer))
    print("Tháng 6–8, trước #125", compare([r for r in summer if r["job"] < 125]))
    print("Tháng 6–8, từ #125", compare([r for r in summer if r["job"] >= 125]))
    dedicated = [r for r in summer if r["engine"] == "dedicated"]
    print("Ngày chung, Chrome riêng", same_days(dedicated))
    print("Bỏ #104 rồi ghép lại", same_days([r for r in dedicated if r["job"] != 104]))
    print("Từng áp dụng, đường dẫn hiện lưu, mới áp dụng", tuple(db.execute("""
        SELECT count(DISTINCT ticket),
               count(DISTINCT CASE WHEN t.url LIKE 'https://claude.ai/referral/%' THEN ticket END),
               count(DISTINCT CASE WHEN fresh=1 THEN ticket END)
        FROM queue AS q JOIN tickets AS t ON q.ticket=t.id WHERE job<=139 AND result='ok'
    """).fetchone()))
    print("Có kết quả ok theo nhãn, mọi lần kiểm tra",
          dict(db.execute("SELECT source,count(DISTINCT ticket) FROM queue "
                          "WHERE job<=139 AND result='ok' GROUP BY source")))
    print("Nhãn ở #126 cho #926", tuple(db.execute(
        "SELECT source,fresh,result FROM queue WHERE job=126 AND ticket=926").fetchone()))
    early_links(db)

    # Use actual round attribution, including child threads. A submitted URL can merge.
    credited = {}
    for row in db.execute("""
        SELECT job,round_id,count(*) AS n,sum(CASE WHEN result='ok' THEN 1 ELSE 0 END) AS ok
        FROM x_attribution JOIN queue USING(job,ticket)
        WHERE job BETWEEN 95 AND 139 AND source='X' AND fresh=1 GROUP BY job,round_id
    """):
        credited[row["job"], row["round_id"]] = row["n"], row["ok"]
    totals = Counter()
    bins = {}
    for job, raw in db.execute("SELECT id,progress FROM jobs WHERE id BETWEEN 95 AND 139 ORDER BY id"):
        p = json.loads(raw)
        spans = p.get("sources", {}).get("X", {}).get("ranges", {})
        for ix, span in spans.items():
            totals["lượt"] += 1
            if not (span.get("since") and span.get("until")):
                totals["thiếu mốc"] += 1
                continue
            totals["đủ hai mốc"] += 1
            width = (date.fromisoformat(span["until"]) - date.fromisoformat(span["since"])).days
            complete = span.get("result") in ("read", "empty")
            label = ("1–3 ngày" if width <= 3 else ">3 ngày", "xong" if complete else "khác")
            b = bins.setdefault(label, Counter())
            n, ok = credited.pop((job, int(ix)), (0, 0))
            b.update({"lượt": 1, "thấy link": span.get("candidates", 0), "mới": n, "ok": ok})
        if job in (136, 138, 139):
            submitted = sum(p["xInputs"].values())
            new = sum(r["job"] == job and r["grp"] == "X" for r in rows)
            print(f"#{job} · X gửi / mới có kết quả", submitted, new)
        if job == 138:
            print("#138 · tín hiệu toàn phiên", p["referralSignals"])
    if credited:
        raise ValueError("Còn đích mới không khớp với lượt có đủ hai mốc ngày.")
    print("Lượt tiện ích", dict(totals))
    for key in sorted(bins):
        print(*key, dict(bins[key]))


if __name__ == "__main__":
    path = Path(os.environ["LOCALAPPDATA"]) / "ClaudeInviteCheck" / "V3" / "tickets.sqlite3"
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        report(db)
