# -*- coding: utf-8 -*-
"""Where the outside tools live — the same scripts run in the skill workspace (Linux) and in the offline Windows program (RCDesign).
  chrome()      Chrome / Edge used to print the PDF report (RC_CHROME, google-chrome, chromium, Microsoft Edge, Chrome on Windows)
  file_uri(p)   file:// address of a local path (file:///C:/… on Windows)
  py(script, *args)   command that runs one of the skill scripts with this Python (never "python3" from PATH)
  tool(name)    a command-line tool (dwg2dxf, pdftoppm, tesseract, …): PATH, then the program's own bin folders (RC_BIN)
  npm(rel)      browser library for the offline page (three.js, jsPDF, JSZip): RC_NPM, the program's lib folder, the workspace npm folder"""
import os, sys, shutil, pathlib

HERE = os.path.dirname(os.path.abspath(__file__))
WIN = os.name == "nt"
if WIN:                                       # tools started from the windowless program (pythonw.exe) open no console window
    import subprocess as _sp
    _Popen_init = _sp.Popen.__init__
    def _no_window(self, *a, **k):
        if not k.get("creationflags"): k["creationflags"] = 0x08000000      # CREATE_NO_WINDOW
        _Popen_init(self, *a, **k)
    _sp.Popen.__init__ = _no_window


def file_uri(p):
    return pathlib.Path(os.path.abspath(p)).as_uri()


def py(script, *args):
    s = script if os.path.isabs(script) else os.path.join(HERE, script)
    return [sys.executable, s] + [str(a) for a in args]


def _bins():
    out = [p for p in (os.environ.get("RC_BIN") or "").split(os.pathsep) if p]
    root = os.path.dirname(HERE)                                   # RCDesign/core → RCDesign/bin/…
    for d in ("bin", "bin/libredwg", "bin/poppler", "bin/tesseract"):
        q = os.path.join(root, d)
        if os.path.isdir(q): out.append(q)
    out.append("/home/claude/build/inst/bin")
    return out


def tool(name):
    if name in (os.environ.get("RC_NO_TOOLS") or "").split(","): return None        # tests: behave as on a computer without the tool
    w = shutil.which(name)
    if w: return w
    for d in _bins():
        for n in (name, name + ".exe"):
            q = os.path.join(d, n)
            if os.path.isfile(q): return q
    return None


def chrome():
    e = os.environ.get("RC_CHROME")
    if e and os.path.isfile(e): return e
    for n in ("google-chrome", "chromium", "chromium-browser", "msedge", "chrome"):
        w = shutil.which(n)
        if w: return w
    if WIN:
        for base in (os.environ.get("PROGRAMFILES(X86)"), os.environ.get("PROGRAMFILES"), os.environ.get("LOCALAPPDATA")):
            if not base: continue
            for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
                q = os.path.join(base, rel)
                if os.path.isfile(q): return q
    for q in ("/usr/bin/google-chrome", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
        if os.path.isfile(q): return q
    return None


def npm(rel):
    for base in (os.environ.get("RC_NPM"), os.path.join(os.path.dirname(HERE), "app", "web", "lib"), "/home/claude/npmthree/node_modules"):
        if not base: continue
        for q in (os.path.join(base, rel), os.path.join(base, os.path.basename(rel))):
            if os.path.isfile(q): return q
    return None
