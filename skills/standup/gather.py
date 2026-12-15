#!/usr/bin/env python3
"""
Collects everything needed for a daily standup report and prints one JSON blob:
  - window: since/until (local + utc)
  - sessions: claude code sessions with activity in the window (human prompts,
    ai titles, linked PRs, a few closing assistant messages)
  - prs: my PRs opened / merged / closed / pushed-to in the window

Window rule (dailies run mon-thu): monday -> since thursday 00:00 local,
any other day -> since yesterday 00:00 local. --since overrides.

usage: gather.py [--since 2026-10-15[T09:00]] [--include-personal]
"""
import argparse, json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECTS = Path.home() / ".claude" / "projects"
# github owners whose repos count as personal, e.g. STANDUP_PERSONAL_OWNERS=myuser,myorg
PERSONAL_OWNERS = {o for o in os.environ.get("STANDUP_PERSONAL_OWNERS", "").split(",") if o}
PERSONAL_DIRS = [str(Path.home() / "personal")]

MAX_PROMPTS = 30
PROMPT_CHARS = 300
TAIL_REPLIES = 3
REPLY_CHARS = 500
NOISE_COMMANDS = {"/clear", "/compact", "/model", "/fast", "/config", "/resume", "/exit", "/cost", "/status"}
NOISE_PREFIXES = ("<local-command", "<system-reminder", "<task-notification", "<bash-", "<artifact-content",
                  "Caveat:", "This session is being continued", "[Request interrupted")


def window_start(now: datetime, since: str | None) -> datetime:
    if since:
        dt = datetime.fromisoformat(since)
        return dt if dt.tzinfo else dt.astimezone()
    back = 4 if now.weekday() == 0 else 1  # monday -> thursday
    day = (now - timedelta(days=back)).date()
    return datetime(day.year, day.month, day.day).astimezone()


def parse_ts(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def human_text(rec: dict) -> str | None:
    """Text of a real human prompt, or None for tool results / meta / wrappers."""
    if rec.get("isMeta") or rec.get("isSidechain"):
        return None
    origin = (rec.get("origin") or {}).get("kind")
    if origin and origin != "human":
        return None
    content = (rec.get("message") or {}).get("content")
    if isinstance(content, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            return None
        content = "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    if not isinstance(content, str) or not content.strip():
        return None
    m = re.search(r"<command-name>(.*?)</command-name>", content)
    if m:
        if m.group(1) in NOISE_COMMANDS:
            return None
        args = re.search(r"<command-args>(.*?)</command-args>", content, re.S)
        return f"{m.group(1)} {args.group(1).strip() if args else ''}".strip()
    if rec.get("isCompactSummary") or content.lstrip().startswith(NOISE_PREFIXES):
        return None
    return content.strip()


def assistant_text(rec: dict) -> str | None:
    if rec.get("isSidechain"):
        return None
    content = (rec.get("message") or {}).get("content")
    if not isinstance(content, list):
        return None
    text = "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text").strip()
    return text or None


def clip(s: str, n: int) -> str:
    s = re.sub(r"\s+", " ", s)
    return s if len(s) <= n else s[: n - 1] + "…"


def read_session(path: Path, since_utc: datetime, self_id: str | None) -> dict | None:
    if path.stem == self_id:
        return None
    cwd = branch = entrypoint = None
    title = None
    prompts, replies, prs = [], [], {}
    first = last = None
    with open(path, errors="replace") as f:
        for line in f:
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            t = r.get("type")
            entrypoint = entrypoint or r.get("entrypoint")
            if t == "ai-title":
                title = r.get("aiTitle") or title
                continue
            ts = parse_ts(r.get("timestamp"))
            if not ts or ts < since_utc:
                continue
            if t == "pr-link" and r.get("prUrl"):
                prs[r["prUrl"]] = r.get("prRepository")
            elif t == "user":
                txt = human_text(r)
                if txt:
                    prompts.append(clip(txt, PROMPT_CHARS))
                    first, last = first or ts, ts
                    cwd, branch = r.get("cwd") or cwd, r.get("gitBranch") or branch
            elif t == "assistant":
                txt = assistant_text(r)
                if txt:
                    replies.append(clip(txt, REPLY_CHARS))
                    last = ts
    if entrypoint == "sdk-cli" or not prompts:  # headless spawns (pre-pr reviewers etc.)
        return None
    n_prompts = len(prompts)
    if len(prompts) > MAX_PROMPTS:
        prompts = prompts[:20] + ["…"] + prompts[-(MAX_PROMPTS - 20):]
    return {
        "session_id": path.stem,
        "project_dir": cwd,
        "branch": branch,
        "title": title,
        "first": first.isoformat(),
        "last": last.isoformat(),
        "human_prompts": n_prompts,
        "prompts": prompts,
        "closing_replies": replies[-TAIL_REPLIES:],
        "pr_links": sorted(prs),
    }


def is_personal_dir(d: str | None) -> bool:
    return bool(d) and any(d == p or d.startswith(p + "/") for p in PERSONAL_DIRS)


def gather_sessions(since: datetime, include_personal: bool) -> list:
    since_utc = since.astimezone(timezone.utc)
    self_id = os.environ.get("CLAUDE_CODE_SESSION_ID")
    files = [p for p in PROJECTS.glob("*/*.jsonl") if p.stat().st_mtime >= since.timestamp()]
    with ThreadPoolExecutor(8) as ex:
        out = [s for s in ex.map(lambda p: read_session(p, since_utc, self_id), files) if s]
    if not include_personal:
        out = [s for s in out if not is_personal_dir(s["project_dir"])]
    return sorted(out, key=lambda s: s["first"])


def gh(*args) -> str:
    env = {k: v for k, v in os.environ.items() if k != "GITHUB_TOKEN"}  # stale token breaks gh
    return subprocess.run(["gh", *args], capture_output=True, text=True, env=env, check=True).stdout


def classify_pr(hit: dict, since_utc: datetime, me: str) -> dict | None:
    repo = hit["repository"]["nameWithOwner"]
    d = json.loads(gh("pr", "view", str(hit["number"]), "-R", repo, "--json",
                      "number,title,url,state,isDraft,createdAt,mergedAt,closedAt,headRefName,body,commits,reviews,additions,deletions"))
    inwin = lambda s: (parse_ts(s) or datetime.min.replace(tzinfo=timezone.utc)) >= since_utc
    my_commits = [
        c for c in d.get("commits") or []
        if inwin(c.get("committedDate")) and any((a.get("login") or "").lower() == me.lower() for a in c.get("authors") or [])
    ]
    events = []
    if inwin(d["createdAt"]):
        events.append("opened")
    if d.get("mergedAt") and inwin(d["mergedAt"]):
        events.append("merged")
    elif d["state"] == "CLOSED" and inwin(d.get("closedAt")):
        events.append("closed")
    if my_commits and "opened" not in events:
        events.append("pushed")
    if not events:
        return None  # only bot/reviewer noise bumped updatedAt
    reviews = [r for r in d.get("reviews") or [] if inwin(r.get("submittedAt")) and (r.get("author") or {}).get("login") != me]
    return {
        "repo": repo,
        "number": d["number"],
        "title": d["title"],
        "url": d["url"],
        "state": "DRAFT" if d["isDraft"] and d["state"] == "OPEN" else d["state"],
        "events": events,
        "branch": d["headRefName"],
        "size": f"+{d['additions']}/-{d['deletions']}",
        "commits_in_window": [clip(c["messageHeadline"], 120) for c in my_commits],
        "reviews_received": [f"{(r.get('author') or {}).get('login')}: {r['state']}" for r in reviews],
        "body": clip(d.get("body") or "", 600),
    }


def gather_prs(since: datetime, include_personal: bool) -> tuple[list, str | None]:
    try:
        me = gh("api", "user", "-q", ".login").strip()
        since_q = since.isoformat(timespec="seconds")
        hits = json.loads(gh("search", "prs", "--author", "@me", "--updated", f">={since_q}",
                             "--json", "repository,number", "--limit", "100"))
    except subprocess.CalledProcessError as e:
        return [], f"gh failed: {e.stderr.strip()[:300]}"
    if not include_personal:
        hits = [h for h in hits if h["repository"]["nameWithOwner"].split("/")[0] not in PERSONAL_OWNERS]
    since_utc = since.astimezone(timezone.utc)
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda h: _safe(classify_pr, h, since_utc, me), hits))
    errors = [r["error"] for r in res if r and "error" in r]
    prs = [r for r in res if r and "error" not in r]
    return sorted(prs, key=lambda p: (p["repo"], p["number"])), ("; ".join(errors) or None)


def _safe(fn, hit, *a):
    try:
        return fn(hit, *a)
    except subprocess.CalledProcessError as e:
        return {"error": f"{hit['repository']['nameWithOwner']}#{hit['number']}: {e.stderr.strip()[:200]}"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", help="override window start, ISO date/datetime (local tz if none)")
    ap.add_argument("--include-personal", action="store_true", help="keep ~/personal sessions and repos I own")
    a = ap.parse_args()
    now = datetime.now().astimezone()
    since = window_start(now, a.since)
    with ThreadPoolExecutor(2) as ex:
        fs = ex.submit(gather_sessions, since, a.include_personal)
        fp = ex.submit(gather_prs, since, a.include_personal)
        sessions, (prs, pr_error) = fs.result(), fp.result()
    json.dump({
        "window": {"since": since.isoformat(timespec="minutes"), "until": now.isoformat(timespec="minutes"),
                   "weekday": now.strftime("%A")},
        "include_personal": a.include_personal,
        "sessions": sessions,
        "prs": prs,
        "pr_error": pr_error,
    }, sys.stdout, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
