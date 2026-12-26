# Add GUI review for broken scans

> add a GUI mode to the python script bin/042-find-broken-scans.py
>
> currently the 042 script works by moving "possible broken scans" to separate directories, so the user can use some image viewer to inspect these images and decide "are these really broken scans? or are these false positive matches of good scans?"
>
> the optional GUI mode should be enabled with the "--gui" flag, like in the script bin/040-scan-pages.py
>
> in the GUI mode, the user should be able to inspect/review/classify the "artifact runs" that were detected by the script, and the user should have a simple way to decide between "broken scans" and "good scans"
>
> the user should be able to classify whole artifact-runs as "broken scans" or "good scans"
>
> the user should be able to view each detected/possible artifact-run in its full size, so from each image containing this artifact-run, the script should crop a narrow strip with the artifact-run (add (lets say) 10 pixels left and right of the artifact line). on a display with "landscape" aspect ratio (usually 16:9 or 16:10), these cropped strips should be stacked horizontally. if the display is too narrow to show all strips, there should be a simple way to scroll through all strips (mouse scroll, arrow keys)
>
> when the user has marked/classified a artifact-run as "broken scans", then all images that contain this artifact-run should be moved to the "trash" directory inside the previous directory of the images, for example the image `040-scan-pages.20261226T132426Z+0100/013.tiff` would be moved to `040-scan-pages.20261226T132426Z+0100/trash/013.tiff`
>
> i assume such semi-automatic tools are quite common in image-processing workflows, because image processing is a complex (error-prone) task so algorithms can produce bad results (false positives or false negativates)... so i guess we can "borrow" some concepts/ideas from existing "image classification" apps
>
> ideally, the app should be contollable with a keyboard only ("keyboard-first"), but it should also be possible to control it with a mouse ("point and click" user interface)
>
> one specialization here is that the scanner artifact runs (in most cases) span across multiple pages (of the same parity, for example all even pages between page 10 and 20).
>
> but note, in rare cases, these scanner artifacts cover only a part of the page, so these rare artifacts are especially hard to auto-detect, because short vertical lines can belong to the "good" page content. a possible heuristic here is that "good" page content (in most cases) has higher contrast (mostly sharp black shapes on white background) whereas the scanner artifacts are often gray (or red) and rather blurry (dust or plastic particles on the sensor glass)
>
> ok, my request is somewhat vague, mostly because i have not yet given much thought to how such an "scanner artifact review app" should look like... but maybe you have some good ideas (or maybe you can steal some good ideas from similar existing projects)
>
> ok go!

<details><summary>8 previous messages</summary>

> I’ll check how 042 groups and moves scans and how 040 handles its GUI, then build the review flow around those conventions.
>
> <details><summary>Ran 5 commands</summary>
>
> - Ran `wc -l bin/042*; grep -nE '^class |^def |^import |^from |--gui' bin/042*py; grep -nE 'tkinter|Qt|--gui|^class ' bin/040*py; ls; git status --short`
> - Ran `sed -n '30,65p;93,113p;247,277p;478,514p;587,610p;684,738p;840,998p' bin/042*py; sed -n '196,220p' bin/040*py; ls tests | grep -E '042|broken'; python -c 'import PySide6, cv2'`
> - Ran `sed -n '145,201p;278,310p;365,401p;514,540p' bin/042*py; grep -inE 'pyside|python' shell.nix; ls /nix/store/*/lib/python*/site-packages/PySide6/QtWidgets*.so* | head; ls tests | head; python bin/042*py --help`
> - Ran `python bin/042*py --help; ls tests | head; sed -n '114,135p;433,476p' bin/042*py; which python; ls -d /nix/store/*-python3*-env | tail`
> - Ran `for d in /nix/store/*-python3*-env; do if test -d "$d"/lib/python*/site-packages/PySide6 && test -e "$d"/lib/python*/site-packages/cv2*; then echo $d; fi; done; head -35 tests/test_scan_viewer.py; grep -n '042-' readme.md | head`
>
> </details>
>
> 042 already records the line position for each page, including weaker matches. I’ll use those coordinates for full-height color strips and mark weak matches. I’ll also stage decisions until you apply them, so you can revise a run and inspect pages that appear in more than one run.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `/nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python bin/042*py --help; head -30 bin/042*py; grep -in 'broken.scan\|040-scan' readme.md | head`
> - Ran `python - <<'PY'
> p='bin/042-find-broken-scans.py'
> s=open(p).read().replace('    group = parser.add_mutually','''    parser.add_argument(
>         "--gui", action="store_true",
>         help="review runs side by side and move confirmed broken scans to trash/",
>     )
>     group = parser.add_mutually''')
> s=s[:s.index('    if odd_files:\n')]+'''    review_runs = []
>     for parity, inputs in (("odd", odd_files), ("even", even_files)):
>         if not inputs:
>             continue
>         print(f"\\nProcessing {parity} pages")
>         runs, _ = process_pass(inputs, filename_of_page)
>         if args.gui:
>             review_runs.extend(sorted(runs, key=lambda run: run.confidence, reverse=True))
>         else:
>             prepare_review_dirs(runs, filename_of_page)
>
>     if args.gui:
>         if not review_runs:
>             print("no runs")
>             return
>         from epub_fxl_scanner.artifact_review import review
>         review(review_runs)
>
>
> if __name__ == "__main__":
>     main()
> '''
> open(p,'w').write(s)
> PY
> cat > src/epub_fxl_scanner/artifact_review.py <<'PY'
> """Keyboard and mouse review of vertical scanner artifacts."""
>
> import os
> from pathlib import Path
>
> import cv2
> from PySide6.QtCore import QRect, Qt, QTimer
> from PySide6.QtGui import QColor, QImage, QPainter, QShortcut
> from PySide6.QtWidgets import (
>     QAbstractScrollArea, QApplication, QHBoxLayout, QLabel, QMessageBox,
>     QPushButton, QVBoxLayout, QWidget,
> )
>
>
> def page_columns(run):
>     # Several nearby lines on one page can belong to the same run.
>     columns = {}
>     for d in sorted(run.detections, key=lambda d: d["page_num"]):
>         path = Path(d["filename"])
>         left, right = int(d["x_start"]), int(d["x_end"]) + 1
>         if path in columns:
>             _, start, end = columns[path]
>             left, right = min(left, start), max(right, end)
>         label = str(d["page_num"]) + ("*" if d["recovered"] else "")
>         columns[path] = label, left, right
>     return columns
>
>
> def read_strip(path, left, right):
>     image = cv2.imread(str(path), cv2.IMREAD_COLOR)
>     if image is None:
>         return QImage()
>     crop = image[:, max(0, left - 10):right + 10].copy()
>     h, w, _ = crop.shape
>     return QImage(crop.data, w, h, crop.strides[0], QImage.Format_BGR888).copy()
>
>
> class Strips(QAbstractScrollArea):
>     """Keep page numbers visible while panning through full-resolution scans."""
>
>     def __init__(self):
>         super().__init__()
>         self.columns = []
>         self.images = {}
>         self.pitch = 48
>         self.header = self.fontMetrics().height() + 12
>         self.loader = QTimer(self)
>         self.loader.setSingleShot(True)
>         self.loader.timeout.connect(self.load_next)
>
>     def set_run(self, run):
>         self.columns = list(page_columns(run).items())
>         self.images.clear()
>         self.pitch = max(max(self.fontMetrics().horizontalAdvance(label) + 12,
>                              right - left + 28)
>                          for _, (label, left, right) in self.columns)
>         self.horizontalScrollBar().setSingleStep(self.pitch)
>         self.verticalScrollBar().setSingleStep(80)
>         for bar in (self.horizontalScrollBar(), self.verticalScrollBar()):
>             bar.setValue(0)
>         self.update_ranges()
>         self.viewport().update()
>
>     def update_ranges(self):
>         height = max((image.height() for image in self.images.values()), default=0)
>         for bar, size, visible in (
>             (self.horizontalScrollBar(), len(self.columns) * self.pitch, self.viewport().width()),
>             (self.verticalScrollBar(), height, self.viewport().height() - self.header),
>         ):
>             bar.setPageStep(max(1, visible))
>             bar.setRange(0, max(0, size - visible))
>
>     def resizeEvent(self, event):
>         super().resizeEvent(event)
>         self.update_ranges()
>
>     def visible_columns(self):
>         x = self.horizontalScrollBar().value()
>         end = (x + self.viewport().width() + self.pitch - 1) // self.pitch
>         return range(x // self.pitch, min(end, len(self.columns)))
>
>     def load_next(self):
>         # Decode only visible pages, retaining just the strips between repaints.
>         for i in self.visible_columns():
>             if i not in self.images:
>                 path, (_, left, right) = self.columns[i]
>                 self.images[i] = read_strip(path, left, right)
>                 self.update_ranges()
>                 self.viewport().update()
>                 break
>
>     def paintEvent(self, event):
>         painter = QPainter(self.viewport())
>         painter.fillRect(self.viewport().rect(), QColor("#25282c"))
>         for i in self.visible_columns():
>             x = i * self.pitch - self.horizontalScrollBar().value()
>             label = self.columns[i][1][0]
>             painter.setPen(QColor("#ffce78" if label.endswith("*") else "#ffffff"))
>             painter.drawText(QRect(x, 0, self.pitch, self.header), Qt.AlignCenter, label)
>             image = self.images.get(i)
>             if image is None:
>                 self.loader.start(0)
>             elif image.isNull():
>                 painter.drawText(x + 4, self.header + 20, "Error")
>             else:
>                 painter.save()
>                 painter.setClipRect(0, self.header, self.viewport().width(), self.viewport().height())
>                 painter.drawImage(x + (self.pitch - image.width()) // 2,
>                                   self.header - self.verticalScrollBar().value(), image)
>                 painter.restore()
>
>     def wheelEvent(self, event):
>         delta = event.angleDelta()
>         horizontal = self.horizontalScrollBar()
>         bar = horizontal if horizontal.maximum() and not event.modifiers() & Qt.ShiftModifier else self.verticalScrollBar()
>         amount = delta.x() or delta.y()
>         bar.setValue(bar.value() - round(amount * bar.singleStep() / 120))
>         event.accept()
>
>
> def trash_files(paths):
>     # A same-directory hard link fails atomically if the name is taken.
>     # Check the whole batch first so known conflicts leave all scans in place.
>     moves = [(p, p.parent / "trash" / p.name) for p in sorted(paths)]
>     for source, target in moves:
>         if not source.is_file():
>             raise FileNotFoundError(str(source))
>         if os.path.lexists(target):
>             raise FileExistsError(f"Already exists: {target}")
>     for source, target in moves:
>         target.parent.mkdir(exist_ok=True)
>         source.link_to if False else os.link(source, target, follow_symlinks=False)
>         source.unlink()
>         print(f"{source} -> {target}")
>
>
> class Review(QWidget):
>     def __init__(self, runs):
>         super().__init__()
>         self.setWindowTitle("Scanner artifact review")
>         self.runs = runs
>         self.decisions = ["Unreviewed"] * len(runs)
>         self.info = QLabel()
>         self.strips = Strips()
>         layout = QVBoxLayout(self)
>         layout.addWidget(self.info)
>         layout.addWidget(self.strips)
>         layout.addWidget(QLabel(
>             "* Weak match     Wheel / ← → across pages     Shift+wheel / ↑ ↓ vertically     PgUp / PgDown by screen"
>         ))
>         buttons = QHBoxLayout()
>         layout.addLayout(buttons)
>         for label, key, action in (
>             ("Previous", "P", lambda: self.show_run(self.index - 1)),
>             ("Next", "N", lambda: self.show_run(self.index + 1)),
>             ("Good", "G", lambda: self.classify("Good")),
>             ("Broken", "B", lambda: self.classify("Broken")),
>             ("Clear", "U", lambda: self.classify("Unreviewed")),
>             ("Apply & close", "Ctrl+Return", self.apply),
>         ):
>             button = QPushButton(f"{label.replace('&', '&&')} ({key})")
>             button.clicked.connect(action)
>             buttons.addWidget(button)
>             QShortcut(key, self, activated=action)
>         self.summary = QLabel()
>         layout.addWidget(self.summary)
>         self.show_run(0)
>
>     def broken_files(self):
>         return {Path(path) for run, decision in zip(self.runs, self.decisions)
>                 if decision == "Broken" for path in run.filenames}
>
>     def show_run(self, index):
>         self.index = index % len(self.runs)
>         run = self.runs[self.index]
>         parity = "Odd" if run.pages[0] % 2 else "Even"
>         self.info.setText(
>             f"Run {self.index + 1} of {len(self.runs)}    •    {parity} pages    •    "
>             f"{len(set(run.filenames))} scans    •    x ≈ {run.median_x:g} px    •    "
>             f"{self.decisions[self.index]}"
>         )
>         self.summary.setText(
>             f"{self.decisions.count('Unreviewed')} unreviewed    •    "
>             f"{len(self.broken_files())} scans marked for trash    •    "
>             "A broken run takes priority on shared pages."
>         )
>         self.strips.set_run(run)
>         self.strips.setFocus()
>
>     def classify(self, decision):
>         self.decisions[self.index] = decision
>         if decision != "Unreviewed":
>             for offset in range(1, len(self.runs)):
>                 index = (self.index + offset) % len(self.runs)
>                 if self.decisions[index] == "Unreviewed":
>                     self.show_run(index)
>                     return
>         self.show_run(self.index)
>
>     def apply(self):
>         paths = self.broken_files()
>         if paths:
>             answer = QMessageBox.question(
>                 self, "Apply review",
>                 f"Move {len(paths)} scans to trash/ beside the originals?\n"
>                 "This includes every page in any broken run.",
>                 QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel,
>             )
>             if answer != QMessageBox.Yes:
>                 return
>             try:
>                 trash_files(paths)
>             except OSError as error:
>                 QMessageBox.critical(self, "Move failed", f"{error}\nCheck the terminal for completed moves.")
>                 return
>         self.decisions.clear()
>         self.close()
>
>     def closeEvent(self, event):
>         if self.broken_files() and QMessageBox.question(
>             self, "Discard review", "Close without moving any marked scans?",
>             QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Cancel,
>         ) != QMessageBox.Discard:
>             event.ignore()
>
>
> def review(runs):
>     app = QApplication([])
>     window = Review(runs)
>     window.showMaximized()
>     app.exec()
> PY
> sed -i 's/source.link_to if False else os.link/os.link/' src/epub_fxl_scanner/artifact_review.py`
>
> </details>
>
> The viewer now loads visible strips on demand and keeps page numbers in view as you scroll. I’ll test the keyboard and mouse controls offscreen with synthetic TIFFs, including overlapping runs and a pre-existing file in `trash/`.
>
> <details><summary>Ran 4 commands</summary>
>
> - Ran `cat > tests/test_artifact_review.py <<'PY'
> import os
> from pathlib import Path
> import sys
> from tempfile import TemporaryDirectory
> from types import SimpleNamespace
> import unittest
> from unittest.mock import patch
>
> os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
> sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
>
> import cv2
> import numpy as np
> from PySide6.QtCore import Qt
> from PySide6.QtTest import QTest
> from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton
>
> from epub_fxl_scanner.artifact_review import Review, read_strip, trash_files
>
>
> def run(paths):
>     pages = [int(p.stem) for p in paths]
>     return SimpleNamespace(
>         filenames=paths, pages=pages, median_x=15,
>         detections=[dict(filename=p, page_num=int(p.stem), x_start=15,
>                          x_end=15, recovered=i == 1) for i, p in enumerate(paths)],
>     )
>
>
> class ReviewTest(unittest.TestCase):
>     @classmethod
>     def setUpClass(cls):
>         cls.app = QApplication.instance() or QApplication([])
>
>     def setUp(self):
>         directory = TemporaryDirectory()
>         self.addCleanup(directory.cleanup)
>         self.paths = [Path(directory.name) / f"{n:03}.tiff" for n in range(1, 82, 2)]
>         image = np.full((1500, 40, 3), 255, np.uint8)
>         image[1200:, 15] = (0, 0, 255)
>         for path in self.paths:
>             cv2.imwrite(str(path), image)
>
>     def test_strip(self):
>         strip = read_strip(self.paths[0], 15, 16)
>         self.assertEqual((strip.width(), strip.height()), (21, 1500))
>         self.assertEqual(strip.pixelColor(10, 1250).name(), "#ff0000")
>         self.assertEqual(read_strip(self.paths[0], 0, 1).width(), 11)
>
>     def test_review(self):
>         a, b, c = self.paths[:3]
>         window = Review([run(self.paths), run([a, b]), run([b, c])])
>         window.show()
>         QTest.qWait(100)
>         strips = window.strips
>         QTest.keyClick(strips, Qt.Key_Right)
>         QTest.keyClick(strips, Qt.Key_Down)
>         self.assertGreater(strips.horizontalScrollBar().value(), 0)
>         self.assertGreater(strips.verticalScrollBar().value(), 0)
>         QTest.keyClick(strips, Qt.Key_B)
>         QTest.keyClick(strips, Qt.Key_P)
>         QTest.keyClick(strips, Qt.Key_G)
>         self.assertEqual(window.index, 1)
>         next(btn for btn in window.findChildren(QPushButton) if btn.text().startswith("Broken")).click()
>         QTest.keyClick(strips, Qt.Key_G)
>         self.assertEqual(window.broken_files(), {a, b})
>         self.assertTrue(a.exists())
>         with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
>             QTest.keyClick(strips, Qt.Key_Return, Qt.ControlModifier)
>         for path in (a, b):
>             self.assertFalse(path.exists())
>             self.assertTrue((path.parent / "trash" / path.name).exists())
>         self.assertTrue(c.exists())
>
>     def test_conflict(self):
>         a, b = self.paths[:2]
>         target = b.parent / "trash" / b.name
>         target.parent.mkdir()
>         target.write_bytes(b"old")
>         with self.assertRaises(FileExistsError):
>             trash_files({a, b})
>         self.assertTrue(a.exists() and b.exists())
>         self.assertEqual(target.read_bytes(), b"old")
> PY
> /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python tests/test_artifact_review.py; git diff --stat; /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python bin/042*py --gui --help`
> - Ran `/nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python -u tests/test_artifact_review.py -v; git diff --stat; /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python bin/042*py --gui --help`
> - Ran `/nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python -m unittest discover -s tests -p test_artifact_review.py -v; sed -n '402,434p;818,842p' bin/042*py`
> - Ran `sed -n '351,364p' bin/042*py; sed -i 's/QTest.qWait(100)/QTest.qWaitForWindowExposed(window)\n        for _ in range(100):\n            QTest.qWait(10)\n            if window.strips.images:\n                break/' tests/test_artifact_review.py; /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python -m unittest discover -s tests -p test_artifact_review.py -v`
>
> </details>
>
> The offscreen tests passed for scrolling, changing a decision, moving shared pages once, and protecting existing trash files. I also checked the detector’s cutoff. It still requires a median line height of 80%, so short artifacts can be missed before review. I’m leaving detection unchanged for this GUI addition.
>
> <details><summary>Ran a command</summary>
>
> - Ran `python - <<'PY'
> p='src/epub_fxl_scanner/artifact_review.py'
> s=open(p).read().replace('        self.info = QLabel()', '        self.index = None\n        self.info = QLabel()').replace('        self.index = index % len(self.runs)', '        previous = self.index\n        self.index = index % len(self.runs)').replace('        self.strips.set_run(run)','        if previous != self.index:\n            self.strips.set_run(run)').replace('        bar = horizontal if horizontal.maximum() and not event.modifiers() & Qt.ShiftModifier else self.verticalScrollBar()','        across = horizontal.maximum() and not (event.modifiers() & Qt.ShiftModifier)\n        bar = horizontal if across else self.verticalScrollBar()').replace('        if not source.is_file():','        if not source.is_file():')
> open(p,'w').write(s)
> p='tests/test_artifact_review.py'
> s=open(p).read().replace('from PySide6.QtCore import Qt','from PySide6.QtCore import QPoint, QPointF, Qt\nfrom PySide6.QtGui import QWheelEvent').replace('        QTest.keyClick(strips, Qt.Key_B)','''        before = strips.horizontalScrollBar().value()
>         wheel = QWheelEvent(QPointF(), QPointF(), QPoint(), QPoint(0, -120),
>                             Qt.NoButton, Qt.NoModifier, Qt.ScrollUpdate, False)
>         QApplication.sendEvent(strips.viewport(), wheel)
>         self.assertGreater(strips.horizontalScrollBar().value(), before)
>         QTest.keyClick(strips, Qt.Key_B)''')
> open(p,'w').write(s)
> PY
> /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python -m unittest discover -s tests -p 'test_*review.py' -v; git diff --check; git status --short | grep -E '042-find-broken-scans.py$|artifact_review'`
>
> </details>
</details>

Implemented `--gui` in `bin/042-find-broken-scans.py` using PySide6, like the 040 scan viewer.

```bash
bin/042-find-broken-scans.py --gui
```

The GUI displays each artifact run as side-by-side, full-resolution color strips with 10 pixels of surrounding context on each side. Weak detections are marked with an asterisk.

### Keyboard controls

| Key | Action |
|---|---|
| `G` | Mark run as good |
| `B` | Mark run as broken |
| `U` | Clear classification |
| `P` / `N` | Previous / next run |
| `←` / `→` | Scroll horizontally |
| `↑` / `↓` | Scroll vertically |
| `PgUp` / `PgDown` | Scroll by screen |
| `Ctrl+Enter` | Apply decisions and close |

Mouse buttons and wheel scrolling are supported too.

Classification automatically advances to the next unreviewed run. **File moves are deferred until you confirm**, allowing you to revise decisions. Broken scans move into their original directory’s `trash/` subdirectory. Existing trash files are protected against overwriting.

Without `--gui`, the existing workflow remains unchanged.

All three new automated tests passed using synthetic TIFFs and an offscreen GUI. I haven't tested the viewer interactively with real scans yet. The detection algorithm remains unchanged, including its limitations with short artifacts.
