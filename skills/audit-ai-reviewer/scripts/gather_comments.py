#!/usr/bin/env python3
"""Extract a CI AI reviewer's findings across PRs into triage-ui units.json + ui.json.
Usage: gather_comments.py <dir> <repo> <bot-login> <pr> [<pr> ...]

For each PR it pulls issue comments, reviews, and inline review comments, then isolates
the bot's findings: the sticky verdict/summary, the final (non-superseded) review's
"All Findings" list, and the deduped inline findings with their issue/why/fix text.
Cleans out Cursor-fix links, HTML markers, and footers. Emits one unit per distinct
finding so triage-ui/group.py can cluster recurring ones ("no PR body", "no tests", …)
into themes for a single ruling. Decision buttons default to Approve/Decline.

This generalizes the migration-reviewer audit: any reviewer that posts as <bot-login>
with codex-review-style markers works; pass the right bot login.
"""
import json, re, subprocess, sys
from pathlib import Path

OUT = Path(sys.argv[1]); REPO = sys.argv[2]; BOT = sys.argv[3]; PRS = [int(x) for x in sys.argv[4:]]
STICKY, V2 = "codex-review-sticky", "codex-review-v2"

def gh_json(path):
    # gh --paginate concatenates array bodies (`][`), which isn't valid JSON; stitch them.
    r = subprocess.run(["gh", "api", "--paginate", path], capture_output=True, text=True)
    s = (r.stdout or "").strip()
    if r.returncode != 0 or not s:
        return []
    try:
        if s.startswith("["):
            return json.loads("[" + re.sub(r'\]\s*\[', ",", s)[1:-1] + "]")
        return [json.loads(s)]
    except Exception:
        return []

def strip_cruft(t):
    if not t: return ""
    t = re.sub(r'\n*\[Fix (in Cursor|all findings).*', '', t, flags=re.S)
    t = re.sub(r'<!--.*?-->', '', t, flags=re.S)
    t = re.sub(r'<sub>.*?</sub>', '', t, flags=re.S)
    t = re.sub(r'</?details>', '', t); t = re.sub(r'<summary>.*?</summary>', '', t, flags=re.S)
    t = re.sub(r'Was this helpful\?.*', '', t, flags=re.S)
    t = "\n".join(re.sub(r'^\s*>\s?', '', ln) for ln in t.splitlines())
    return re.sub(r'\n{3,}', '\n\n', t).strip()

def sev_of(b):
    if re.search(r'\[P1\]', b) or '🛑' in b: return "P1"
    if '⚠️' in b: return "warn"
    if '💡' in b: return "suggestion"
    return ""
def norm(t): return re.sub(r'[^a-z0-9 ]', ' ', (t or "").lower()).split()
def jacc(a, b):
    sa, sb = set(norm(a)), set(norm(b))
    return (len(sa & sb) / len(sa | sb)) if (sa and sb) else 0.0

def latest(items, pred):
    c = [x for x in items if pred(x)]
    return c[-1] if c else None

findings = []  # {pr, verdict, title, file, sev, detail}
for pr in PRS:
    issues = gh_json(f"repos/{REPO}/issues/{pr}/comments")
    reviews = gh_json(f"repos/{REPO}/pulls/{pr}/reviews")
    comments = gh_json(f"repos/{REPO}/pulls/{pr}/comments")

    sticky = latest(issues, lambda c: c.get("user", {}).get("login") == BOT and STICKY in (c.get("body") or ""))
    review = latest(reviews, lambda r: r.get("user", {}).get("login") == BOT and V2 in (r.get("body") or "")
                    and "Superseded" not in (r.get("body") or ""))
    src = (sticky or {}).get("body", "") or (review or {}).get("body", "")
    mv = re.search(r'(?:Migration AI Review —|Verdict:)\s*\*{0,2}(PASS|WARN|FAIL)\*{0,2}', src)
    verdict = mv.group(1) if mv else "?"

    # pool of detailed inline bot findings
    pool = []
    for c in comments:
        if c.get("user", {}).get("login") != BOT: continue
        body = c.get("body") or ""
        tm = re.match(r'\s*\*\*(.+?)\*\*', body)
        title = tm.group(1).strip() if tm else body.splitlines()[0][:80] if body else ""
        clean = re.sub(r'^\s*\*\*' + re.escape(title) + r'\*\*\s*', '', strip_cruft(body)).strip()
        line = c.get("line")
        pool.append({"title": title, "file": (f'{c.get("path")}:{line}' if line else c.get("path")) or "",
                     "sev": sev_of(body), "detail": clean})
    # not-in-diff finding details from bot review bodies (e.g. pull_request_body)
    for r in reviews:
        if r.get("user", {}).get("login") != BOT: continue
        for head, bdy in re.findall(r'<details><summary>(.*?)</summary>(.*?)</details>', r.get("body") or "", flags=re.S):
            tm = re.search(r'\*\*(.+?)\*\*', bdy)
            title = tm.group(1).strip() if tm else re.sub(r'^[^A-Za-z]*', '', head).strip()
            clean = re.sub(r'^\s*\*\*' + re.escape(title) + r'\*\*\s*', '', strip_cruft(bdy)).strip()
            pool.append({"title": title, "file": "pull_request_body", "sev": sev_of(bdy), "detail": clean})

    # canonical final list (titles + files); attach detail by fuzzy match to pool
    canon = []
    rb = (review or {}).get("body", "")
    if rb and "All Findings" in rb:
        for line in rb.split("### All Findings", 1)[1].splitlines():
            lm = re.match(r'\s*-\s*`([^`]+)`\s*[—-]\s*(.+)', line)
            if lm:
                canon.append((lm.group(1).strip(), re.sub(r'\s*\(\[Fix.*$', '', lm.group(2)).strip()))

    seen = set()
    def add(title, file, sev, detail):
        k = " ".join(sorted(set(norm(title))))
        if k in seen: return
        seen.add(k)
        findings.append({"pr": pr, "verdict": verdict, "title": title, "file": file, "sev": sev, "detail": detail})

    if canon:
        for f_file, f_title in canon:
            bm = max(pool, key=lambda p: jacc(f_title, p["title"]), default=None)
            if bm and jacc(f_title, bm["title"]) >= 0.4 and bm["detail"]:
                add(f_title, f_file, bm["sev"], bm["detail"])
            else:
                add(f_title, f_file, "", "")
    else:
        for p in pool:
            if p["detail"]: add(p["title"], p["file"], p["sev"], p["detail"])
    if not canon and not pool and verdict != "?":
        add(f"({verdict}) {((src or '').splitlines() or [''])[0][:80]}", "", "", strip_cruft(src)[:500])

# concept classifier -> (group_key, human label). Titles for the same concept vary a lot
# in wording, so we group by concept, not by literal text. Unmatched findings fall back to
# label-Jaccard in group.py (group_key omitted).
def concept(title, file):
    t = (title or "").lower(); fl = (file or "").lower()
    if fl == "pull_request_body" or any(k in t for k in
        ("checklist", "pr body", "pr description", "description", "impact and safety",
         "size and", "mutation-safety", "unbounded-mutation statement", "safety statement")):
        return "pr_body", "PR body missing the migration checklist"
    if "test" in t:
        return "tests", "Missing / insufficient tests"
    if any(k in t for k in ("metric", "progress", "log", "observability", "visibility")):
        return "observability", "Missing per-row logs / progress metrics"
    if any(k in t for k in ("param", "arity", "destructur", "tenant", "validate", "default-deny", "default deny")):
        return "input_validation", "Input validation (params / tenant / default-deny)"
    if any(k in t for k in ("idempoten", "re-run", "rerun", "run twice")):
        return "idempotency", "Idempotency / re-run guard"
    if any(k in t for k in ("rollback", "irreversib", "reversib")):
        return "rollback", "Rollback / irreversibility justification"
    if any(k in t for k in ("unbounded", "batch", "blast")):
        return "unbounded", "Unbounded batch mutation / blast radius"
    return None, None

# build units
SEVCLS = {"P1": "p1", "warn": "", "suggestion": ""}
units = []
for f in findings:
    badges = [{"text": f["sev"], "cls": SEVCLS.get(f["sev"], "")}] if f["sev"] else []
    key, klabel = concept(f["title"], f["file"])
    u = {
        "label": f["title"], "kind": "finding", "clusterable": True, "badges": badges,
        "member": {"heading": f'#{f["pr"]} · {f["file"] or "—"}  ·  verdict {f["verdict"]}',
                   "body": f["detail"] or f["title"],
                   "subnotes": [{"label": "originally", "body": f['title']}]},
    }
    if key:
        u["group_key"] = key; u["group_label"] = klabel
    units.append(u)

(OUT / "units.json").write_text(json.dumps(units, indent=2))
(OUT / "ui.json").write_text(json.dumps({
    "title": f"AI reviewer audit — {len(set(f['pr'] for f in findings))} PR(s), {len(units)} finding(s)",
    "intro": ("Judge your CI AI reviewer's findings, grouped by recurring theme. **Approve** = a "
              "good finding, the reviewer should keep raising it. **Decline** = noise, it should stop. "
              "The note is what I'll turn into prompt edits to teach the reviewer."),
    "options": [{"id": "approve", "label": "✓ Approve", "color": "#1a7f37"},
                {"id": "decline", "label": "✕ Decline", "color": "#d1242f"}],
    "note_placeholder": "why — and how the reviewer's prompt should change",
}, indent=2))
print(f"{len(units)} finding-unit(s) across {len(set(f['pr'] for f in findings))} PR(s)")
