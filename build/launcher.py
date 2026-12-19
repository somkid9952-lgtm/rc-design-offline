# StabiXGen.exe — starts the program with the bundled Python (python\pythonw.exe app\main.py) and exits ; built with PyInstaller --onefile --noconsole
import os, sys, subprocess, ctypes
root = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
py = os.path.join(root, "python", "pythonw.exe")
main = os.path.join(root, "app", "main.py")
if not (os.path.isfile(py) and os.path.isfile(main)):
    ctypes.windll.user32.MessageBoxW(None, "ไม่พบไฟล์ของโปรแกรม (python\\pythonw.exe หรือ app\\main.py)\nแตกไฟล์ zip ทั้งโฟลเดอร์ก่อนเปิดโปรแกรม", "StabiX Gen", 0x10)
    sys.exit(1)
env = dict(os.environ, PYTHONUTF8="1", PYTHONNOUSERSITE="1")
subprocess.Popen([py, "-X", "utf8", main] + sys.argv[1:], cwd=root, env=env, creationflags=0x00000008)      # DETACHED_PROCESS
