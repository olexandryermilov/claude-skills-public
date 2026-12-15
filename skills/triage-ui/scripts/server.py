#!/usr/bin/env python3
"""Generic local same-origin triage server. Shared by triage skills.
Usage: server.py <dir>
Reads <dir>/items.json, persists Fix/Ignore-style decisions to <dir>/decisions.json.

items.json schema (all top-level UI fields optional, sensible defaults applied):
{
  "title":  "PR #123 — comment triage",          # browser + header title
  "link":   "https://github.com/o/r/pull/123",    # optional, header becomes a link
  "intro":  "free text shown above the list",      # supports **bold** and `code`
  "options":[ {"id":"fix","label":"✓ Fix","color":"#1a7f37"},   # the decision buttons
              {"id":"ignore","label":"✕ Ignore","color":"#9a6700"} ],
  "note_placeholder": "optional note …",
  "items": [ {
     "id":"item0", "kind":"single|theme|summary", "label":"short title",
     "count": 2,
     "badges": [ {"text":"theme ×2","cls":"theme"} ],          # optional chips
     "members": [ { "heading":"@user · path:line", "body":"...",
                    "subnotes":[ {"label":"@x","body":"..."} ] } ],  # extra fields pass through untouched
     "preseed": { "decision":"fix", "note":"…" }               # optional pre-filled ruling
  } ]
}
decisions.json: { "decisions": { "<item id>": {"decision":"<option id>","note":"..."} }, "done": bool }

Same-origin (page served BY this server) so fetch('/save') needs no CORS/auth.
Atomic writes (.tmp + replace). GET / re-injects preseed merged with saved state so
reloads — and next-turn resumes — restore exactly where the user left off.
Prints REVIEW_URL=... then serves until killed.
"""
import json, socket, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

OUT = Path(sys.argv[1])
DATA = json.loads((OUT / "items.json").read_text())
ITEMS = DATA.get("items", [])
OPTIONS = DATA.get("options") or [
    {"id": "approve", "label": "✓ Approve", "color": "#1a7f37"},
    {"id": "decline", "label": "✕ Decline", "color": "#d1242f"},
]
DEC = OUT / "decisions.json"

# preseed map from items, so a fresh decisions.json still shows pre-filled rulings
PRESEED = {it["id"]: it["preseed"] for it in ITEMS if it.get("preseed")}

def load_dec():
    if DEC.exists():
        try: return json.loads(DEC.read_text())
        except Exception: return {}
    return {}

PAGE = r"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>__TITLE__</title>
<style>
 :root{--ink:#1f2328;--mut:#656d76;--line:#d0d7de;--soft:#f6f8fa}
 *{box-sizing:border-box} body{margin:0;font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;color:var(--ink);background:#fbfcfd}
 .top{position:sticky;top:0;z-index:10;background:rgba(255,255,255,.95);backdrop-filter:blur(6px);border-bottom:1px solid var(--line);padding:12px 20px;display:flex;gap:16px;align-items:center;flex-wrap:wrap}
 .top h1{font-size:16px;margin:0} .top a{color:#0969da;text-decoration:none}
 .bar{height:6px;width:160px;background:var(--soft);border-radius:999px;overflow:hidden;border:1px solid var(--line)} .bar>i{display:block;height:100%;background:#1a7f37;width:0%}
 .prog{font-size:13px;color:var(--mut)} .save{font-size:12px;color:var(--mut);margin-left:auto} .save.dirty{color:#9a6700} .save.ok{color:#1a7f37}
 .filters{display:flex;gap:6px;flex-wrap:wrap} .filters button{font:12px inherit;border:1px solid var(--line);background:#fff;border-radius:999px;padding:4px 11px;cursor:pointer;color:var(--mut)} .filters button.on{background:var(--ink);color:#fff;border-color:var(--ink)}
 .wrap{max-width:920px;margin:0 auto;padding:20px 20px 120px} .lede{color:var(--mut);font-size:14px;margin:0 0 18px} .lede code,code{font:12px ui-monospace,Menlo,monospace;background:var(--soft);padding:0 5px;border-radius:4px}
 .card{background:#fff;border:1px solid var(--line);border-left:4px solid var(--line);border-radius:10px;padding:14px 16px;margin:0 0 12px}
 .chl{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap} .ttl{font-weight:600}
 .chip{font-size:10.5px;font-weight:700;padding:1px 7px;border-radius:999px;border:1px solid var(--line);background:var(--soft);color:var(--mut)}
 .chip.theme{background:#fff8c5;color:#7d4e00;border-color:#eac54f} .chip.summary{background:#f3e8ff;color:#6e40c9;border-color:#e0ccff} .chip.p1{background:#ffebe9;color:#d1242f;border-color:#ffc1bc}
 details{margin:6px 0} summary{cursor:pointer;color:var(--mut);font-size:12.5px;font-weight:600}
 .member{border-top:1px dashed var(--line);padding-top:8px;margin-top:8px} .member:first-child{border-top:none}
 .mhead{font-size:12px;color:var(--mut)} .mbody{font-size:13.5px;white-space:pre-wrap;word-break:break-word}
 .sub{font-size:12.5px;color:var(--mut);margin-top:4px;padding-left:10px;border-left:2px solid var(--line)}
 .ctrls{display:flex;gap:8px;align-items:center;margin-top:10px;flex-wrap:wrap}
 .ctrls button{font:13px inherit;border:1px solid var(--line);background:#fff;border-radius:7px;padding:6px 14px;cursor:pointer;font-weight:600}
 .ctrls button.sel{color:#fff}
 .ctrls button:not(.sel):hover{background:var(--soft)}
 textarea{width:100%;margin-top:10px;border:1px solid var(--line);border-radius:7px;padding:8px 10px;font:13px inherit;resize:vertical;min-height:40px}
 textarea:focus{outline:none;border-color:#0969da}
 .done{position:fixed;right:20px;bottom:20px;background:var(--ink);color:#fff;border:none;border-radius:10px;padding:12px 18px;font:14px inherit;font-weight:700;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.18)} .done.complete{background:#1a7f37}
 .hide{display:none}
</style></head><body>
<div class="top"><h1>__HEADER__</h1>
 <div class="bar"><i id="bf"></i></div><span class="prog" id="prog"></span><span class="save" id="save">saved</span>
 <div class="filters" id="filters"></div></div>
<div class="wrap"><p class="lede">__INTRO__</p><div id="list"></div></div>
<button class="done" id="done">Finish</button>
<script>
const ITEMS=__ITEMS__, OPTIONS=__OPTIONS__, NOTE_PH=__NOTEPH__;
let STATE=__STATE__, filter="all";
function esc(s){return (s||"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");}
function md(t){if(!t)return"";t=esc(t);return t.replace(/`([^`]+)`/g,"<code>$1</code>").replace(/\*\*([^*]+)\*\*/g,"<strong>$1</strong>");}
function colorOf(id){const o=OPTIONS.find(o=>o.id===id);return o?o.color:"#656d76";}
function renderFilters(){
 const f=document.getElementById("filters");
 let html=`<button data-f="all" class="on">All</button><button data-f="pending">Pending</button>`;
 OPTIONS.forEach(o=>html+=`<button data-f="${o.id}">${esc(o.label.replace(/^[^A-Za-z]+/,""))}</button>`);
 f.innerHTML=html;
 f.querySelectorAll("button").forEach(b=>b.onclick=()=>{filter=b.dataset.f;f.querySelectorAll("button").forEach(x=>x.classList.toggle("on",x===b));render();});
}
function render(){
 const L=document.getElementById("list");L.innerHTML="";
 ITEMS.forEach(it=>{
  const st=STATE[it.id]||{};
  const show=filter==="all"||(filter==="pending"&&!st.decision)||(filter===st.decision);
  const badges=(it.badges||[]).map(b=>`<span class="chip ${b.cls||''}">${esc(b.text)}</span>`).join("");
  const members=(it.members||[]).map(m=>`<div class="member"><div class="mhead">${esc(m.heading||"")}</div><div class="mbody">${md(m.body||"")}</div>${(m.subnotes||[]).map(s=>`<div class="sub"><b>${esc(s.label||"")}</b> ${esc(s.body||"")}</div>`).join("")}</div>`).join("");
  const open=(it.members||[]).length<=1?"open":"";
  const btns=OPTIONS.map(o=>`<button data-id="${it.id}" data-d="${o.id}" class="${st.decision===o.id?'sel':''}" style="${st.decision===o.id?`background:${o.color};border-color:${o.color}`:''}">${esc(o.label)}</button>`).join("");
  const c=document.createElement("div");c.className="card"+(show?"":" hide");
  c.style.borderLeftColor=st.decision?colorOf(st.decision):"var(--line)";
  c.innerHTML=`<div class="chl">${badges}<span class="ttl">${esc(it.label)}</span></div>
    ${members?`<details ${open}><summary>${(it.members||[]).length>1?`show ${it.members.length} items`:"show detail"}</summary>${members}</details>`:""}
    <div class="ctrls">${btns}</div>
    <textarea id="n-${it.id}" placeholder="${esc(NOTE_PH)}">${esc(st.note||"")}</textarea>`;
  L.appendChild(c);
 });
 wire();prog();
}
function wire(){
 document.querySelectorAll(".ctrls button").forEach(b=>b.onclick=()=>{const id=b.dataset.id;STATE[id]=STATE[id]||{};STATE[id].decision=STATE[id].decision===b.dataset.d?null:b.dataset.d;save();render();});
 document.querySelectorAll("textarea").forEach(t=>{const id=t.id.slice(2);t.oninput=()=>{STATE[id]=STATE[id]||{};STATE[id].note=t.value;deb();};});
}
function prog(){const n=ITEMS.length,d=ITEMS.filter(it=>STATE[it.id]&&STATE[it.id].decision).length;
 document.getElementById("prog").textContent=d+" / "+n+" decided";document.getElementById("bf").style.width=(n?100*d/n:0)+"%";
 const db=document.getElementById("done");db.classList.toggle("complete",d===n&&n>0);db.textContent=(d===n&&n>0)?"✓ Finish":"Finish";}
let t0;function deb(){clearTimeout(t0);t0=setTimeout(save,400);}
function save(done){const el=document.getElementById("save");el.textContent="saving…";el.className="save dirty";
 fetch("/save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({decisions:STATE,done:!!done})})
  .then(r=>{el.textContent=r.ok?"saved ✓":"save FAILED";el.className=r.ok?"save ok":"save dirty";}).catch(()=>{el.textContent="save FAILED (server down?)";el.className="save dirty";});prog();}
document.getElementById("done").onclick=()=>{save(true);const el=document.getElementById("save");el.textContent="finished — tell Claude you're done";el.className="save ok";};
renderFilters();render();
</script></body></html>"""

def render_page():
    title = DATA.get("title", "Triage")
    link = DATA.get("link")
    header = f'<a href="{link}" target="_blank">{title}</a>' if link else title
    saved = load_dec().get("decisions", {})
    state = {it["id"]: {**(it.get("preseed") or {}), **saved.get(it["id"], {})}
             for it in ITEMS if (it.get("preseed") or saved.get(it["id"]))}
    return (PAGE
            .replace("__TITLE__", json.dumps(title)[1:-1])
            .replace("__HEADER__", header)
            .replace("__INTRO__", DATA.get("intro", ""))
            .replace("__ITEMS__", json.dumps(ITEMS))
            .replace("__OPTIONS__", json.dumps(OPTIONS))
            .replace("__NOTEPH__", json.dumps(DATA.get("note_placeholder", "optional note")))
            .replace("__STATE__", json.dumps(state)))

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _s(self, c, b, ct="text/html; charset=utf-8"):
        b = b.encode() if isinstance(b, str) else b
        self.send_response(c); self.send_header("Content-Type", ct)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path in ("/", "/index.html"): self._s(200, render_page())
        elif self.path == "/decisions": self._s(200, json.dumps(load_dec(), indent=2), "application/json")
        else: self._s(404, "not found")
    def do_POST(self):
        if self.path == "/save":
            ln = int(self.headers.get("Content-Length", 0))
            try: payload = json.loads(self.rfile.read(ln) or b"{}")
            except Exception: self._s(400, "bad json"); return
            tmp = DEC.with_suffix(".tmp"); tmp.write_text(json.dumps(payload, indent=2)); tmp.replace(DEC)
            self._s(200, json.dumps({"ok": True}), "application/json")
        else: self._s(404, "not found")

def free_port(start=8765):
    for p in range(start, start + 60):
        with socket.socket() as s:
            try: s.bind(("127.0.0.1", p)); return p
            except OSError: continue
    raise SystemExit("no free port")

if __name__ == "__main__":
    port = free_port()
    (OUT / "server_port.txt").write_text(str(port))
    print(f"REVIEW_URL=http://127.0.0.1:{port}/   items={len(ITEMS)}")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
