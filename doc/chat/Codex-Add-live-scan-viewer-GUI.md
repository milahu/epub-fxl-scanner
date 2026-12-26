# Add live scan viewer GUI

> modify the python script bin/040-scan-pages.py
>
> implement this TODO-comment at line 13:
> ```graphql
> # TODO add a GUI, based on qt (pyside6)
> # where the user can monitor the scanning process in real time
> # to see scanner artifacts as soon as possible
> # so the user can abort the scan, clean the scanner, and scan again.
> # very similar to bin/view-pages.py, this GUI should render spreads of pages
> # even pages on the left, odd pages on the right.
> # with every new finished scan image, the view should update
> # to show the last scanned spread of pages (left + right page).
> # the user can stop the scanner by hitting the "escape" key
> # (probably we can abort the scan by )
> # the user can seek back to older spreads with mouse-scroll-up or arrow-left.
> # the user can return to the "live progress view" by hitting the space bar.
> # when the last page has been scanned,
> # the viewer should show that last page (an even page) on the left half,
> # and the right half should be empty.
> # like bin/view-pages.py, when the system color theme is dark,
> # then the viewer should invert the colors of the images
> # (and maybe rotate the hue by 180 degrees if that is cheap enough).
> # the GUI app should als try to detect scanner artifacts "live" (while scanning)
> # and if it finds scanner artifacts, it should mark them with a big red arrow
> # outside of the scanned image pointing at the X position of the scanner artifact
> # (the scanner artifacts are always vertical lines, parallel to the scanner feed direction,
> # but the viewer all should show the images (possibly rotated) in "human reading direction"
> # so if an image was rotated by 90 or 270 degrees,
> # then the big red arrow shows the Y position of the scanner artifact in the rotate dimage
> ```

<details><summary>6 previous messages</summary>

> I’ll check how the scanner saves each page and how `view-pages.py` handles spreads, rotation, and dark mode, then wire those pieces into the live viewer.
>
> <details><summary>Ran 5 commands</summary>
>
> - Ran `wc -l bin/{040-scan-pages,view-pages}.py; cat bin/040-scan-pages.py; ls bin; git status --short`
> - Ran `sed -n '187,230p' bin/040*py; rg -n 'rotation|invert|colorScheme' bin/view-pages.py | head -35; rg 'SCAN_ROTATIONS|scan_rotation' src; head -70 bin/042*py; ls tests | head; python3 -c 'import PySide6,numpy,PIL'`
> - Ran `sed -n '65,113p;1169,1188p' bin/view-pages.py; sed -n '93,165p' bin/042*py; ls -a | grep -E 'venv|nix'; which python3; find /nix/store -path '*/PySide6/__init__.py' 2>/dev/null | head`
> - Ran `cat shell.nix | head -90; ls -d /nix/store/*pyside6* | head; rg -A6 '^SCAN_ROTATIONS' src/*/shared.py; sed -n '230,245p' bin/040*py`
> - Ran `for p in /nix/store/*-python3*-env/bin/python3; do d=${p%/bin/python3}; if test -d "$d"/lib/python*/site-packages/PySide6 && test -d "$d"/lib/python*/site-packages/numpy; then echo $p; fi; done | head; head -30 src/epub_fxl_scanner/shared.py`
>
> </details>
>
> I found the rotation settings shared by both scripts. I’ll use them for the previews and arrow positions, and run image analysis in the background so Escape stays responsive. I’ll also keep a `--no-gui` option for terminal use.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `for p in /nix/store/*-python3*-env/bin/python3; do d=${p%/bin/python3}; if test -d "$d"/lib/python*/site-packages/PySide6 && test -d "$d"/lib/python*/site-packages/tqdm; then echo $p; fi; done; ls src/epub_fxl_scanner`
> - Ran `python3 - <<'PY'
> p='bin/040-scan-pages.py'
> s=open(p).read()
> s=s[:s.index('# TODO add a GUI')]+s[s.index('import os'):]
> s=s.replace('    args = parser.parse_args()', '''    parser.add_argument("--no-gui", action="store_true", help="scan without the live viewer")
>     args = parser.parse_args()''')
> s=s.replace('    first_page = args.first_page','''    viewer = None
>     if not args.no_gui and (
>         os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY")
>         or os.getenv("QT_QPA_PLATFORM") or sys.platform != "linux"
>     ):
>         from epub_fxl_scanner.scan_viewer import ScanViewer
>         from PySide6.QtWidgets import QApplication
>
>         app = QApplication(sys.argv[:1])
>         viewer = ScanViewer(config.rotate_odd, config.rotate_even)
>
>     first_page = args.first_page''')
> a=s.index('    try:\n        with (\n            tqdm')
> b=s.index('        if not args.continue_scan:',a)
> s=s[:a]+'''    def read_progress(proc):
>         nonlocal next_page
>         with tqdm(**tqdm_kwargs) as progress:
>             for line in proc.stdout:
>                 message = line.rstrip("\\n")
>                 if message == batch_pattern % next_page:
>                     progress.update()
>                     next_page += 1
>                 elif not SCANIMAGE_STATUS.fullmatch(message):
>                     progress.write(message, file=sys.stderr)
>         return proc.wait()
>
>     try:
>         with subprocess.Popen(cmd, **popen_kwargs) as proc:
>             if viewer is None:
>                 returncode = read_progress(proc)
>             else:
>                 returncode = viewer.monitor(proc, read_progress, existing_scans, batch_pattern, first_page)
> '''+s[b:]
> s=s.replace('\n\nif __name__', '''
>     if viewer is not None and viewer.isVisible():
>         app.exec()
>
>
> if __name__''')
> open(p,'w').write(s)
> PY
> cat > src/epub_fxl_scanner/scan_viewer.py <<'PY'
> """Live duplex scan previews. Only the GUI thread touches widgets."""
>
> from concurrent.futures import ThreadPoolExecutor
> from pathlib import Path
> import signal
> import sys
>
> import numpy as np
> from PySide6.QtCore import QEventLoop, QPoint, QRect, Qt, QTimer, Signal
> from PySide6.QtGui import QImage, QPainter, QPolygon, QTransform
> from PySide6.QtWidgets import QApplication, QWidget
>
>
> def streaks(gray):
>     # Sample rows, retaining full horizontal resolution for single-pixel dirt.
>     # Require consistent contrast on both sides to reject text and page edges.
>     rows = gray[::max(1, len(gray) // 512)].astype(np.int16)
>     center = rows[:, 5:-5]
>     left = center - rows[:, :-10]
>     right = center - rows[:, 10:]
>     dark = (left <= -8) & (right <= -8)
>     light = (left >= 8) & (right >= 8)
>     hits = np.maximum(dark.mean(axis=0), light.mean(axis=0)) >= 0.55
>     edges = np.flatnonzero(np.diff(np.r_[False, hits, False]))
>     return [(5 + (a + b) / 2) / gray.shape[1]
>             for a, b in edges.reshape(-1, 2) if b - a <= 8]
>
>
> def preview(path, angle):
>     image = QImage(str(path))
>     if image.isNull():
>         raise ValueError(f"Cannot read {path}")
>     gray = image.convertToFormat(QImage.Format.Format_Grayscale8)
>     pixels = np.frombuffer(gray.constBits(), dtype=np.uint8).reshape(
>         gray.height(), gray.bytesPerLine()
>     )
>     marks = streaks(pixels[:, :gray.width()])
>     if angle in (180, 270):
>         marks = [1 - x for x in marks]
>     if max(image.width(), image.height()) > 1800:
>         image = image.scaled(1800, 1800, Qt.KeepAspectRatio, Qt.SmoothTransformation)
>     return image.transformed(QTransform().rotate(angle)), marks
>
>
> class ScanViewer(QWidget):
>     loaded = Signal(int, object)
>
>     def __init__(self, odd, even):
>         super().__init__()
>         self.angles = (even, odd)
>         self.paths = {}
>         self.cache = {}
>         self.pending = set()
>         self.pool = ThreadPoolExecutor(max_workers=2)
>         self.loaded.connect(self.receive)
>         self.live = True
>         self.left = None
>         self.proc = None
>         self.status = "Scanning"
>         self.resize(1100, 800)
>         QApplication.styleHints().colorSchemeChanged.connect(self.update)
>
>     def monitor(self, proc, read_progress, existing, pattern, first):
>         self.proc = proc
>         self.paths = {int(p.stem): p for p in existing}
>         self.showMaximized()
>         self.refresh()
>         loop = QEventLoop()
>         timer = QTimer(self)
>         reader = self.pool.submit(read_progress, proc)
>
>         def poll():
>             nonlocal first
>             # scanimage writes a .part file and renames it on completion.
>             # Its --batch-print output can be block buffered in a pipe.
>             done = reader.done()
>             while (path := Path(pattern % first)).is_file():
>                 self.paths[first] = path
>                 self.request(first)
>                 first += 1
>                 self.refresh()
>             if done:
>                 loop.quit()
>
>         timer.timeout.connect(poll)
>         timer.start(100)
>         try:
>             loop.exec()
>         finally:
>             timer.stop()
>             self.stop()
>             self.proc = None
>         code = reader.result()
>         if self.status == "Stopping":
>             self.status = "Stopped"
>         else:
>             self.status = "Finished" if not code else f"Scan failed ({code})"
>         self.refresh()
>         return code
>
>     def stop(self):
>         if self.proc and self.proc.poll() is None and self.status != "Stopping":
>             self.status = "Stopping"
>             self.proc.send_signal(signal.SIGINT)
>             QTimer.singleShot(3000, self.proc.kill)
>             self.refresh()
>
>     def closeEvent(self, event):
>         self.stop()
>         self.pool.shutdown(wait=False, cancel_futures=True)
>         event.accept()
>
>     def request(self, page):
>         if page in self.paths and page not in self.pending and page not in self.cache:
>             self.pending.add(page)
>             task = self.pool.submit(preview, self.paths[page], self.angles[page % 2])
>             task.add_done_callback(lambda future: self.loaded.emit(page, future))
>
>     def receive(self, page, future):
>         self.pending.remove(page)
>         try:
>             self.cache[page] = future.result()
>         except Exception as error:
>             print(error, file=sys.stderr)
>             self.cache[page] = (QImage(), [])
>         # Keep the current spread and a few recent previews.
>         while len(self.cache) > 8:
>             del self.cache[next(p for p in self.cache if p not in (self.left, self.left + 1))]
>         self.update()
>
>     def refresh(self):
>         if self.live and self.paths:
>             self.left = max(self.paths) & ~1
>         if self.left is not None:
>             self.request(self.left)
>             self.request(self.left + 1)
>         self.update()
>
>     def seek(self, step):
>         spreads = sorted({p & ~1 for p in self.paths})
>         if spreads:
>             index = spreads.index(self.left) + step
>             if 0 <= index < len(spreads):
>                 self.live = False
>                 self.left = spreads[index]
>                 self.refresh()
>
>     def wheelEvent(self, event):
>         delta = event.angleDelta().y()
>         if delta:
>             self.seek(-1 if delta > 0 else 1)
>
>     def keyPressEvent(self, event):
>         key = event.key()
>         if key == Qt.Key_Escape:
>             if self.proc is None:
>                 self.close()
>             else:
>                 self.stop()
>         elif key == Qt.Key_Space:
>             self.live = True
>             self.refresh()
>         elif key in (Qt.Key_Left, Qt.Key_Right):
>             self.seek(-1 if key == Qt.Key_Left else 1)
>         else:
>             super().keyPressEvent(event)
>
>     def paintEvent(self, event):
>         painter = QPainter(self)
>         painter.setRenderHint(QPainter.SmoothPixmapTransform)
>         scheme = QApplication.styleHints().colorScheme()
>         dark = scheme == Qt.ColorScheme.Dark or (
>             scheme == Qt.ColorScheme.Unknown and self.palette().window().color().lightness() < 128
>         )
>         mode = "Live" if self.live else "Review"
>         self.setWindowTitle(f"{self.status} — {len(self.paths)} pages — {mode}")
>         painter.drawText(0, 0, self.width(), 28, Qt.AlignCenter,
>                          f"{self.status}   ·   {mode}   ·   ← → Review    Space Live    Esc Stop / close")
>         half = self.width() // 2
>         if self.left is None or half <= 80 or self.height() <= 140:
>             return
>         for side in range(2):
>             page = self.left + side
>             if page not in self.paths:
>                 continue
>             painter.save()
>             painter.translate(side * half, 0)
>             image, marks = self.cache.get(page, (None, []))
>             label = str(page)
>             if image is None:
>                 label += "   Loading…"
>             elif image.isNull():
>                 label += "   Preview unavailable"
>             else:
>                 size = image.size().scaled(half - 80, self.height() - 140, Qt.KeepAspectRatio)
>                 rect = QRect(QPoint(), size)
>                 rect.moveCenter(QPoint(half // 2, self.height() // 2))
>                 if dark:
>                     image = image.copy()
>                     image.invertPixels()
>                 painter.drawImage(rect, image)
>                 for pos in marks:
>                     painter.save()
>                     if self.angles[side] in (90, 270):
>                         painter.translate(rect.left(), rect.top() + round(pos * rect.height()))
>                         painter.rotate(-90)
>                     else:
>                         painter.translate(rect.left() + round(pos * rect.width()), rect.top())
>                     painter.setPen(Qt.NoPen)
>                     painter.setBrush(Qt.red)
>                     painter.drawPolygon(QPolygon([QPoint(x, y) for x, y in (
>                         (0, -1), (-13, -19), (-5, -19), (-5, -36),
>                         (5, -36), (5, -19), (13, -19)
>                     )]))
>                     painter.restore()
>             painter.drawText(0, self.height() - 28, half, 28, Qt.AlignCenter, label)
>             painter.restore()
> PY
> git diff --stat`
> - Ran `QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 -c 'from epub_fxl_scanner.scan_viewer import *; app=QApplication([]); v=ScanViewer(90,270); print(v)' ; git status --short src; git diff bin/040*py | head -90`
>
> </details>
>
> The viewer now watches for completed scan files, so it can update even when `scanimage` buffers its terminal output. I’ll test it offscreen with simulated scans, including a rotated streak, the final even page, and cancellation.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `python3 - <<'PY'
> p='src/epub_fxl_scanner/scan_viewer.py'
> s=open(p).read().replace('        self.live = True\n        self.left','        self.closing = False\n        self.live = True\n        self.left').replace('        return code','        if self.closing:\n            self.close()\n        return code').replace('        self.stop()\n        self.pool.shutdown','        if self.proc is not None:\n            self.closing = True\n            self.stop()\n            event.ignore()\n            return\n        self.pool.shutdown').replace('lambda future: self.loaded.emit(page, future)','lambda future: self.loaded.emit(page, future) if not future.cancelled() else None')
> open(p,'w').write(s)
> PY
> cat > /tmp/test_scan_view.py <<'PY'
> import subprocess,tempfile,time
> from epub_fxl_scanner.scan_viewer import *
> from PySide6.QtTest import QTest
> app=QApplication([])
> with tempfile.TemporaryDirectory() as d:
>     pattern=d+'/%03d.png'
>     im=QImage(200,300,QImage.Format_RGB32)
>     im.fill(Qt.white)
>     for y in range(300): im.setPixelColor(40,y,Qt.black)
>     for i in range(1,5): im.save(pattern%i)
>     v=ScanViewer(270,90)
>     v.monitor(subprocess.Popen(['sleep','0.3']),lambda proc:proc.wait(),[],pattern,1)
>     QTest.qWait(200)
>     print(v.status,v.cache.keys(),v.left)
>     assert v.left==4 and v.cache[4][1]==[.2025]
>     QTest.keyClick(v,Qt.Key_Left)
>     assert v.left==2 and v.cache[3][1]==[.7975]
>     QTest.keyClick(v,Qt.Key_Space)
>     assert v.live and v.left==4
>     shot=v.grab().toImage()
>     print(shot.size())
>     assert any(shot.pixelColor(x,y).name()=='#ff0000' for x in range(shot.width()//2) for y in range(shot.height()))
>     QTimer.singleShot(100,v.close)
>     app.exec()
>     for close in (True,False):
>         v=ScanViewer(0,180)
>         QTimer.singleShot(100,v.close if close else lambda:QTest.keyClick(v,Qt.Key_Escape))
>         assert v.monitor(subprocess.Popen(['sleep','10']),lambda p:p.wait(),[],pattern,5)==-2
>         assert v.isVisible()!=close
>         v.close()
> PY
> QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 /tmp/test_scan_view.py`
> - Ran `head -32 tests/test_process_cover.py; cat src/epub_fxl_scanner/scan_viewer.py | head -135; QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 bin/040-scan-pages.py --help | tail -7`
> - Ran `cat > tests/test_scan_viewer.py <<'PY'
> import os
> from pathlib import Path
> import subprocess
> import sys
> from tempfile import TemporaryDirectory
> import unittest
>
> os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
> sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
>
> import numpy as np
> from PySide6.QtCore import Qt, QTimer
> from PySide6.QtGui import QImage
> from PySide6.QtTest import QTest
> from PySide6.QtWidgets import QApplication
>
> from epub_fxl_scanner.scan_viewer import ScanViewer, preview, streaks
>
>
> class ScanViewerTest(unittest.TestCase):
>     @classmethod
>     def setUpClass(cls):
>         cls.app = QApplication.instance() or QApplication([])
>
>     def test_streak_position(self):
>         gray = np.full((300, 200), 180, np.uint8)
>         gray[:50, 90] = 0
>         gray[:, 40] = 150
>         gray[:, 120:122] = 210
>         self.assertEqual(streaks(gray), [0.2025, 0.605])
>         with TemporaryDirectory() as directory:
>             path = Path(directory) / "page.png"
>             image = QImage(gray.data, 200, 300, 200, QImage.Format_Grayscale8)
>             self.assertTrue(image.save(str(path)))
>             for angle in (0, 90, 180, 270):
>                 rotated, marks = preview(path, angle)
>                 self.assertEqual(rotated.width(), 300 if angle % 180 else 200)
>                 self.assertAlmostEqual(marks[0], 0.7975 if angle >= 180 else 0.2025)
>
>     def test_resume_review_and_stop(self):
>         viewer = ScanViewer(270, 90)
>         self.addCleanup(viewer.close)
>         with TemporaryDirectory() as directory:
>             pattern = directory + "/%03d.png"
>             image = QImage(100, 150, QImage.Format_RGB32)
>             image.fill(Qt.white)
>             for page in range(1, 5):
>                 self.assertTrue(image.save(pattern % page))
>             existing = [Path(pattern % page) for page in range(1, 4)]
>             with subprocess.Popen(["sleep", "5"]) as proc:
>                 QTimer.singleShot(150, lambda: QTest.keyClick(viewer, Qt.Key_Escape))
>                 code = viewer.monitor(proc, lambda p: p.wait(), existing, pattern, 4)
>             self.assertNotEqual(code, 0)
>             self.assertEqual(viewer.left, 4)
>             self.assertNotIn(5, viewer.paths)
>             QTest.keyClick(viewer, Qt.Key_Left)
>             self.assertEqual(viewer.left, 2)
>             viewer.refresh()
>             self.assertEqual(viewer.left, 2)
>             QTest.keyClick(viewer, Qt.Key_Space)
>             self.assertEqual(viewer.left, 4)
>             self.assertTrue(viewer.live)
> PY
> QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 -m unittest discover -s tests -p test_scan_viewer.py; git diff --check -- bin/040-scan-pages.py`
>
> </details>
</details>

Implemented the live PySide6 scan viewer in `bin/040-scan-pages.py`.

- Automatically displays the latest spread, with even pages on the left and odd pages on the right.
- Applies reading-direction rotation and dark-mode inversion.
- Detects likely scanner streaks and marks them with red arrows outside the image.
- Keeps the final even page visible with an empty right half.

| Control | Action |
|---|---|
| Escape | Stop scanning |
| ← / Scroll up | Review earlier spreads |
| → / Scroll down | Review later spreads |
| Space | Return to live progress |

Use `--no-gui` for terminal-only scanning.

Offscreen tests passed, including rotation, streak detection, navigation, and cancellation. Physical scanner cancellation and detection accuracy on real scans remain unverified.

> nice!
>
> > Use `--no-gui` for terminal-only scanning.
>
> it should be the opposite: the old "terminal-only mode" should be default, an the new "gui mode" should be enabled with the "--gui" flag
>
> i also want the same zoom-and-pan features as in bin/view-pages.py. maybe it makes sense to refactor bin/view-pages.py, so both viewers can share some code? (and maybe in the future we want to build more custom image viewers)
>
> the hotkey "q" should quit the scanning process
>
> the hotkey "f" should toggle fullscreen. the app should start in fullscreen mode

<details><summary>6 previous messages</summary>

> I’ll switch the CLI default back to terminal-only scanning and check how `view-pages.py` handles zoom and pan so both viewers can share the same controls.
>
> <details><summary>Explored a search, a list, ran 3 commands</summary>
>
> - Ran `rg -n 'zoom|pan_|mouse|wheelEvent|FullScreen|Key_F' bin/view-pages.py; rg -n 'gui|viewer' bin/040*py; wc -l src/*/scan_viewer.py; git status --short bin/view-pages.py`
>
> - Ran `sed -n '30,65p;345,410p;465,617p;803,897p;2175,2250p' bin/view-pages.py; tail -98 src/*/scan_viewer.py`
>
> <details><summary>Explored a search, a list</summary>
>
> - Searched for `QPointF|def fit_pages|_base_origin|canvas.pan|canvas.zoom` in `view-pages.py`
> - Listed files in `config.toml`
>
> </details>
>
> - Ran `sed -n '1809,1824p;645,677p' bin/view-pages.py; head -25 bin/view-pages.py; tail -30 bin/view-pages.py`
>
> </details>
>
> I’ll extract the zoom and drag controls into a shared Qt widget. I’ll also keep full-resolution scans available for zooming so you can inspect fine streaks. `Q` will stop the scan and close the viewer, while Escape will stop the scan and leave the pages open for review.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `cat > src/epub_fxl_scanner/zoom_canvas.py <<'PY'
> """Mouse and keyboard controls for centered Qt image canvases."""
>
> from PySide6.QtCore import QPointF, Qt
> from PySide6.QtWidgets import QWidget
>
>
> class ZoomCanvas(QWidget):
>     def __init__(self, parent=None):
>         super().__init__(parent)
>         self.zoom = 1.0
>         self.pan = QPointF()
>         self.dragging = False
>         self.setMouseTracking(True)
>         self.setFocusPolicy(Qt.StrongFocus)
>
>     def fit_pages(self):
>         self.zoom = 1.0
>         self.pan = QPointF()
>         self.update()
>
>     def set_zoom(self, zoom, anchor=None):
>         zoom = max(0.01, min(20.0, float(zoom)))
>         if zoom == self.zoom:
>             return
>         # Both canvases center the spread before applying the pan offset.
>         # Keep the image point under the cursor fixed as the scale changes.
>         center = QPointF(self.width() / 2, self.height() / 2)
>         offset = anchor - center if anchor is not None else QPointF()
>         self.pan = offset + (self.pan - offset) * (zoom / self.zoom)
>         self.zoom = zoom
>         self.update()
>
>     def zoom_in(self, anchor=None):
>         self.set_zoom(self.zoom * 1.2, anchor)
>
>     def zoom_out(self, anchor=None):
>         self.set_zoom(self.zoom / 1.2, anchor)
>
>     def handle_zoom_key(self, event):
>         key = event.key()
>         ctrl = event.modifiers() & Qt.ControlModifier
>         if key == Qt.Key_Up or (ctrl and key in (Qt.Key_Plus, Qt.Key_Equal)):
>             self.zoom_in()
>         elif key == Qt.Key_Down or (ctrl and key in (Qt.Key_Minus, Qt.Key_Underscore)):
>             self.zoom_out()
>         else:
>             return False
>         event.accept()
>         return True
>
>     def mousePressEvent(self, event):
>         if event.button() == Qt.LeftButton:
>             self.dragging = True
>             self.drag_start = event.position()
>             self.pan_start = self.pan
>             self.setCursor(Qt.ClosedHandCursor)
>             event.accept()
>         else:
>             super().mousePressEvent(event)
>
>     def mouseMoveEvent(self, event):
>         if self.dragging:
>             self.pan = self.pan_start + (event.position() - self.drag_start)
>             self.update()
>             event.accept()
>         else:
>             super().mouseMoveEvent(event)
>
>     def mouseReleaseEvent(self, event):
>         if event.button() == Qt.LeftButton and self.dragging:
>             self.dragging = False
>             self.unsetCursor()
>             event.accept()
>         else:
>             super().mouseReleaseEvent(event)
>
>     def wheelEvent(self, event):
>         delta = event.angleDelta().y()
>         if delta:
>             if event.modifiers() & Qt.ControlModifier:
>                 zoom = self.zoom_in if delta > 0 else self.zoom_out
>                 zoom(event.position())
>             else:
>                 self.seek(-1 if delta > 0 else 1)
>         event.accept()
>
>     def mouseDoubleClickEvent(self, event):
>         if event.button() == Qt.LeftButton:
>             self.reset_view()
>             event.accept()
>         else:
>             super().mouseDoubleClickEvent(event)
>
>     def reset_view(self):
>         self.fit_pages()
>
>     def seek(self, step):
>         raise NotImplementedError
> PY
> python3 - <<'PY'
> p='bin/040-scan-pages.py'
> s=open(p).read().replace('"--no-gui", action="store_true", help="scan without the live viewer"','"--gui", action="store_true", help="show the live scan viewer"')
> s=s[:s.index('    if not args.no_gui')]+'''    if args.gui:
> '''+s[s.index('        from epub_fxl_scanner.scan_viewer'):]
> open(p,'w').write(s)
> p='bin/view-pages.py'
> s=open(p).read().replace('config = load_config()', 'from epub_fxl_scanner.zoom_canvas import ZoomCanvas\n\nconfig = load_config()',1).replace('class BookCanvas(QWidget):','class BookCanvas(ZoomCanvas):')
> def replace_span(a,b,x):
>     global s
>     start=s.index(a,s.index('class BookCanvas'))
>     s=s[:start]+x+s[s.index(b,start):]
> replace_span('        self.zoom = 1.0','    def background_color','')
> replace_span('    def set_zoom(', '    def _display_image','''    def set_zoom(self, zoom, anchor=None):
>         if self.left_image is not None or self.right_image is not None:
>             super().set_zoom(zoom, anchor)
>
> ''')
> replace_span('    def mousePressEvent','class PlaybackSettingsDialog','''    def mouseMoveEvent(self, event):
>         self.book_viewer.handle_mouse_move(event.position())
>         super().mouseMoveEvent(event)
>
>     def seek(self, step):
>         if step < 0:
>             self.book_viewer.previous_spread()
>         else:
>             self.book_viewer.next_spread()
>
>     def reset_view(self):
>         self.book_viewer.fit_pages()
>
>
> ''')
> i=s.rindex('    def keyPressEvent')
> t=s[i:].replace('        modifiers = event.modifiers()','',1)
> t=t[:t.index('        if (\n            key')]+'''        if self.canvas.handle_zoom_key(event):
>             return
>
> '''+t[t.index('        if key == Qt.Key_Left:'):]
> t=t[:t.index('        if key == Qt.Key_Up:')]+t[t.index('        if key == Qt.Key_Space:'):]
> open(p,'w').write(s[:i]+t)
> PY
> git diff --stat bin/view-pages.py; rg 'modifiers|handle_zoom_key|Key_Return' bin/view-pages.py`
> - Ran `python3 - <<'PY'
> p='src/epub_fxl_scanner/scan_viewer.py'
> s=open(p).read().replace('QPoint, QRect,','QPoint, QPointF, QRectF,').replace('from PySide6.QtWidgets import QApplication, QWidget','from PySide6.QtWidgets import QApplication\n\nfrom .zoom_canvas import ZoomCanvas').replace('class ScanViewer(QWidget):','class ScanViewer(ZoomCanvas):').replace('self.showMaximized()','self.showFullScreen()')
> s=s[:s.index('    if max(image.width()')]+s[s.index('    return image.transformed'):]
> s=s.replace('        self.pending = set()', '        self.inverted = set()\n        self.pending = set()')
> a=s.index('        # Keep the current')
> b=s.index('        self.update()',a)
> s=s[:a]+'''        # Keep full resolution for inspection. Evict older spreads first.
>         for old in list(self.cache):
>             if sum(im.sizeInBytes() for im, _ in self.cache.values()) <= 192 * 1024**2 and len(self.cache) <= 8:
>                 break
>             if old not in (self.left, self.left + 1):
>                 del self.cache[old]
>                 self.inverted.discard(old)
> '''+s[b:]
> s=s[:s.index('    def wheelEvent')]+s[s.index('    def keyPressEvent'):]
> s=s.replace('        if key == Qt.Key_Escape:', '''        if self.handle_zoom_key(event):
>             return
>         if key in (Qt.Key_Return, Qt.Key_Enter):
>             self.fit_pages()
>         elif key == Qt.Key_Q:
>             self.close()
>         elif key == Qt.Key_F:
>             if self.isFullScreen():
>                 self.showNormal()
>             else:
>                 self.showFullScreen()
>         elif key == Qt.Key_Escape:''')
> s=s.replace('Space Live    Esc Stop / close','Space Live    F Fullscreen    Esc Stop    Q Quit')
> s=s.replace('            painter.translate(side * half, 0)','            painter.setClipRect(0, 28, self.width(), self.height() - 56)')
> a=s.index('                rect = QRect(')
> b=s.index('                painter.drawImage',a)
> s=s[:a]+'''                center = QPointF(self.width() / 2, self.height() / 2)
>                 slot = QPointF((side + 0.5) * half, self.height() / 2)
>                 rect = QRectF(0, 0, size.width() * self.zoom, size.height() * self.zoom)
>                 rect.moveCenter(center + self.pan + (slot - center) * self.zoom)
>                 if dark != (page in self.inverted):
>                     image.invertPixels()
>                     self.inverted.symmetric_difference_update({page})
> '''+s[b:]
> s=s.replace('            painter.drawText(0, self.height() - 28, half, 28, Qt.AlignCenter, label)\n            painter.restore()', '            painter.restore()\n            painter.drawText(side * half, self.height() - 28, half, 28, Qt.AlignCenter, label)')
> open(p,'w').write(s)
> PY
> QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 -m unittest discover -s tests -p test_scan_viewer.py; QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 bin/view-pages.py --help | head; QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 bin/040-scan-pages.py --help | tail -3; QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 /tmp/test_scan_view.py`
> - Ran `sed -n '1970,2015p' bin/view-pages.py; git diff --check; cat tests/test_scan_viewer.py | tail -32; git status --short | grep -E 'viewer|zoom|040-scan-pages.py|view-pages.py'`
>
> </details>
>
> Both viewers now use the shared controls. The existing scan tests pass, and I’ll add checks for cursor-centered zoom, dragging, fullscreen toggling, and `Q` while a scan is running.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `sed -i 's/from PySide6.QtCore import Qt, QTimer/from PySide6.QtCore import QPoint, QPointF, Qt, QTimer/;s/from PySide6.QtGui import QImage/from PySide6.QtGui import QImage, QWheelEvent/' tests/test_scan_viewer.py
> cat >> tests/test_scan_viewer.py <<'PY'
>
>     def test_zoom_pan_and_fullscreen(self):
>         viewer = ScanViewer(0, 0)
>         self.addCleanup(viewer.close)
>         viewer.showFullScreen()
>         QTest.keyClick(viewer, Qt.Key_F)
>         self.assertFalse(viewer.isFullScreen())
>         QTest.keyClick(viewer, Qt.Key_F)
>         self.assertTrue(viewer.isFullScreen())
>         center = QPointF(viewer.width() / 2, viewer.height() / 2)
>         anchor = center + QPointF(100, 50)
>         wheel = QWheelEvent(anchor, anchor, QPoint(), QPoint(0, 120),
>                             Qt.NoButton, Qt.ControlModifier, Qt.ScrollUpdate, False)
>         QApplication.sendEvent(viewer, wheel)
>         self.assertAlmostEqual(viewer.zoom, 1.2)
>         self.assertEqual(viewer.pan, QPointF(-20, -10))
>         QTest.mousePress(viewer, Qt.LeftButton, pos=QPoint(100, 100))
>         QTest.mouseMove(viewer, QPoint(140, 130))
>         QTest.mouseRelease(viewer, Qt.LeftButton, pos=QPoint(140, 130))
>         self.assertEqual(viewer.pan, QPointF(20, 20))
>         QTest.keyClick(viewer, Qt.Key_Return)
>         self.assertEqual(viewer.pan, QPointF())
>         self.assertEqual(viewer.zoom, 1)
>         QTest.keyClick(viewer, Qt.Key_Up)
>         self.assertAlmostEqual(viewer.zoom, 1.2)
>         QTest.keyClick(viewer, Qt.Key_Minus, Qt.ControlModifier)
>         self.assertAlmostEqual(viewer.zoom, 1)
>         QTest.keyClick(viewer, Qt.Key_Down)
>         QTest.mouseDClick(viewer, Qt.LeftButton)
>         self.assertEqual(viewer.zoom, 1)
>
>     def test_quit_during_scan(self):
>         viewer = ScanViewer(0, 0)
>         self.addCleanup(viewer.close)
>         with TemporaryDirectory() as directory, subprocess.Popen(["sleep", "5"]) as proc:
>             QTimer.singleShot(100, lambda: QTest.keyClick(viewer, Qt.Key_Q))
>             code = viewer.monitor(proc, lambda p: p.wait(), [], directory + "/%03d.png", 1)
>         self.assertNotEqual(code, 0)
>         self.assertFalse(viewer.isVisible())
> PY
> sed -i '/self.assertEqual(viewer.left, 4)/!b' tests/test_scan_viewer.py
> QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 -m unittest discover -s tests -p test_scan_viewer.py
> QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 - <<'PY'
> import runpy
> from unittest.mock import Mock
> from PySide6.QtWidgets import QApplication
> from PySide6.QtGui import QImage
> from PySide6.QtCore import Qt,QPointF
> from PySide6.QtTest import QTest
> app=QApplication([])
> canvas=runpy.run_path('bin/view-pages.py')['BookCanvas'](Mock())
> canvas.resize(800,600)
> canvas.set_images(QImage(400,600,QImage.Format_RGB32),None)
> canvas.fit_pages()
> canvas.zoom_in(QPointF(500,350))
> assert canvas.pan==QPointF(-20,-10)
> canvas.grab()
> QTest.mouseDClick(canvas,Qt.LeftButton)
> canvas.book_viewer.fit_pages.assert_called_once()
> print('Book canvas passed')
> PY`
> - Ran `python3 - <<'PY'
> p='bin/view-pages.py'
> s=open(p).read().replace('        key = event.key()\n\n\n        if key in (','        key = event.key()\n\n        if key in (')
> open(p,'w').write(s)
> p='tests/test_scan_viewer.py'
> s=open(p).read().replace('            self.assertEqual(viewer.left, 4)','            self.assertTrue(viewer.isFullScreen())\n            self.assertEqual(viewer.left, 4)',1)
> open(p,'w').write(s)
> PY
> QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 -m unittest discover -s tests -p test_scan_viewer.py; git diff --check; git diff bin/040-scan-pages.py | head -32`
>
> </details>
</details>

Terminal-only scanning is the default again. Enable the viewer with `--gui`.

Both viewers now share zoom and pan code in `src/epub_fxl_scanner/zoom_canvas.py`.

| Control | Action |
|---|---|
| Ctrl + scroll | Zoom around cursor |
| ↑ / ↓ or Ctrl + ± | Zoom in/out |
| Left mouse drag | Pan |
| Double-click or Enter | Fit spread |
| ← / → or scroll | Navigate spreads |
| Space | Resume live view |
| F | Toggle fullscreen |
| Escape | Stop scanning, keep viewer open |
| Q | Stop scanning and quit |

The scan viewer starts fullscreen and retains full-resolution images for inspecting artifacts.

All four offscreen tests passed. Physical scanner cancellation remains unverified.

> nice.
>
> like in bin/view-pages.py, the hotkey "L" should toggle between lightmode and darkmode (so the user can override the system color theme)
>
> nitpick: currently, when the viewer seeks to the next spread (pair of pages), then i see a short flicker from the viewer background. ideally there should be no flicker, and the old page images should be replaced directly with the new page images

<details><summary>2 previous messages</summary>

> I’ll check how `view-pages.py` applies the theme override and how the scan viewer swaps images, then add `L` and keep the current spread visible while the next one loads.
>
> <details><summary>Explored 2 files, a search, ran 3 commands</summary>
>
> <details><summary>Explored 2 files, a search</summary>
>
> - Read `./src/epub_fxl_scanner/scan_viewer.py`
> - Searched for `dark_mode|Key_L\b|palette|_current_spread_is_loaded` in `view-pages.py`
> - Read `./tests/test_scan_viewer.py`
>
> </details>
>
> - Ran `sed -n '987,1034p;1698,1724p' bin/view-pages.py; git status --short src tests`
>
> - Ran `python3 - <<'PY'
> p='src/epub_fxl_scanner/scan_viewer.py'
> s=open(p).read().replace('import QImage, QPainter','import QColor, QImage, QPainter')
> s=s.replace('        self.left = None','''        self.left = None
>         self.displayed = ()
>         self.dark_override = None
>         self.setAttribute(Qt.WA_OpaquePaintEvent)''')
> s=s.replace('                self.request(first)\n','                if not self.live:\n                    self.request(first)\n')
> a=s.index('        # Keep full resolution')
> b=s.index('    def refresh',a)
> s=s[:a]+'''        self.update_spread()
>
>     def update_spread(self):
>         # Navigation can outrun decoding. Keep painting the previous spread
>         # until every existing page in the requested spread is ready.
>         target = tuple(p for p in (self.left, self.left + 1) if p in self.paths)
>         if all(p in self.cache for p in target):
>             self.displayed = target
>
>         # Pin both spreads during the handoff, even for large color scans.
>         size = sum(im.sizeInBytes() for im, _ in self.cache.values())
>         for old in list(self.cache):
>             if size <= 192 * 1024**2 and len(self.cache) <= 8:
>                 break
>             if old not in self.displayed and old not in target:
>                 image, _ = self.cache.pop(old)
>                 size -= image.sizeInBytes()
>                 self.inverted.discard(old)
>         self.update()
>
> '''+s[b:]
> s=s.replace('            self.request(self.left + 1)\n        self.update()', '            self.request(self.left + 1)\n            self.update_spread()\n        else:\n            self.update()')
> s=s.replace('        elif key == Qt.Key_Q:', '''        elif key == Qt.Key_L:
>             self.dark_override = not self.is_dark_mode()
>             self.update()
>         elif key == Qt.Key_Q:''')
> a=s.index('    def paintEvent')
> b=s.index('        mode = ',a)
> s=s[:a]+'''    def is_dark_mode(self):
>         if self.dark_override is not None:
>             return self.dark_override
>         scheme = QApplication.styleHints().colorScheme()
>         if scheme == Qt.ColorScheme.Unknown:
>             return self.palette().window().color().lightness() < 128
>         return scheme == Qt.ColorScheme.Dark
>
>     def paintEvent(self, event):
>         painter = QPainter(self)
>         painter.setRenderHint(QPainter.SmoothPixmapTransform)
>         dark = self.is_dark_mode()
>         shade = 13 if dark else 242
>         painter.fillRect(self.rect(), QColor(shade, shade, shade))
>         painter.setPen(Qt.white if dark else Qt.black)
> '''+s[b:]
> s=s.replace('Space Live    F Fullscreen','Space Live    L Theme    F Fullscreen')
> s=s.replace('''        for side in range(2):
>             page = self.left + side
>             if page not in self.paths:
>                 continue''','''        for page in self.displayed:
>             side = page % 2''').replace('self.cache.get(page, (None, []))','self.cache[page]').replace('''            if image is None:
>                 label += "   Loading…"
>             elif image.isNull():''','''            if image.isNull():''')
> open(p,'w').write(s)
> PY
> QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 -m unittest discover -s tests -p test_scan_viewer.py`
>
> - Ran `sed -i '1i from concurrent.futures import Future' tests/test_scan_viewer.py
> cat >> tests/test_scan_viewer.py <<'PY'
>
>     def test_theme_and_spread_handoff(self):
>         viewer = ScanViewer(0, 0)
>         self.addCleanup(viewer.close)
>         viewer.resize(800, 600)
>
>         def finish(page, shade):
>             image = QImage(100, 150, QImage.Format_Grayscale8)
>             image.fill(shade)
>             future = Future()
>             future.set_result((image, []))
>             viewer.receive(page, future)
>
>         def frame():
>             image = viewer.grab().toImage()
>             return tuple(image.pixelColor(x, 300).red() for x in (10, 200, 600))
>
>         viewer.paths = {2: None, 3: None}
>         viewer.pending.update(viewer.paths)
>         viewer.refresh()
>         finish(2, 40)
>         finish(3, 60)
>         original = frame()
>         QTest.keyClick(viewer, Qt.Key_L)
>         self.assertEqual(frame(), tuple(255 - value for value in original))
>         QTest.keyClick(viewer, Qt.Key_L)
>         self.assertEqual(frame(), original)
>
>         viewer.paths.update({4: None, 5: None})
>         viewer.pending.update((4, 5))
>         viewer.refresh()
>         self.assertEqual(frame(), original)
>         finish(5, 120)
>         self.assertEqual(frame(), original)
>         finish(4, 100)
>         spread = frame()
>         self.assertEqual(spread[1:], (155, 135) if viewer.is_dark_mode() else (100, 120))
>
>         viewer.paths[6] = None
>         viewer.pending.add(6)
>         viewer.refresh()
>         self.assertEqual(frame(), spread)
>         finish(6, 80)
>         background, left, right = frame()
>         self.assertNotEqual(left, background)
>         self.assertEqual(right, background)
> PY
> QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 -m unittest discover -s tests -p test_scan_viewer.py; QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 /tmp/test_scan_view.py`
>
> </details>
</details>

Implemented both changes in the scan viewer.

- **L** toggles light and dark mode, overriding the system theme.
- **Flicker-free navigation** keeps the previous spread visible until the replacement images are ready, then swaps them together.

All five offscreen tests passed, including a new test that checks rendered pixels during spread transitions and theme changes.

> > **Flicker-free navigation** keeps the previous spread visible until the replacement images are ready, then swaps them together.
>
> now this works for the left-side images, but i still see flicker for the right-side images. please remove flicker for both images
>
> like in bin/view-pages.py, at the bottom of the screen there should be a seek bar (like in a video player). this works only if config.num_pages is set
>
> also, all scanned images have perfect-white rectangles at the scanner's bottom edge. these white rectangles should be cropped away by the viewer
>
> another speciality of this viewer: the viewer should help the user to find scanner artifacts, which are mostly (in 99% of all cases) vertical lines (either gray or red) parallel to the document scanner's feed direction, and these vertical lines span across the full height of the pages. so the user does not need to see the full height of the pages, but the user wants to see the full width of the page. so on a monitor with a "landscape" aspect ratio (usually 16:9 or 16:10), we should render the odd pages in the top half of the viewer, and the even pages in the bottom half. note, this deliberately deviates from the "spread" layout (even pages left, odd pages right) for this special case of scanning. another consequence of this is that we do not want to rotate the images to "human reading direction", but we want to rotate the images so the scanner page width is parallel to the display width

<details><summary>6 previous messages</summary>

> I’ll check the scanner’s white-border detection and the existing seek bar, then update the live viewer to keep both images visible between scans and show the full scanner width on landscape screens.
>
> <details><summary>Ran a command</summary>
>
> - Ran `cat src/epub_fxl_scanner/scan_viewer.py; sed -n '66,94p' bin/042*py; sed -n '272,346p' bin/view-pages.py; rg -n 'ScanViewer|num_pages' bin/040*py; tail -55 tests/test_scan_viewer.py`
>
> </details>
>
> I found the remaining flicker. When an even page arrives first, the viewer clears the previous odd page before its replacement exists. I’ll keep that odd page visible with its page number until the next odd scan arrives, then clear it if the batch ends on an even page. I’ll keep portrait windows side by side and use stacked, scanner-oriented previews in landscape.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `rg -n 'BookProgressBar|progress_bar\.' bin/view-pages.py; head -40 tests/test_scan_viewer.py; cat src/epub_fxl_scanner/zoom_canvas.py | head -32`
> - Ran `python3 - <<'PY'
> p='bin/view-pages.py'
> s=open(p).read()
> a=s.index('class BookProgressBar')
> b=s.index('class BookCanvas',a)
> s=s[:a]+s[b:]
> s=s.replace('from epub_fxl_scanner.zoom_canvas import ZoomCanvas','from epub_fxl_scanner.zoom_canvas import BookProgressBar, ZoomCanvas')
> open(p,'w').write(s)
> p='src/epub_fxl_scanner/zoom_canvas.py'
> s=open(p).read().replace('import QPointF, Qt','import QPointF, Qt, Signal\nfrom PySide6.QtGui import QPainter')
> s+="""
>
> class BookProgressBar(QWidget):
>     clicked = Signal(float)
>
>     def __init__(self, parent=None):
>         super().__init__(parent)
>         self.position = 0.0
>         self.setFixedHeight(4)
>         self.setCursor(Qt.PointingHandCursor)
>
>     def set_position(self, position):
>         self.position = max(0.0, min(1.0, float(position)))
>         self.update()
>
>     def mousePressEvent(self, event):
>         if event.button() == Qt.LeftButton:
>             self.seek_at(event)
>         else:
>             super().mousePressEvent(event)
>
>     def mouseMoveEvent(self, event):
>         if event.buttons() & Qt.LeftButton:
>             self.seek_at(event)
>         else:
>             super().mouseMoveEvent(event)
>
>     def seek_at(self, event):
>         position = event.position().x() / max(1, self.width() - 1)
>         self.clicked.emit(max(0.0, min(1.0, position)))
>         event.accept()
>
>     def paintEvent(self, event):
>         painter = QPainter(self)
>         painter.fillRect(self.rect(), Qt.white)
>         painter.fillRect(0, 0, round(self.width() * self.position), self.height(), Qt.black)
> """
> open(p,'w').write(s)
> p='bin/040-scan-pages.py'
> s=open(p).read().replace('ScanViewer(config.rotate_odd, config.rotate_even)','ScanViewer(config.num_pages)')
> open(p,'w').write(s)
> p='src/epub_fxl_scanner/scan_viewer.py'
> s=open(p).read().replace(', QTransform','').replace('import ZoomCanvas','import BookProgressBar, ZoomCanvas').replace('def preview(path, angle):','def preview(path):')
> a=s.index('    marks = streaks')
> b=s.index('\n\nclass ScanViewer',a)
> s=s[:a]+'''    # Ignore QImage row padding. Trim only contiguous pure-white rows at
>     # the feed end, and preserve a completely blank page.
>     pixels = pixels[:, :gray.width()]
>     content = np.flatnonzero(pixels.min(axis=1) < 255)
>     if content.size and content[-1] + 1 < image.height():
>         height = int(content[-1]) + 1
>         image = image.copy(0, 0, image.width(), height)
>         pixels = pixels[:height]
>     return image, streaks(pixels)
> '''+s[b:]
> s=s.replace('def __init__(self, odd, even):','def __init__(self, num_pages=0):').replace('        self.angles = (even, odd)','''        self.num_pages = num_pages
>         self.progress = None
>         if num_pages > 0:
>             self.progress = BookProgressBar(self)
>             self.progress.setFixedHeight(10)
>             self.progress.clicked.connect(self.seek_position)''')
> s=s.replace('self.paths[page], self.angles[page % 2]','self.paths[page]')
> s=s.replace('''        target = tuple(p for p in (self.left, self.left + 1) if p in self.paths)''','''        target = self.target_pages()''')
> s=s.replace('            self.displayed = target','''            self.displayed = target
>             if self.progress and target:
>                 self.progress.set_position(max(target) / self.num_pages)''')
> s=s.replace('    def refresh(self):','''    def target_pages(self):
>         even = self.left
>         odd = even + 1
>         # While the feeder is running, keep the preceding odd scan visible
>         # until its replacement arrives. At EOF leave the missing slot empty.
>         if self.live and self.proc is not None and odd not in self.paths:
>             odd = even - 1
>         return tuple(p for p in (even, odd) if p in self.paths)
>
>     def refresh(self):''')
> s=s.replace('            self.request(self.left)\n            self.request(self.left + 1)','            for page in self.target_pages():\n                self.request(page)')
> s=s.replace('    def seek(self, step):','''    def resizeEvent(self, event):
>         super().resizeEvent(event)
>         if self.progress:
>             height = self.progress.height()
>             self.progress.setGeometry(0, self.height() - height, self.width(), height)
>
>     def seek_position(self, position):
>         if self.paths:
>             page = 1 + round(position * (self.num_pages - 1))
>             self.left = min(self.paths, key=lambda p: (abs(p - page), p)) & ~1
>             self.live = False
>             self.refresh()
>
>     def seek(self, step):''')
> a=s.index('        half = self.width()')
> s=s[:a]+'''        for page in self.displayed:
>             self.draw_page(painter, page, dark)
>
>     def page_area(self, page):
>         # Keep scanner columns horizontal across the screen. Each landscape
>         # slot shows a full-width strip centered along the feed direction.
>         area = QRectF(self.rect()).adjusted(0, 28, 0, -28)
>         if self.width() > self.height():
>             area.setHeight(area.height() / 2)
>             if page % 2 == 0:
>                 area.translate(0, area.height())
>         else:
>             area.setWidth(area.width() / 2)
>             if page % 2:
>                 area.translate(area.width(), 0)
>         return area
>
>     def draw_page(self, painter, page, dark):
>         area = self.page_area(page)
>         viewport = area.adjusted(16, 38, -16, -2)
>         if viewport.isEmpty():
>             return
>         image, marks = self.cache[page]
>         label = str(page) if not image.isNull() else f"{page}   Preview unavailable"
>         painter.drawText(QRectF(area.x(), area.y(), area.width(), 34), Qt.AlignCenter, label)
>         if image.isNull():
>             return
>         scale = viewport.width() * self.zoom / image.width()
>         rect = QRectF(0, 0, image.width() * scale, image.height() * scale)
>         rect.moveCenter(viewport.center() + self.pan)
>         if dark != (page in self.inverted):
>             image.invertPixels()
>             self.inverted.symmetric_difference_update({page})
>         painter.save()
>         painter.setClipRect(viewport)
>         painter.drawImage(rect, image)
>         painter.restore()
>
>         painter.save()
>         painter.setClipRect(area)
>         painter.setPen(Qt.NoPen)
>         painter.setBrush(Qt.red)
>         for pos in marks:
>             x = rect.left() + pos * rect.width()
>             if viewport.left() <= x <= viewport.right():
>                 painter.save()
>                 painter.translate(x, max(viewport.top(), rect.top()))
>                 painter.drawPolygon(QPolygon([QPoint(x, y) for x, y in (
>                     (0, -1), (-13, -19), (-5, -19), (-5, -36),
>                     (5, -36), (5, -19), (13, -19)
>                 )]))
>                 painter.restore()
>         painter.restore()
> '''
> open(p,'w').write(s)
> PY
> rg 'progress\.' bin/view-pages.py`
>
> </details>
>
> The viewer now crops trailing pure-white rows from previews and uses the scanner’s original orientation. I’ve also shared the seek bar with `view-pages.py`. I’ll test the gap between even and odd arrivals, the final empty slot, and seeking when only part of the book has been scanned.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `python3 - <<'PY'
> p='tests/test_scan_viewer.py'
> s=open(p).read().replace('ScanViewer(270, 90)','ScanViewer()').replace('ScanViewer(0, 0)','ScanViewer()')
> a=s.index('            for angle in')
> b=s.index('    def test_resume',a)
> s=s[:a]+'''            scanned, marks = preview(path)
>             self.assertEqual(scanned.size(), image.size())
>             self.assertEqual(marks, [0.2025, 0.605])
>             gray[240:] = 255
>             gray[239, 0] = 254
>             self.assertTrue(image.save(str(path)))
>             cropped, marks = preview(path)
>             self.assertEqual(cropped.height(), 240)
>             self.assertEqual(marks, [0.2025, 0.605])
>             self.assertEqual(QImage(str(path)).height(), 300)
>
> '''+s[b:]
> s=s.replace('return tuple(image.pixelColor(x, 300).red() for x in (10, 200, 600))','return tuple(image.pixelColor(x, y).red() for x, y in ((5, 150), (400, 450), (400, 150)))')
> s=s.replace('        viewer.paths[6] = None','        viewer.proc = object()\n        viewer.paths[6] = None')
> s=s.replace('        background, left, right = frame()','''        even_frame = frame()
>         self.assertEqual(even_frame[2], spread[2])
>         self.assertNotEqual(even_frame[1], spread[1])
>         viewer.paths[7] = None
>         viewer.pending.add(7)
>         viewer.refresh()
>         self.assertEqual(frame(), even_frame)
>         finish(7, 140)
>         self.assertEqual(frame()[1], even_frame[1])
>         self.assertNotEqual(frame()[2], even_frame[2])
>         viewer.paths[8] = None
>         viewer.pending.add(8)
>         viewer.refresh()
>         finish(8, 160)
>         viewer.proc = None
>         viewer.refresh()
>         background, left, right = frame()''')
> s+='''
>     def test_seek_bar_and_layout(self):
>         viewer = ScanViewer(10)
>         self.addCleanup(viewer.close)
>         viewer.resize(900, 500)
>         viewer.show()
>         viewer.paths = dict.fromkeys(range(1, 7))
>         viewer.cache = {p: (QImage(), []) for p in viewer.paths}
>         viewer.refresh()
>         self.assertEqual(viewer.progress.position, 0.6)
>         self.assertLess(viewer.page_area(5).top(), viewer.page_area(6).top())
>         QTest.mouseClick(viewer.progress, Qt.LeftButton, pos=QPoint(200, 5))
>         self.assertFalse(viewer.live)
>         self.assertEqual(viewer.displayed, (2, 3))
>         self.assertEqual(viewer.progress.position, 0.3)
>         QTest.mouseClick(viewer.progress, Qt.LeftButton, pos=QPoint(899, 5))
>         self.assertEqual(viewer.displayed, (6,))
>         viewer.resize(500, 900)
>         self.assertLess(viewer.page_area(6).left(), viewer.page_area(5).left())
>         self.assertEqual(viewer.progress.geometry().bottom(), 899)
> '''
> open(p,'w').write(s)
> PY
> QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 -m unittest discover -s tests -p test_scan_viewer.py; QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 bin/view-pages.py --help | head -2; git diff --check`
> - Ran `rg 'ScanViewer\(|preview\(' tests/test_scan_viewer.py src/epub_fxl_scanner/scan_viewer.py; git diff --stat bin/view-pages.py; sed -n '22,70p;130,195p' src/epub_fxl_scanner/scan_viewer.py`
> - Ran `python3 - <<'PY'
> p='src/epub_fxl_scanner/scan_viewer.py'
> s=open(p).read().replace('def streaks(gray):','def streak_columns(rows):').replace('    rows = gray[::max(1, len(gray) // 512)].astype(np.int16)','    rows = rows.astype(np.int16, copy=False)').replace('    hits = np.maximum','    return np.maximum').replace('    edges = np.flatnonzero','''
>
> def streaks(gray, image=None):
>     step = max(1, len(gray) // 512)
>     hits = streak_columns(gray[::step])
>     if image is not None and not image.isGrayscale():
>         # A red streak can have the same luminance as the surrounding paper.
>         rgba = image.convertToFormat(QImage.Format_RGBA8888)
>         rows = np.frombuffer(rgba.constBits(), dtype=np.uint8).reshape(
>             rgba.height(), rgba.width(), 4
>         )[::step]
>         redness = rows[:, :, 0].astype(np.int16) - rows[:, :, 1]
>         hits |= streak_columns(redness)
>     edges = np.flatnonzero''').replace('return image, streaks(pixels)','return image, streaks(pixels, image)')
> s=s.replace('    def draw_page(self, painter, page, dark):','''    def zoom_center(self, anchor):
>         # The two strips share pan and scale, each around its own center.
>         if self.width() > self.height():
>             side = int(anchor.y() < self.height() / 2)
>         else:
>             side = int(anchor.x() >= self.width() / 2)
>         return self.page_area(side).adjusted(16, 38, -16, -2).center()
>
>     def draw_page(self, painter, page, dark):''')
> open(p,'w').write(s)
> p='src/epub_fxl_scanner/zoom_canvas.py'
> s=open(p).read().replace('    def set_zoom(self, zoom, anchor=None):','''    def zoom_center(self, anchor):
>         return QPointF(self.width() / 2, self.height() / 2)
>
>     def set_zoom(self, zoom, anchor=None):''').replace('        # Both canvases center the spread before applying the pan offset.\n','').replace('        center = QPointF(self.width() / 2, self.height() / 2)\n        offset = anchor - center if anchor is not None else QPointF()', '        offset = anchor - self.zoom_center(anchor) if anchor is not None else QPointF()')
> open(p,'w').write(s)
> p='tests/test_scan_viewer.py'
> s=open(p).read().replace('        center = QPointF(viewer.width() / 2, viewer.height() / 2)','        center = viewer.zoom_center(QPointF(0, 0))')
> s=s.replace('    def test_resume_review_and_stop(self):','''    def test_red_streak_on_equal_brightness_background(self):
>         image = QImage(100, 150, QImage.Format_RGB32)
>         image.fill(Qt.gray)
>         for y in range(image.height()):
>             image.setPixelColor(40, y, Qt.red)
>         gray = np.full((150, 100), 128, np.uint8)
>         self.assertEqual(streaks(gray, image), [0.405])
>
>     def test_resume_review_and_stop(self):''')
> open(p,'w').write(s)
> PY
> QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 -m unittest discover -s tests -p test_scan_viewer.py; git diff --check`
>
> </details>
</details>

Implemented all four changes.

- **Flicker-free updates** keep both previous images visible until their replacements are ready.
- **Seek bar** appears at the bottom when `config.num_pages` is positive. Click or drag to navigate.
- **Automatic cropping** removes perfect-white rectangles from the scanner’s bottom edge without modifying saved files.
- **Landscape layout** shows odd pages on top and even pages below, fitting the full scanner width and clipping excess height. Images retain their scanner orientation.

Portrait windows retain the side-by-side layout. I also extended artifact detection to catch red streaks that grayscale analysis might miss.

All seven offscreen tests passed. Real scanner and monitor behavior remains unverified.

> nice. nitpick: the viewer should still try to rotate the images into "human reading direction". with the new "show maximum width" requirement, this "rotate to human reading direction" only works if the images (in their "maximum width rotation") have to be rotated by 180 degrees. so this only works with `config.scan_top_edge = "top"` or `config.scan_top_edge = "bottom"`

<details><summary>2 previous messages</summary>

> I’ll use the existing scan rotation settings to turn bottom-fed pages upright while keeping side-fed scans at full scanner width. I’ll also check that the artifact arrows stay aligned after rotation.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `rg -A5 '^SCAN_ROTATIONS' src/epub_fxl_scanner/shared.py; rg -n 'ScanViewer|preview\(|return image|QtGui|def __init__|submit\(' bin/040*py src/epub_fxl_scanner/scan_viewer.py tests/test_scan_viewer.py`
> - Ran `python3 - <<'PY'
> p='bin/040-scan-pages.py'
> s=open(p).read().replace('ScanViewer(config.num_pages)', 'ScanViewer(config.num_pages, config.scan_top_edge)')
> open(p,'w').write(s)
> p='src/epub_fxl_scanner/scan_viewer.py'
> s=open(p).read().replace('QPainter, QPolygon\n','QPainter, QPolygon, QTransform\n').replace('def preview(path):','def preview(path, scan_top_edge="top"):').replace('    return image, streaks(pixels, image)','''    marks = streaks(pixels, image)
>     # Only a half-turn preserves the full scanner width. Crop and detect
>     # streaks in scanner coordinates before turning the preview upright.
>     if scan_top_edge == "bottom":
>         image = image.transformed(QTransform().rotate(180))
>         marks = [1 - x for x in marks]
>     return image, marks''').replace('def __init__(self, num_pages=0):','def __init__(self, num_pages=0, scan_top_edge="top"):').replace('        self.num_pages = num_pages','        self.scan_top_edge = scan_top_edge\n        self.num_pages = num_pages').replace('self.pool.submit(preview, self.paths[page])','self.pool.submit(preview, self.paths[page], self.scan_top_edge)')
> open(p,'w').write(s)
> p='tests/test_scan_viewer.py'
> s=open(p).read().replace('    def test_red_streak', '''    def test_width_preserving_rotation(self):
>         gray = np.full((150, 100), 180, np.uint8)
>         gray[:, 20] = 80
>         gray[0, 0] = 0
>         gray[120:] = 255
>         with TemporaryDirectory() as directory:
>             path = Path(directory) / "page.png"
>             image = QImage(gray.data, 100, 150, 100, QImage.Format_Grayscale8)
>             self.assertTrue(image.save(str(path)))
>             for edge in ("top", "bottom", "inside", "outside"):
>                 with self.subTest(edge=edge):
>                     page, marks = preview(path, edge)
>                     self.assertEqual((page.width(), page.height()), (100, 120))
>                     corner = (99, 119) if edge == "bottom" else (0, 0)
>                     self.assertEqual(page.pixelColor(*corner).red(), 0)
>                     self.assertAlmostEqual(marks[0], 0.795 if edge == "bottom" else 0.205)
>
>     def test_red_streak''')
> open(p,'w').write(s)
> PY
> QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 -m unittest discover -s tests -p test_scan_viewer.py; git diff --check`
>
> </details>
</details>

Implemented. The viewer now respects `config.scan_top_edge` while preserving maximum scanner width.

| Scan top edge | Preview rotation |
|---|---:|
| `top` | 0° |
| `bottom` | 180° |
| `inside` | 0° |
| `outside` | 0° |

Cropping and artifact detection happen before rotation. Red arrows are repositioned accordingly.

All eight tests passed.

> nice. but still, the "page pairings" are wrong. this "live scan" viewer should render the scanned frontside and backside together, so it should render odd pages in the top half and even pages in the bottom half. currently, when i scan only one sheet (duplex, frontside and backside), then the viewer first shows page 1 (the frontside) in the top half of one view (but no bottom half image), and then in the next view, it shows nothing in the top half and page 2 (the backside) in the bottom half

<details><summary>2 previous messages</summary>

> I’ll change the viewer to group each odd page with the following even page, then check that live updates, review navigation, and the seek bar all use those same pairs.
>
> <details><summary>Explored a file, a search, ran a command</summary>
>
> <details><summary>Explored a file, a search</summary>
>
> - Searched for `left|target_pages|spread|& ~1|displayed|progress.position` in `scan_viewer.py`
> - Read `./tests/test_scan_viewer.py`
>
> </details>
>
> - Ran `python3 - <<'PY'
> p='src/epub_fxl_scanner/scan_viewer.py'
> s=open(p).read().replace('class ScanViewer(ZoomCanvas):','''def sheet_front(page):
>     """The odd front and following even back belong to one physical sheet."""
>     return page if page % 2 else page - 1
>
>
> class ScanViewer(ZoomCanvas):''').replace('self.left','self.front').replace('spread','sheet')
> a=s.index('        even = self.front')
> b=s.index('    def refresh',a)
> s=s[:a]+'''        return tuple(p for p in (self.front, self.front + 1) if p in self.paths)
>
> '''+s[b:]
> s=s.replace('        if all(p in self.cache for p in target):','''        # Keep a complete sheet visible until both sides of the next one
>         # arrive. Show an unpaired front at startup or when the feeder stops.
>         waiting_for_back = (
>             self.live and self.proc is not None and len(self.displayed) == 2
>             and target == (self.front,)
>         )
>         if not waiting_for_back and all(p in self.cache for p in target):''')
> s=s.replace('max(self.paths) & ~1','sheet_front(max(self.paths))').replace('self.front = min(self.paths, key=lambda p: (abs(p - page), p)) & ~1','nearest = min(self.paths, key=lambda p: (abs(p - page), p))\n            self.front = sheet_front(nearest)').replace('{p & ~1 for p in self.paths}','{sheet_front(p) for p in self.paths}')
> open(p,'w').write(s)
> p='tests/test_scan_viewer.py'
> s=open(p).read().replace('viewer.left, 4','viewer.front, 3').replace('viewer.left, 2','viewer.front, 1')
> a=s.index('        viewer.paths = {2: None')
> b=s.index('    def test_seek_bar',a)
> s=s[:a]+'''        def start(page):
>             viewer.paths[page] = None
>             viewer.pending.add(page)
>             viewer.refresh()
>
>         viewer.proc = object()
>         self.addCleanup(setattr, viewer, "proc", None)
>         start(1)
>         finish(1, 60)
>         self.assertEqual(viewer.displayed, (1,))
>         start(2)
>         finish(2, 40)
>         self.assertEqual(viewer.displayed, (1, 2))
>         viewer.proc = None
>         viewer.refresh()
>         self.assertEqual(viewer.displayed, (1, 2))
>         original = frame()
>         self.assertEqual(original[1:], (215, 195) if viewer.is_dark_mode() else (40, 60))
>         QTest.keyClick(viewer, Qt.Key_L)
>         self.assertEqual(frame(), tuple(255 - value for value in original))
>         QTest.keyClick(viewer, Qt.Key_L)
>         self.assertEqual(frame(), original)
>
>         viewer.proc = object()
>         start(3)
>         finish(3, 120)
>         self.assertEqual(frame(), original)
>         start(4)
>         self.assertEqual(frame(), original)
>         finish(4, 100)
>         self.assertEqual(viewer.displayed, (3, 4))
>         self.assertEqual(frame()[1:], (155, 135) if viewer.is_dark_mode() else (100, 120))
>
>         start(5)
>         finish(5, 140)
>         viewer.proc = None
>         viewer.refresh()
>         self.assertEqual(viewer.displayed, (5,))
>         background, bottom, top = frame()
>         self.assertEqual(bottom, background)
>         self.assertNotEqual(top, background)
>
> '''+s[b:]
> s=s.replace('viewer.displayed, (2, 3)','viewer.displayed, (3, 4)').replace('viewer.progress.position, 0.3','viewer.progress.position, 0.4').replace('viewer.displayed, (6,)','viewer.displayed, (5, 6)')
> open(p,'w').write(s)
> PY
> QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 -m unittest discover -s tests -p test_scan_viewer.py; git diff --check`
>
> </details>
</details>

Fixed the duplex page pairings.

| Sheet | Top (front) | Bottom (back) |
|---|---:|---:|
| 1 | 1 | 2 |
| 2 | 3 | 4 |
| 3 | 5 | 6 |

Live scanning, keyboard navigation, and the seek bar now use these pairings consistently.

To prevent flicker, the previous complete sheet remains visible until both sides of the next sheet are ready.

All eight tests passed.

> like bin/view-pages.py, also this viewer should preload nearby pages, so when i seek back and forth a few steps, the images load instantly (without having to wait for my slow hard drive)

<details><summary>4 previous messages</summary>

> I’ll check how `view-pages.py` schedules preloads and limits memory, then add nearby-sheet caching to the scan viewer while keeping live scans and explicit seeks first in line.
>
> <details><summary>Explored a file, 2 searches</summary>
>
> - Searched for `preload|cache_size|max_bytes|priority` in `view-pages.py`
> - Read `./src/epub_fxl_scanner/scan_viewer.py`
> - Searched for `max_images|max_items|max_cached|cache_limit` in `view-pages.py`
>
> </details>
>
> The scan viewer currently keeps at most eight images and evicts them in load order. I’ll have it keep the nearest sheets instead and preload one image at a time, so a long queue of disk reads can’t delay a new scan or seek.
>
> <details><summary>Ran 4 commands</summary>
>
> - Ran `python3 - <<'PY'
> p='src/epub_fxl_scanner/scan_viewer.py'
> s=open(p).read().replace('    loaded = Signal(int, object)','''    loaded = Signal(int, object)
>     preload_sheets = 6  # in each direction
>     cache_bytes = 512 * 1024**2''')
> s=s.replace('        self.pool = ThreadPoolExecutor(max_workers=2)','''        self.neighbors = []
>         self.preloading = None
>         # The scan progress reader occupies one worker. Leave another free
>         # for foreground requests even while a speculative read is running.
>         self.pool = ThreadPoolExecutor(max_workers=3)''')
> s=s.replace('        self.pool.shutdown(wait=False, cancel_futures=True)','        self.closing = True\n        self.pool.shutdown(wait=False, cancel_futures=True)')
> s=s.replace('        self.pending.remove(page)\n        try:', '''        self.pending.remove(page)
>         if self.closing:
>             return
>         if page == self.preloading:
>             self.preloading = None
>         try:''')
> a=s.index('        # Pin both sheets')
> b=s.index('    def target_pages',a)
> s=s[:a]+'''        self.preload_nearby(target)
>         self.update()
>
>     def preload_nearby(self, target):
>         # Reserve the visible and incoming sheets, then keep the closest
>         # complete neighbors that fit. Stop at the first over-budget sheet
>         # so a large scan cannot cause repeated reads and evictions.
>         keep = set(self.displayed).union(target)
>         remaining = self.cache_bytes - sum(
>             self.cache[p][0].sizeInBytes() for p in keep if p in self.cache
>         )
>         next_page = None
>         for pages in self.neighbors:
>             remaining -= sum(self.cache[p][0].sizeInBytes() for p in pages if p in self.cache)
>             if remaining < 0:
>                 break
>             keep.update(pages)
>             if next_page is None:
>                 next_page = next((p for p in pages if p not in self.cache), None)
>
>         for page in self.cache.keys() - keep:
>             del self.cache[page]
>             self.inverted.discard(page)
>
>         # Re-evaluate the next read after each completion instead of queuing
>         # obsolete work when the user jumps to a different part of the book.
>         if next_page is not None and not self.pending and not self.closing:
>             self.preloading = next_page
>             self.request(next_page)
>
>     def nearby_sheets(self):
>         sheets = sorted({sheet_front(p) for p in self.paths})
>         center = sheets.index(self.front)
>         for distance in range(1, self.preload_sheets + 1):
>             for index in (center - distance, center + distance):
>                 if 0 <= index < len(sheets):
>                     front = sheets[index]
>                     yield tuple(p for p in (front, front + 1) if p in self.paths)
>
> '''+s[b:]
> s=s.replace('        if self.front is not None:\n            for page','        if self.front is not None:\n            self.neighbors = list(self.nearby_sheets())\n            for page')
> open(p,'w').write(s)
> PY
> QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 -m unittest discover -s tests -p test_scan_viewer.py`
> - Ran `python3 - <<'PY'
> p='src/epub_fxl_scanner/scan_viewer.py'
> s=open(p).read().replace('        self.preloading = None\n        # The scan','        self.page_bytes = {}\n        # The scan').replace('        if page == self.preloading:\n            self.preloading = None\n','').replace('        self.update_sheet()\n\n    def update_sheet', '''        self.page_bytes[page] = self.cache[page][0].sizeInBytes()
>         if page in self.target_pages():
>             self.update_sheet()
>         else:
>             self.preload_nearby(self.target_pages())
>
>     def update_sheet''')
> s=s.replace('self.cache[p][0].sizeInBytes() for p in keep if p in self.cache','self.page_bytes.get(p, 0) for p in keep').replace('self.cache[p][0].sizeInBytes() for p in pages if p in self.cache','self.page_bytes.get(p, 0) for p in pages').replace('            self.preloading = next_page\n','')
> open(p,'w').write(s)
> PY
> cat >> tests/test_scan_viewer.py <<'PY'
>
>     def test_preload_both_directions_without_rereading(self):
>         viewer = ScanViewer()
>         self.addCleanup(viewer.close)
>         viewer.preload_sheets = 2
>         viewer.live = False
>         viewer.front = 5
>         with TemporaryDirectory() as directory:
>             image = QImage(100, 150, QImage.Format_Grayscale8)
>             for page in range(1, 11):
>                 path = Path(directory) / f"{page}.png"
>                 image.fill(page)
>                 self.assertTrue(image.save(str(path)))
>                 viewer.paths[page] = path
>             viewer.refresh()
>             for _ in range(200):
>                 if not viewer.pending:
>                     break
>                 QTest.qWait(10)
>             self.assertEqual(set(viewer.cache), set(viewer.paths))
>             self.assertFalse(viewer.pending)
>
>         # The files are gone. Each seek must still switch immediately.
>         for step, front in [(-1, 3), (-1, 1), (1, 3), (1, 5)]:
>             viewer.seek(step)
>             self.assertEqual(viewer.displayed, (front, front + 1))
>             self.assertFalse(viewer.cache[front][0].isNull())
>
>     def test_preload_budget_keeps_nearest_sheets(self):
>         viewer = ScanViewer()
>         self.addCleanup(viewer.close)
>         viewer.cache_bytes = 6 * 100 * 100
>         viewer.live = False
>         viewer.front = 5
>         for page in range(1, 11):
>             viewer.paths[page] = None
>             image = QImage(100, 100, QImage.Format_Grayscale8)
>             viewer.cache[page] = (image, [])
>             viewer.page_bytes[page] = image.sizeInBytes()
>         viewer.refresh()
>         self.assertEqual(set(viewer.cache), set(range(3, 9)))
>         self.assertFalse(viewer.pending)
>         viewer.refresh()
>         self.assertFalse(viewer.pending)
> PY
> QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 -m unittest discover -s tests -p test_scan_viewer.py`
> - Ran `sed -n '155,251p' src/epub_fxl_scanner/scan_viewer.py; git diff --check`
> - Ran `sed -i 's/for p in pages)$/for p in pages if p not in keep)/' src/epub_fxl_scanner/scan_viewer.py
> sed -i '/        viewer.preload_sheets = 2/d;s/\[(-1, 3), (-1, 1), (1, 3), (1, 5)\]/[(-1, 3), (-1, 1), (1, 3), (1, 5), (1, 7), (1, 9)]/; /self.assertFalse(viewer.cache\[front\]\[0\].isNull())/a\            self.assertFalse(viewer.pending)' tests/test_scan_viewer.py
> QT_QPA_PLATFORM=offscreen PYTHONPATH=src /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python3 -m unittest discover -s tests -p test_scan_viewer.py; git diff --check`
>
> </details>
</details>

Implemented background preloading for up to **six sheets in each direction** (12 pages each way).

- Nearest sheets load first.
- Live scans and manual seeks take priority.
- A 512 MiB cache budget limits memory usage.
- Cached sheets display immediately without rereading the hard drive.

All ten tests passed, including navigation after the original image files were removed.
