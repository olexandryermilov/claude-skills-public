#!/usr/bin/env python3
"""digest of one Claude Code session transcript, for writing a decision log.

usage:
  extract.py --session-id <uuid>      digest of that session
  extract.py --list                   recent sessions of the current project
  extract.py                          most recent session of the current project (warns)

reads <config dir>/projects/<project slug>/<session>.jsonl, where the config dir is
$CLAUDE_CONFIG_DIR or ~/.claude. prints only what a log needs: what the user asked, what the
assistant said it decided, and which files and commands it touched. tool output is dropped.
"""
import argparse, glob, json, os, re, sys, time

CAP_USER, CAP_ASSIST, CAP_TOTAL = 700, 500, 24000

def config_dir():
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")

def project_slug(cwd):
    return re.sub(r"[^A-Za-z0-9]", "-", cwd)

def candidates(cwd):
    root = os.path.join(config_dir(), "projects")
    here = os.path.join(root, project_slug(cwd), "*.jsonl")
    files = glob.glob(here)
    return sorted(files, key=os.path.getmtime, reverse=True)

def find(session_id):
    hits = glob.glob(os.path.join(config_dir(), "projects", "*", session_id + ".jsonl"))
    return hits[0] if hits else None

def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")

def is_noise(t):
    t = t.strip()
    return (not t) or t.startswith("<system-reminder") or t.startswith("<command-") or t.startswith("<local-command") or "[Request interrupted" in t

def short(t, n):
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= n else t[: n - 1] + "…"

def digest(path):
    lines, branch, cwd, t0, t1 = [], None, None, None, None
    for raw in open(path, encoding="utf-8", errors="replace"):
        try:
            e = json.loads(raw)
        except Exception:
            continue
        ts = e.get("timestamp")
        if ts:
            t0 = t0 or ts; t1 = ts
        branch = e.get("gitBranch") or branch
        cwd = e.get("cwd") or cwd
        kind = e.get("type")
        msg = e.get("message") if isinstance(e.get("message"), dict) else {}
        if kind == "user":
            c = msg.get("content")
            if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
                continue
            t = text_of(c)
            if not is_noise(t):
                lines.append("USER: " + short(t, CAP_USER))
        elif kind == "assistant":
            for b in msg.get("content", []) if isinstance(msg.get("content"), list) else []:
                if b.get("type") == "text" and b.get("text", "").strip():
                    lines.append("ASSISTANT: " + short(b["text"], CAP_ASSIST))
                elif b.get("type") == "tool_use":
                    i = b.get("input", {})
                    what = i.get("file_path") or i.get("command") or i.get("pattern") or i.get("description") or ""
                    lines.append(f"  [{b.get('name')}] " + short(str(what), 120))
    head = [f"session: {os.path.basename(path)[:-6]}", f"cwd: {cwd}", f"branch: {branch}", f"from: {t0}", f"to: {t1}", ""]
    out = "\n".join(head + lines)
    if len(out) > CAP_TOTAL:  # keep the start (intent) and the end (outcome)
        half = CAP_TOTAL // 2
        out = out[:half] + "\n… (middle of the session omitted) …\n" + out[-half:]
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--session-id"); ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    cwd = os.getcwd()
    if a.list:
        for f in candidates(cwd)[:10]:
            print(time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(f))), os.path.basename(f)[:-6])
        return
    path = find(a.session_id) if a.session_id else None
    if a.session_id and not path:
        sys.exit(f"no transcript for session {a.session_id} under {config_dir()}/projects")
    if not path:
        c = candidates(cwd)
        if not c:
            sys.exit(f"no transcripts for {cwd} under {config_dir()}/projects")
        path = c[0]
        print("warning: no --session-id given, using the most recent transcript of this project", file=sys.stderr)
    print(digest(path))

main()
