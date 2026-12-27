"""Small opt-in UI capability check. Never starts a job or touches the ticket DB."""
import argparse
import asyncio
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import sys
from datetime import date, timedelta
import calendar

from playwright.async_api import async_playwright, Error as BrowserError

from x_reader import Reader, Stopped

PROFILE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ClaudeInviteCheck" / "Experiment" / "X"
HOLD = PROFILE.parent / "attention.json"


@asynccontextmanager
async def isolated(playwright, profile, *, offline=False):
    ctx = await playwright.chromium.launch_persistent_context(
        str(profile), headless=True, chromium_sandbox=True, service_workers="block",
        accept_downloads=False, viewport={"width": 1280, "height": 850},
        args=["--disable-extensions", "--disable-background-networking", "--disable-sync",
              "--no-first-run", "--mute-audio", "--disable-notifications"] +
             (["--host-resolver-rules=MAP * ~NOTFOUND", "--no-proxy-server"] if offline else []))
    try:
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        if len(ctx.pages) != 1 or page.url not in ("about:blank", ""):
            raise Stopped("unexpected_profile_state")
        yield page
    finally:
        await ctx.close()


def example_query(today):
    year, month = divmod(today.year * 12 + today.month - 1 - 3, 12)
    end = date(year, month + 1, min(today.day, calendar.monthrange(year, month + 1)[1]))
    return f'url:"claude.ai/referral" since:{end-timedelta(days=14)} until:{end}'


async def run():
    if HOLD.exists():
        return dict(outcome="attention_required", events=[])
    PROFILE.parent.mkdir(parents=True, exist_ok=True)
    if PROFILE.is_symlink() or (hasattr(PROFILE, "is_junction") and PROFILE.is_junction()):
        return dict(outcome="unsafe_profile", events=[])
    reader = None
    try:
        async with async_playwright() as pw:
            async with isolated(pw, PROFILE) as page:
                reader = Reader(page)
                async with asyncio.timeout(65):
                    outcome = await reader.sample(example_query(date.today()))
    except Stopped as e:
        outcome = str(e)
    except TimeoutError:
        outcome = "deadline"
    except BrowserError:
        outcome = "launch_or_browser_error"
    http = reader.http if reader else None
    if outcome in {"verification", "http_403", "http_401", "http_429", "rate_limit", "login"}:
        HOLD.write_text(json.dumps({"source": "X", "reason": outcome, "http": http}), "utf-8")
    return dict(outcome=outcome, events=reader.events if reader else [],
                http=http,
                posts=len(reader.posts) if reader else 0,
                links=len({url for row in reader.posts.values() for url in row["items"]}) if reader else 0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--live-x", action="store_true", required=True,
                     help="One live X interface check using the dedicated profile only")
    cli.parse_args()
    report = asyncio.run(run())
    print(json.dumps(report))
    sys.exit(0 if report["outcome"] == "read" else 2)
