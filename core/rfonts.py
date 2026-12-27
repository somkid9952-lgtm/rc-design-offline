"""Report fonts: Arial look (Liberation Sans = Arial metrics) for Latin/numbers + Noto Sans Thai for Thai.
Files ship in ./fonts ; registered with matplotlib and with fontconfig (~/.fonts) so Chrome uses them in the PDF.
Arial itself is used first wherever it is installed."""
import os, shutil, subprocess, glob
HERE = os.path.dirname(os.path.abspath(__file__)); FDIR = os.path.join(HERE, "fonts")
MPL = ["Arial", "Liberation Sans", "Noto Sans Thai"]
CSS = "Arial, 'Liberation Sans', 'Noto Sans Thai', sans-serif"
MONO = "'Courier New', 'Liberation Mono', 'DejaVu Sans Mono', 'Noto Sans Thai', monospace"      # report font option "mono" (text-report look)
TH_FILE = os.path.join(FDIR, "NotoSansThai-Regular.ttf")
def _setup():
    files = sorted(glob.glob(os.path.join(FDIR, "*.ttf")))
    try:
        from matplotlib import font_manager as fm
        for f in files: fm.fontManager.addfont(f)
    except Exception: pass
    dst = os.path.expanduser("~/.fonts"); new = False
    try:
        os.makedirs(dst, exist_ok=True)
        for f in files:
            t = os.path.join(dst, os.path.basename(f))
            if not os.path.exists(t): shutil.copy(f, t); new = True
        if new and shutil.which("fc-cache"): subprocess.run(["fc-cache", "-f", dst], capture_output=True, timeout=60)
    except Exception: pass
_setup()
try:                                                   # matplotlib warns on every text if a listed family is missing
    from matplotlib import font_manager as _fm
    if not any(f_.name == "Arial" for f_ in _fm.fontManager.ttflist): MPL = MPL[1:]
except Exception: pass
def mpl():
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = MPL


def face_css():
    """@font-face rules for the fonts in ./fonts (file:// addresses) so Chrome / Edge print the report with them on any computer"""
    import pathlib
    out = []
    for f in sorted(glob.glob(os.path.join(FDIR, "*.ttf"))):
        b = os.path.basename(f); fam = "Noto Sans Thai" if b.startswith("NotoSansThai") else "DejaVu Sans Mono" if b.startswith("DejaVuSansMono") else "Liberation Sans"
        out.append("@font-face{font-family:'%s';src:url('%s');font-weight:%s;}" % (fam, pathlib.Path(f).as_uri(), "bold" if "Bold" in b else "normal"))
    return "".join(out)
