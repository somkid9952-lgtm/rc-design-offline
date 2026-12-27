# -*- coding: utf-8 -*-
"""StabiX Gen (เดิมชื่อ RCDesign) — โปรแกรมออฟไลน์ของสกิล rc-1story-bim-cad-boq-design (Windows 10/11, โฟลเดอร์พกพา)
A small web server on 127.0.0.1 + a Microsoft Edge window in app mode (falls back to the default browser).
  /                      home: projects, new project from DWG / DXF / PDF
  /p/<id>/               the 3D model page of a project (the skill's page + shim.js: Run on this computer)
  /p/<id>/files/<name>   report PDF, BOQ, CAD zip, JSON
  /p/<id>/db/<path>      the page's small database (runs/status …) — JSON files in <project>/.db
  /p/<id>/run            ⚡ Run: merge the page's edits (runs/latest) → core/pipeline.py fast|full
Projects live in Documents\\StabiXGen\\projects (RC_DATA to change).  python main.py [--no-window] [--port N]"""
import os, sys, json, re, time, shutil, threading, subprocess, socket, uuid, webbrowser, traceback, email.parser, email.policy, mimetypes
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote

APP = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(APP)
CORE = os.environ.get("RC_CORE") or os.path.join(ROOT, "core")
WEB = os.path.join(APP, "web")
sys.path.insert(0, CORE)
os.environ.setdefault("PYTHONUTF8", "1"); os.environ.setdefault("MPLBACKEND", "Agg")
os.environ["RC_APP"] = "1"
for d in ("bin", os.path.join("bin", "libredwg"), os.path.join("bin", "poppler"), os.path.join("bin", "tesseract")):      # bundled tools first
    q = os.path.join(ROOT, d)
    if os.path.isdir(q): os.environ["PATH"] = q + os.pathsep + os.environ.get("PATH", "")
if os.path.isdir(os.path.join(ROOT, "bin", "tesseract", "tessdata")): os.environ.setdefault("TESSDATA_PREFIX", os.path.join(ROOT, "bin", "tesseract", "tessdata"))
import rcenv  # noqa: E402

def _docs():
    if os.name == "nt":
        try:
            import ctypes.wintypes
            buf = ctypes.create_unicode_buffer(ctypes.wintypes.MAX_PATH); ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf)
            if buf.value: return buf.value
        except Exception: pass
    return os.path.join(os.path.expanduser("~"), "Documents")
DATA = os.environ.get("RC_DATA") or os.path.join(_docs(), "StabiXGen")
_OLD = os.path.join(_docs(), "RCDesign")                   # v0.1.0 kept projects in Documents\\RCDesign — move them over once
if not os.environ.get("RC_DATA") and os.path.isdir(_OLD) and not os.path.exists(DATA):
    try: os.rename(_OLD, DATA)
    except OSError:
        import shutil; shutil.copytree(_OLD, DATA)
PROJ = os.path.join(DATA, "projects")
os.makedirs(PROJ, exist_ok=True)
if sys.stdout is None or sys.stderr is None:              # pythonw.exe (no console): messages go to Documents\StabiXGen\stabixgen.log
    _lg = open(os.path.join(DATA, "stabixgen.log"), "a", encoding="utf-8", buffering=1); sys.stdout = sys.stdout or _lg; sys.stderr = sys.stderr or _lg
VERSION = open(os.path.join(ROOT, "VERSION")).read().strip() if os.path.exists(os.path.join(ROOT, "VERSION")) else "dev"
JOBS = {}                     # project id -> job dict (one job at a time per project)
LOCK = threading.Lock()


# ---------------------------------------------------------------- projects
def pdir(pid):
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", pid or ""): raise KeyError(pid)
    d = os.path.join(PROJ, pid)
    if not os.path.isdir(d): raise KeyError(pid)
    return d

def meta(pid):
    f = os.path.join(PROJ, pid, "rcdesign.json")
    return json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {"name": pid}

def save_meta(pid, m):
    json.dump(m, open(os.path.join(PROJ, pid, "rcdesign.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def needs_review(d):
    """the drawing was read but its 2D plan review has not been confirmed yet (the model page opens the review first)"""
    try:
        pj = json.load(open(os.path.join(d, "project.json"), encoding="utf-8"))
        if not pj.get("plan_review"): return False
        ed = json.load(open(os.path.join(d, "edits.json"), encoding="utf-8")) if os.path.exists(os.path.join(d, "edits.json")) else {}
        return not (ed.get("par") or {}).get("plan_ok")
    except Exception: return False

def projects():
    out = []
    for pid in sorted(os.listdir(PROJ)):
        d = os.path.join(PROJ, pid)
        if not os.path.isdir(d): continue
        m = meta(pid); html = os.path.join(d, "out", "Structural_Model_3D.html")
        st = db_get(pid, "runs/status") or {}
        out.append(dict(id=pid, name=m.get("name", pid), example=bool(m.get("example")), created=m.get("created"), src=m.get("src", []), has_model=os.path.exists(html), review=needs_review(d),
                        updated=time.strftime("%d/%m/%Y %H:%M", time.localtime(os.path.getmtime(html))) if os.path.exists(html) else "",
                        job=job_public(pid), status=st))
    return sorted(out, key=lambda p: p.get("created") or "", reverse=True)

def new_id(name):
    base = re.sub(r"[^A-Za-z0-9_\-]+", "_", name).strip("_")[:30] or "P"
    return "%s_%s" % (time.strftime("%Y%m%d_%H%M%S"), base)

EXAMPLES = os.path.join(ROOT, "examples")                 # computed example projects shipped with the program (build/make_example.sh)
def examples(): return sorted(n for n in os.listdir(EXAMPLES) if os.path.isfile(os.path.join(EXAMPLES, n, "project.json"))) if os.path.isdir(EXAMPLES) else []

def add_example(name):
    """copy a shipped example (inputs + computed outputs) into the projects folder → opens at once, no run needed"""
    src = os.path.join(EXAMPLES, name)
    if name not in examples(): raise KeyError(name)
    pid = new_id("example_" + name); d = os.path.join(PROJ, pid); shutil.copytree(src, d)
    m = meta(pid); m["created"] = time.strftime("%Y-%m-%d %H:%M:%S"); save_meta(pid, m)
    return pid

def seed_examples():
    """first launch (no projects yet): add the examples once ; a marker keeps a deleted example from coming back"""
    mk = os.path.join(DATA, ".examples_added")
    if os.path.exists(mk) or any(os.path.isdir(os.path.join(PROJ, n)) for n in os.listdir(PROJ)): return
    for n in examples():
        try: add_example(n)
        except Exception: traceback.print_exc()
    open(mk, "w").write(VERSION)


# ---------------------------------------------------------------- tiny page database (JSON files)
def db_file(pid, path):
    if not re.fullmatch(r"[A-Za-z0-9_\-/]+", path) or ".." in path: raise KeyError(path)
    return os.path.join(PROJ, pid, ".db", path.replace("/", "__") + ".json")

def db_get(pid, path):
    f = db_file(pid, path)
    try: return json.load(open(f, encoding="utf-8"))
    except Exception: return None

def db_set(pid, path, data, merge=False):
    f = db_file(pid, path); os.makedirs(os.path.dirname(f), exist_ok=True)
    if merge: data = dict(db_get(pid, path) or {}, **data)
    tmp = f + ".tmp"; json.dump(data, open(tmp, "w", encoding="utf-8"), ensure_ascii=False); os.replace(tmp, f)
    return data


# ---------------------------------------------------------------- jobs (import / run) — core/pipeline.py in its own process
def job_public(pid):
    j = JOBS.get(pid)
    return {k: j.get(k) for k in ("kind", "state", "pct", "step", "error", "notes", "started", "ended")} if j else None

def _status(pid, **kw):
    j = JOBS[pid]; j.update(kw)
    db_set(pid, "runs/status", dict(state={"running": "running", "done": "done", "error": "error"}[j["state"]], pct=j["pct"], step=j["step"],
                                    note=j.get("note", ""), at=time.strftime("%d/%m/%Y %H:%M"), build=j.get("build", "")))

def _pipe(pid, args, p0, p1, cwd):
    """run core/pipeline.py args ; '@@ pct text' lines move the bar between p0 and p1"""
    env = dict(os.environ, RC_PROJ_DIR=os.path.join(PROJ, pid), RC_FILE_URL="files/", PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    flags = 0x08000000 if os.name == "nt" else 0                  # CREATE_NO_WINDOW
    pr = subprocess.Popen(rcenv.py(os.path.join(CORE, "pipeline.py"), *args), cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, encoding="utf-8", errors="replace", creationflags=flags)
    JOBS[pid]["proc"] = pr; log = []
    for line in pr.stdout:
        log.append(line)
        m = re.match(r"@@ (\d+) (.*)", line)
        if m: _status(pid, pct=int(p0 + (p1 - p0) * int(m.group(1)) / 100), step=m.group(2).strip())
        elif line.startswith("note:"): JOBS[pid].setdefault("notes", []).append(line[5:].strip())
    err = pr.stderr.read(); pr.wait()
    open(os.path.join(PROJ, pid, "rcdesign_log.txt"), "a", encoding="utf-8").write("".join(log) + err)
    if pr.returncode != 0: raise RuntimeError((err or "".join(log))[-2500:])

def start_job(pid, kind, fn):
    with LOCK:
        j = JOBS.get(pid)
        if j and j["state"] == "running": raise RuntimeError("โครงการนี้กำลังคำนวณอยู่")
        JOBS[pid] = dict(kind=kind, state="running", pct=1, step="เริ่ม", started=time.strftime("%H:%M:%S"), notes=[])
    _status(pid)
    def go():
        try:
            fn(); b = open(os.path.join(PROJ, pid, "out", "build_id.txt")).read().strip() if os.path.exists(os.path.join(PROJ, pid, "out", "build_id.txt")) else ""
            _status(pid, state="done", pct=100, step="เสร็จ — โหลดหน้าใหม่เพื่อดูผล", build=b, ended=time.strftime("%H:%M:%S"), note="; ".join(JOBS[pid].get("notes") or []))
        except Exception as e:
            _status(pid, state="error", step="ไม่สำเร็จ", error=str(e), note=str(e)[-600:], ended=time.strftime("%H:%M:%S"))
    threading.Thread(target=go, daemon=True).start()

def job_import(pid, files, opt):
    d = os.path.join(PROJ, pid); wd = os.path.join(d, "work"); os.makedirs(wd, exist_ok=True)
    src = files[0]; mode = opt.get("mode") or "auto"; ext = src.lower().rsplit(".", 1)[-1]
    if mode == "arch": _pipe(pid, ["arch", src, wd, opt.get("scale") or 100, opt.get("page") or "auto"], 2, 45, wd)
    elif ext == "pdf": _pipe(pid, ["import", src, wd, opt.get("scale") or 100, opt.get("page") or 1], 2, 45, wd)
    elif mode == "single": _pipe(pid, ["import", src, wd, "auto"], 2, 45, wd)
    else: _pipe(pid, ["levels", src, wd], 2, 45, wd)
    if not os.path.exists(os.path.join(wd, "project.json")): raise RuntimeError("อ่านแบบไม่สำเร็จ — ไม่ได้ project.json (ดู rcdesign_log.txt)")
    shutil.copy(os.path.join(wd, "project.json"), os.path.join(d, "project.json"))
    json.dump({}, open(os.path.join(d, "edits.json"), "w"))
    _pipe(pid, ["full" if opt.get("full") else "fast", d], 45, 100, d)

def job_run(pid, mode):
    d = os.path.join(PROJ, pid); lt = db_get(pid, "runs/latest") or {}
    if lt.get("payload"):
        new = json.loads(lt["payload"]).get("edits") or {}
        nf = os.path.join(d, ".db", "edits_new.json"); json.dump(new, open(nf, "w", encoding="utf-8"), ensure_ascii=False)
        ef = os.path.join(d, "edits.json")
        if not os.path.exists(ef): json.dump({}, open(ef, "w"))
        shutil.copy(ef, os.path.join(d, ".db", "edits_before_%s.json" % time.strftime("%Y%m%d_%H%M%S")))
        r = subprocess.run(rcenv.py(os.path.join(CORE, "merge_edits.py"), ef, nf), capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0: raise RuntimeError("รวมการแก้ไขไม่สำเร็จ: " + r.stderr[-800:])
        db_set(pid, "runs/latest", dict(lt, merged=True))
    _pipe(pid, [mode, d], 2, 100, d)


# ---------------------------------------------------------------- the model page (skill page + offline shim, local libraries)
LIBS = {"https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js": "/lib/three.min.js",
        "https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js": "/lib/OrbitControls.js",
        "https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js": "/lib/jspdf.umd.min.js",
        "https://cdnjs.cloudflare.com/ajax/libs/jszip/3.10.1/jszip.min.js": "/lib/jszip.min.js",
        "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js": "/lib/pdf.min.js",          # PDF preview before saving (pdf.js, Apache-2.0)
        "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js": "/lib/pdf.worker.min.js"}

def model_page(pid):
    h = open(os.path.join(PROJ, pid, "out", "Structural_Model_3D.html"), encoding="utf-8").read()
    for a, b in LIBS.items(): h = h.replace(a, b)
    h = re.sub(r'<link[^>]+fonts\.(googleapis|gstatic)\.com[^>]*>', '', h)
    i = h.find("<script src=\"/lib/three.min.js\">")
    shim = '<script src="/web/shim.js"></script>\n<title>%s — StabiX Gen</title>\n<link rel="icon" href="/web/favicon.png">\n' % meta(pid).get("name", pid)
    return h[:i] + shim + h[i:] if i >= 0 else shim + h


# ---------------------------------------------------------------- HTTP
def parse_multipart(ctype, body):
    msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(b"Content-Type: " + ctype.encode() + b"\r\n\r\n" + body)
    fields, files = {}, []
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition"); fn = part.get_filename()
        if fn: files.append((os.path.basename(fn.replace("\\", "/")), part.get_payload(decode=True)))
        elif name: fields[name] = (part.get_payload(decode=True) or b"").decode("utf-8", "replace").strip()
    return fields, files

class H(BaseHTTPRequestHandler):
    server_version = "StabiXGen/" + VERSION
    def log_message(self, *a): pass

    def _send(self, code, body=b"", ctype="application/json; charset=utf-8", extra=None):
        if isinstance(body, (dict, list)): body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str): body = body.encode("utf-8")
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)

    def _file(self, path, download=None):
        if not os.path.isfile(path): return self._send(404, {"error": "not found"})
        ct = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if ct.startswith("text/") or ct in ("application/javascript", "application/json"): ct += "; charset=utf-8"
        ex = {"Content-Disposition": "attachment; filename*=UTF-8''%s" % __import__("urllib.parse").parse.quote(download)} if download else None
        self._send(200, open(path, "rb").read(), ct, ex)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def do_GET(self):
        try: self.route("GET")
        except KeyError: self._send(404, {"error": "not found"})
        except Exception as e: traceback.print_exc(); self._send(500, {"error": str(e)})
    def do_POST(self):
        try: self.route("POST")
        except KeyError: self._send(404, {"error": "not found"})
        except Exception as e: traceback.print_exc(); self._send(500, {"error": str(e)})
    def do_PUT(self): self.do_POST()
    def do_DELETE(self): self.do_POST()

    def route(self, method):
        u = urlparse(self.path); p = unquote(u.path); q = parse_qs(u.query)
        if method == "GET" and p in ("/", "/index.html"): return self._file(os.path.join(WEB, "home.html"))
        if method == "GET" and p.startswith("/lib/"): return self._file(os.path.join(WEB, "lib", os.path.basename(p)))
        if method == "GET" and p == "/favicon.ico": return self._file(os.path.join(WEB, "favicon.png"))
        if method == "GET" and p.startswith("/web/"): return self._file(os.path.join(WEB, os.path.basename(p)))
        if p == "/api/info": return self._send(200, dict(version=VERSION, data=DATA, chrome=bool(rcenv.chrome()), dwg=bool(rcenv.tool("dwg2dxf")),
                                                         ocr=bool(rcenv.tool("tesseract")), poppler=bool(rcenv.tool("pdftoppm"))))
        if p == "/api/projects" and method == "GET": return self._send(200, projects())
        if p == "/api/examples" and method == "GET": return self._send(200, examples())
        if p == "/api/examples" and method == "POST":
            n = json.loads(self._body() or b"{}").get("name") or (examples() or [""])[0]
            try: return self._send(200, {"id": add_example(n)})
            except KeyError: return self._send(404, {"error": "ไม่มีโครงการตัวอย่างนี้"})
        if p == "/api/projects" and method == "POST":
            fields, files = parse_multipart(self.headers.get("Content-Type", ""), self._body())
            if not files: return self._send(400, {"error": "ยังไม่ได้เลือกไฟล์แบบ"})
            name = fields.get("name") or os.path.splitext(files[0][0])[0]; pid = new_id(name); d = os.path.join(PROJ, pid); os.makedirs(os.path.join(d, "src"))
            paths = []
            for fn, data in files:
                fp = os.path.join(d, "src", fn); open(fp, "wb").write(data); paths.append(fp)
            save_meta(pid, dict(name=name, created=time.strftime("%Y-%m-%d %H:%M:%S"), src=[f for f, _ in files], opt=fields))
            start_job(pid, "import", lambda: job_import(pid, paths, fields))
            return self._send(200, {"id": pid})
        m = re.fullmatch(r"/api/projects/([^/]+)(/.*)?", p)
        if m:
            pid, rest = m.group(1), m.group(2) or ""; d = pdir(pid)
            if rest == "" and method == "DELETE":
                if (JOBS.get(pid) or {}).get("state") == "running": return self._send(409, {"error": "กำลังคำนวณอยู่"})
                shutil.rmtree(d); JOBS.pop(pid, None); return self._send(200, {"ok": True})
            if rest == "/rename":
                mm = meta(pid); mm["name"] = json.loads(self._body() or b"{}").get("name") or mm.get("name"); save_meta(pid, mm); return self._send(200, mm)
            if rest == "/job": return self._send(200, job_public(pid) or {})
            if rest == "/log": return self._file(os.path.join(d, "rcdesign_log.txt"))
            if rest == "/folder":
                if os.name == "nt": os.startfile(os.path.join(d, "out") if os.path.isdir(os.path.join(d, "out")) else d)
                return self._send(200, {"path": d})
            if rest == "/overlay": return self._file(os.path.join(d, "work", "levels_overlay.png") if os.path.exists(os.path.join(d, "work", "levels_overlay.png")) else os.path.join(d, "work", "overlay.png"))
        m = re.fullmatch(r"/p/([^/]+)(/.*)?", p)
        if m:
            pid, rest = m.group(1), m.group(2) or ""; d = pdir(pid)
            if rest == "": return self._send(301, b"", extra={"Location": "/p/%s/" % pid})
            if rest == "/" and method == "GET": return self._send(200, model_page(pid), "text/html; charset=utf-8")
            if rest.startswith("/files/"): n = os.path.basename(rest); return self._file(os.path.join(d, "out", n), download=n)
            if rest.startswith("/db/"):
                path = rest[4:]
                if method == "GET": return self._send(200, {"data": db_get(pid, path)})
                data = json.loads(self._body() or b"{}")
                if path == "projects/new_request": return self._send(200, {"ok": True, "note": "ใช้หน้าแรกของโปรแกรมเพื่อสร้างโครงการใหม่"})
                return self._send(200, {"data": db_set(pid, path, data, merge="merge" in q)})
            if rest == "/run" and method == "POST":
                mode = (json.loads(self._body() or b"{}").get("mode") or "full")
                start_job(pid, "run", lambda: job_run(pid, "fast" if mode == "fast" else "full"))
                return self._send(200, {"ok": True})
            if rest == "/assets" and method == "POST":
                os.makedirs(os.path.join(d, "assets"), exist_ok=True); aid = uuid.uuid4().hex; open(os.path.join(d, "assets", aid), "wb").write(self._body())
                return self._send(200, {"id": aid, "url": "/p/%s/asset/%s" % (pid, aid), "sizeBytes": int(self.headers.get("Content-Length") or 0)})
            if rest.startswith("/asset/"): return self._file(os.path.join(d, "assets", os.path.basename(rest)))
        return self._send(404, {"error": "not found"})


def free_port(pref=8765):
    for p in [pref] + list(range(8766, 8800)):
        with socket.socket() as s:
            try: s.bind(("127.0.0.1", p)); return p
            except OSError: continue
    return 0

def main():
    a = sys.argv[1:]
    port = int(a[a.index("--port") + 1]) if "--port" in a else free_port()
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    url = "http://127.0.0.1:%d/" % srv.server_address[1]
    print("StabiX Gen %s — %s  (ข้อมูล: %s)" % (VERSION, url, DATA), flush=True)
    try: seed_examples()
    except Exception: traceback.print_exc()
    th = threading.Thread(target=srv.serve_forever, daemon=True); th.start()
    if "--no-window" in a:
        try: th.join()
        except KeyboardInterrupt: pass
        return
    ed = rcenv.chrome()
    if ed:
        prof = os.path.join(DATA, ".browser")
        pr = subprocess.Popen([ed, "--app=" + url, "--user-data-dir=" + prof, "--no-first-run", "--no-default-browser-check", "--window-size=1500,950",
                               "--disable-features=Translate"])
        pr.wait()                                 # the program ends when its window is closed (jobs still running finish first)
        while any(j.get("state") == "running" for j in JOBS.values()): time.sleep(1)
    else:
        webbrowser.open(url)
        try: th.join()
        except KeyboardInterrupt: pass
    srv.shutdown()


if __name__ == "__main__":
    main()
