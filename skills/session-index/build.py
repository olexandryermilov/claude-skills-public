#!/usr/bin/env python3
"""
Mirrors every main Claude Code session transcript under ~/.claude/projects/
into a permanent archive (~/.claude/skills/session-index/archive/) and rebuilds
a searchable index over the archive.

Claude Code prunes session files after ~30 days. This script runs hourly to
copy them out before they're deleted.

Outputs:
  archive/<project_slug>/<session_id>.jsonl   mirrored transcripts
  sessions.jsonl                              one row per session
  sessions.md                                 markdown table, newest first
"""
import json, os, shutil, sys
from datetime import datetime
from pathlib import Path

PROJECTS = Path.home() / ".claude" / "projects"
OUT_DIR = Path(__file__).parent
ARCHIVE = OUT_DIR / "archive"
JSONL_OUT = OUT_DIR / "sessions.jsonl"
MD_OUT = OUT_DIR / "sessions.md"


def find_live_files():
    """Top-level .jsonl files under each project dir (skips subagents)."""
    for p in PROJECTS.glob("*/*.jsonl"):
        if "subagents" in p.parts:
            continue
        yield p


def mirror_to_archive(live_path: Path) -> Path:
    """Copy live transcript into archive if missing or stale. Returns archive path."""
    project_slug = live_path.parent.name
    dst_dir = ARCHIVE / project_slug
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / live_path.name
    needs_copy = (
        not dst.exists()
        or live_path.stat().st_size > dst.stat().st_size
        or live_path.stat().st_mtime > dst.stat().st_mtime + 1
    )
    if needs_copy:
        shutil.copy2(live_path, dst)
    return dst


def find_archived_files():
    yield from ARCHIVE.glob("*/*.jsonl")


def parse_session(path: Path) -> dict:
    cwd = git_branch = None
    ts_first = ts_last = None
    first_prompt = last_prompt = None
    user_msg_count = assistant_msg_count = 0
    total_records = 0
    user_prompts = []

    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            total_records += 1
            cwd = r.get("cwd") or cwd
            git_branch = r.get("gitBranch") or git_branch
            ts = r.get("timestamp")
            if ts:
                ts_first = ts_first or ts
                ts_last = ts

            t = r.get("type")
            if t == "user" and not r.get("isMeta"):
                msg = r.get("message", {})
                content = msg.get("content", "")
                text = ""
                if isinstance(content, str):
                    text = content
                elif isinstance(content, list):
                    parts = []
                    for b in content:
                        if isinstance(b, dict) and b.get("type") == "text":
                            parts.append(b.get("text", ""))
                    text = "\n".join(parts)
                text = text.strip()
                if (text and not text.startswith("<command-")
                        and not text.startswith("<local-command-")
                        and not text.startswith("[Request interrupted")
                        and not text.startswith("Caveat:")):
                    user_msg_count += 1
                    user_prompts.append(text)
                    if first_prompt is None:
                        first_prompt = text
                    last_prompt = text
            elif t == "assistant":
                assistant_msg_count += 1

    def trunc(s, n=200):
        if s is None:
            return None
        s = " ".join(s.split())
        return s if len(s) <= n else s[: n - 1] + "…"

    # Keep first 5 + last 3 user prompts (truncated) so the index is useful even
    # if the live source disappears.
    sample = []
    if len(user_prompts) <= 8:
        sample = user_prompts
    else:
        sample = user_prompts[:5] + user_prompts[-3:]
    prompts_sample = [trunc(p, 300) for p in sample]

    return {
        "session_id": path.stem,
        "archive_path": str(path),
        "project_dir": cwd,
        "project_slug": path.parent.name,
        "git_branch": git_branch,
        "start": ts_first,
        "end": ts_last,
        "records": total_records,
        "user_msgs": user_msg_count,
        "assistant_msgs": assistant_msg_count,
        "first_prompt": trunc(first_prompt),
        "last_prompt": trunc(last_prompt),
        "prompts_sample": prompts_sample,
        "size_kb": round(path.stat().st_size / 1024, 1),
    }


def main():
    ARCHIVE.mkdir(parents=True, exist_ok=True)

    # 1. mirror live files into archive
    mirrored = copied = 0
    for live in find_live_files():
        before_size = 0
        dst = ARCHIVE / live.parent.name / live.name
        if dst.exists():
            before_size = dst.stat().st_size
        mirror_to_archive(live)
        mirrored += 1
        if dst.stat().st_size != before_size:
            copied += 1
    print(f"mirrored {mirrored} live files ({copied} new/updated)", file=sys.stderr)

    # 2. build index from the archive (covers live + previously-pruned)
    rows = []
    archived = sorted(find_archived_files())
    for i, p in enumerate(archived, 1):
        try:
            rows.append(parse_session(p))
        except Exception as e:
            print(f"[skip] {p}: {e}", file=sys.stderr)
        if i % 50 == 0:
            print(f"  parsed {i}/{len(archived)}", file=sys.stderr)

    rows.sort(key=lambda r: r.get("start") or "", reverse=True)

    with JSONL_OUT.open("w") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    def short_date(s):
        if not s:
            return "?"
        try:
            return datetime.fromisoformat(s.replace("Z", "+00:00")).strftime("%Y-%m-%d %H:%M")
        except Exception:
            return s[:16]

    with MD_OUT.open("w") as fh:
        fh.write("# Session index\n\n")
        fh.write(f"{len(rows)} sessions, generated {datetime.now().isoformat(timespec='seconds')}\n\n")
        fh.write("| start | project | branch | user msgs | first prompt | session |\n")
        fh.write("|---|---|---|---|---|---|\n")
        for r in rows:
            proj = r.get("project_dir") or r.get("project_slug") or ""
            proj = proj.replace(str(Path.home()) + "/", "~/")
            branch = r.get("git_branch") or ""
            fp = (r.get("first_prompt") or "").replace("|", "\\|").replace("\n", " ")
            if len(fp) > 120:
                fp = fp[:119] + "…"
            fh.write(f"| {short_date(r.get('start'))} | {proj} | {branch} | {r.get('user_msgs')} | {fp} | `{r['session_id'][:8]}` |\n")

    print(f"wrote {len(rows)} sessions -> {JSONL_OUT}")
    print(f"wrote {MD_OUT}")


if __name__ == "__main__":
    main()
