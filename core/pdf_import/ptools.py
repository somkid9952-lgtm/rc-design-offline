# -*- coding: utf-8 -*-
"""PDF text / page images / OCR for the import scripts: Poppler (pdftotext, pdftoppm, pdfinfo) and Tesseract when the computer has them,
PyMuPDF otherwise (text without -layout spacing) ; no Tesseract → OCR returns "" (the vector text is still read)."""
import os, sys, subprocess
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rcenv


def text(pdf, page=None, layout=True):
    t = rcenv.tool("pdftotext")
    if t:
        a = [t] + (["-f", str(page), "-l", str(page)] if page else []) + (["-layout"] if layout else []) + [pdf, "-"]
        return subprocess.run(a, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    import pymupdf
    d = pymupdf.open(pdf); P = [d[page - 1]] if page else list(d)
    return "\n".join(q.get_text() for q in P)


def npages(pdf):
    import pymupdf
    return len(pymupdf.open(pdf))


def png(pdf, page, dpi, folder, prefix):
    """page image (pdftoppm -r dpi -png) → its path"""
    t = rcenv.tool("pdftoppm")
    before = set(os.listdir(folder))
    if t: subprocess.run([t, "-r", str(dpi), "-png", "-f", str(page), "-l", str(page), pdf, os.path.join(folder, prefix)], check=True)
    else:
        import pymupdf
        d = pymupdf.open(pdf); d[page - 1].get_pixmap(dpi=dpi).save(os.path.join(folder, "%s-%s.png" % (prefix, str(page).zfill(len(str(len(d)))))))
    return os.path.join(folder, sorted(f for f in set(os.listdir(folder)) - before if f.startswith(prefix) and f.endswith(".png"))[0])


def ocr(img, *args):
    t = rcenv.tool("tesseract")
    if not t: return ""
    return subprocess.run([t, img, "-"] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
