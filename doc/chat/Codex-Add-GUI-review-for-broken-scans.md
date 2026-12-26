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

> nice!
>
> what i do not like is the vertical scrolling of the page height. i do like how the page images are rendered with 100% zoom, but the "overflow height" should not make the user have to scroll to see the full page height... instead, the "overflow height" should wrap horizontally, so the whole artifact line "flows" like text, but instead of "left to right, top to bottom" (as with LTR text flow), the artifact lines should "flow" "top to bottom, left to right" (i hope you know what i mean). so the only scrolling here should be horizontal scrolling, so the user can inspect the full artifact run with only one scroll (from left to right).
>
> the hotkeys should be simpler. lets just use the arrow keys:
>
> - arrow left = previous
> - arrow right = next
> - arrow up = good ("thumb up")
> - arrow down = bad ("thumb down")
> - backspace (?) = clear
>
> your hotkey "Ctrl+Return" for "apply and close" is good

<details><summary>4 previous messages</summary>

> I’ll wrap each strip into screen-height columns, keep the columns for each page together, and switch to your arrow-key controls. I’ll use the wheel and scrollbar for horizontal scrolling and keep a keyboard option for it too.
>
> <details><summary>Explored 2 files, ran 4 commands</summary>
>
> <details><summary>Explored 2 files</summary>
>
> - Read `./src/epub_fxl_scanner/artifact_review.py`
> - Read `./tests/test_artifact_review.py`
>
> </details>
>
> - Ran `grep -n 'detect_page(\|detect_vertical_lines(\|make_detection(\|json.dump' bin/042*py; git status --short | grep -E 'artifact_review|042-find-broken-scans.py$'`
>
> - Ran `sed -n '113,173p;320,345p' bin/042*py; ls tests | grep artifact; grep -n 'artifact_review' bin/042*py`
>
> - Ran `sed -n '55,94p' bin/042*py; head -35 tests/test_artifact_review.py; ls tests | grep broken`
>
> - Ran `python - <<'PY'
> p='bin/042-find-broken-scans.py'
> s=open(p).read().replace('    return detect_vertical_lines(image, threshold)','''    detections = detect_vertical_lines(image, threshold)
>     for detection in detections:
>         detection["page_height"] = image.shape[0]
>     return detections''')
> open(p,'w').write(s)
> p='src/epub_fxl_scanner/artifact_review.py'
> s=open(p).read().replace('_, start, end = columns[path]','_, start, end, _ = columns[path]').replace('columns[path] = label, left, right','columns[path] = label, left, right, d["page_height"]').replace('Keep page numbers visible while panning through full-resolution scans.','Wrap each full-resolution strip down the viewport and then to the right.').replace('        self.pitch = 48','''        self.groups = []
>         self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
>         for key, direction in (("PgUp", -1), ("PgDown", 1)):
>             QShortcut(key, self, activated=lambda step=direction: self.scroll_screen(step))''')
> s=s[:s.index('        self.pitch = max')]+'''        self.horizontalScrollBar().setValue(0)
>         self.update_ranges()
>         self.viewport().update()
>
>     def scroll_screen(self, direction):
>         bar = self.horizontalScrollBar()
>         bar.setValue(bar.value() + direction * bar.pageStep())
>
>     def update_ranges(self):
>         # Detection already read the page dimensions. Reserve the exact space
>         # before decoding visible strips so the scrollbar stays stable.
>         self.rows = max(1, self.viewport().height() - self.header)
>         self.groups = []
>         x = 0
>         for _, (label, left, right, height) in self.columns:
>             count = (height + self.rows - 1) // self.rows
>             pitch = right - left + 20 + 3
>             width = max(count * pitch, self.fontMetrics().horizontalAdvance(label)) + 12
>             self.groups.append((x, width, count, pitch))
>             x += width
>         bar = self.horizontalScrollBar()
>         bar.setSingleStep(72)
>         bar.setPageStep(self.viewport().width())
>         bar.setRange(0, max(0, x - self.viewport().width()))
>
>     def resizeEvent(self, event):
>         super().resizeEvent(event)
>         self.update_ranges()
>
>     def visible_columns(self):
>         start = self.horizontalScrollBar().value()
>         for i, (x, width, _, _) in enumerate(self.groups):
>             if x >= start + self.viewport().width():
>                 break
>             if x + width > start:
>                 yield i
>
>     def load_next(self):
>         for i in self.visible_columns():
>             if i not in self.images:
>                 path, (_, left, right, _) = self.columns[i]
>                 self.images[i] = read_strip(path, left, right)
>                 self.viewport().update()
>                 break
>
>     def paintEvent(self, event):
>         painter = QPainter(self.viewport())
>         painter.fillRect(self.viewport().rect(), QColor("#25282c"))
>         for i in self.visible_columns():
>             x, width, count, pitch = self.groups[i]
>             x -= self.horizontalScrollBar().value()
>             label = self.columns[i][1][0]
>             painter.setPen(QColor("#ffce78" if label.endswith("*") else "#ffffff"))
>             painter.drawText(QRect(x, 0, width, self.header), Qt.AlignCenter, label)
>             image = self.images.get(i)
>             if image is None:
>                 self.loader.start(0)
>             elif image.isNull():
>                 painter.drawText(x + 4, self.header + 20, "Error")
>             else:
>                 x += (width - (count - 1) * pitch - image.width()) // 2
>                 for part in range(count):
>                     y = part * self.rows
>                     rows = min(self.rows, image.height() - y)
>                     painter.drawImage(x + part * pitch, self.header, image,
>                                       0, y, image.width(), rows)
>
>     def wheelEvent(self, event):
>         bar = self.horizontalScrollBar()
>         pixels = event.pixelDelta()
>         delta = event.angleDelta()
>         distance = pixels.x() or pixels.y() or round(
>             (delta.x() or delta.y()) * bar.singleStep() / 120
>         )
>         bar.setValue(bar.value() - distance)
>         event.accept()
>
>
> '''+s[s.index('def trash_files'):]
> s=s.replace('Wheel / ← → across pages     Shift+wheel / ↑ ↓ vertically     PgUp / PgDown by screen','Read down, then right     Scroll horizontally with wheel or PgUp / PgDown')
> for a,b in zip('PNGBU',['Left','Right','Up','Down','Backspace']):
>     s=s.replace(f'", "{a}", lambda',f'", "{b}", lambda')
> s=s.replace('            QShortcut(key, self, activated=action)','            shortcut = QShortcut(key, self, activated=action)\n            shortcut.setAutoRepeat(key in ("Left", "Right"))')
> open(p,'w').write(s)
> p='tests/test_artifact_review.py'
> s=open(p).read().replace('x_end=15, recovered','x_end=15, page_height=1500, recovered')
> s=s.replace('        QTest.keyClick(strips, Qt.Key_Right)\n        QTest.keyClick(strips, Qt.Key_Down)','''        self.assertEqual(strips.verticalScrollBar().maximum(), 0)
>         self.assertGreater(strips.groups[0][2], 1)
>         for height in (420, 610):
>             window.resize(900, height)
>             self.app.processEvents()
>             view = strips.viewport().grab().toImage()
>             _, width, count, pitch = strips.groups[0]
>             x = (width - (count - 1) * pitch - 21) // 2 + 10
>             for row in range(1500):
>                 part, offset = divmod(row, strips.rows)
>                 color = view.pixelColor(x + part * pitch, strips.header + offset)
>                 self.assertEqual(color.name(), "#ff0000" if row >= 1200 else "#ffffff")
>         QTest.keyClick(strips, Qt.Key_PageDown)''').replace('        self.assertGreater(strips.verticalScrollBar().value(), 0)','        QTest.keyClick(strips, Qt.Key_PageUp)\n        self.assertEqual(strips.horizontalScrollBar().value(), 0)')
> s=s.replace('Qt.Key_B)','Qt.Key_Down)').replace('Qt.Key_P)','Qt.Key_Left)').replace('Qt.Key_G)','Qt.Key_Up)').replace('        QTest.keyClick(strips, Qt.Key_Left)','''        self.assertEqual(window.index, 1)
>         QTest.keyClick(strips, Qt.Key_Right)
>         self.assertEqual(window.index, 2)
>         QTest.keyClick(strips, Qt.Key_Left)
>         QTest.keyClick(strips, Qt.Key_Left)
>         QTest.keyClick(strips, Qt.Key_Backspace)
>         self.assertEqual(window.decisions[0], "Unreviewed")''')
> open(p,'w').write(s)
> PY
> /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python -m unittest discover -s tests -p test_artifact_review.py -v; git diff --check`
>
> </details>
>
> The wrapped layout and shortcuts passed the offscreen tests. I checked every row of a 1,500-pixel test strip at two window heights, including the final partial column. I also disabled key repeat for classification so holding an arrow won’t mark several runs by accident.
>
> <details><summary>Ran a command</summary>
>
> - Ran `git diff --stat; grep -lE '042-find|artifact_review' tests/*.py; /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python bin/042*py --help | head`
>
> </details>
</details>

Implemented both changes.

**Artifact strips now wrap vertically into adjacent columns**, preserving 100% zoom. Read from top to bottom, then continue in the next column to the right. Resizing the window automatically recalculates the wrapping.

Only horizontal scrolling remains, using the mouse wheel, scrollbar, or `PgUp` / `PgDown`.

### New keyboard controls

| Key | Action |
|---|---|
| `←` | Previous run |
| `→` | Next run |
| `↑` | Good 👍 |
| `↓` | Broken 👎 |
| `Backspace` | Clear classification |
| `Ctrl+Return` | Apply and close |

Classification still automatically advances to the next unreviewed run.

All three automated tests passed, including pixel-by-pixel verification of the wrapped strips at two window heights.

> better, but currently the GUI is wasting lots of space between the strips of different pages. expected: the end of the strip from page N should be "connected" directly to the start of the strip from page (N + 2) (the next page with the same parity).
>
> also the solid perfect-white rectangles at the scanner bottom edge should be cropped away (they contain zero useful information), so the scrips should contain only the book page (about 90% of the scanned image height) plus the midgray scanner background (about 5% of the scanned image height)
>
> similar to the solid perfect-white rectangles at the scanner bottom edge, we should compress the cropped artifact strips by removing height-ranges which are solid perfect-white rectangles (where only the page background is visible, no page content, no scanner artifact) (also these areas contain zero useful information) (we should compress such white rectangles to a height of 10 pixels)

<details><summary>4 previous messages</summary>

> I’ll make the strips flow continuously across page boundaries, remove trailing scanner white, and compress long white gaps. I’ll check the pixel values across the whole strip so faint or colored marks survive.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `head -145 src/epub_fxl_scanner/artifact_review.py; head -105 tests/test_artifact_review.py; sed -n '83,113p;167,179p' bin/042*py; git status --short | grep -E 'artifact_review|042-find-broken-scans.py$'`
> - Ran `git diff tests/test_artifact_review.py; grep -n 'Weak match' src/epub_fxl_scanner/artifact_review.py`
> - Ran `python - <<'PY'
> p='bin/042-find-broken-scans.py'
> s=open(p).read().replace('''    detections = detect_vertical_lines(image, threshold)
>     for detection in detections:
>         detection["page_height"] = image.shape[0]
>     return detections''','''    return detect_vertical_lines(image, threshold)''')
> open(p,'w').write(s)
> p='src/epub_fxl_scanner/artifact_review.py'
> s=open(p).read().replace('import cv2','import cv2\nimport numpy as np').replace('_, start, end, _ =','_, start, end =').replace('label, left, right, d["page_height"]','label, left, right')
> s=s.replace('    crop = image[:, max(0, left - 10):right + 10].copy()', '''    crop = image[:, max(0, left - 10):right + 10]
>     # Only skip rows that are exactly white across every channel of the strip.
>     # Keep up to ten rows per gap, and none of the trailing scanner padding.
>     ink = np.flatnonzero(np.any(crop != 255, axis=(1, 2)))
>     if not ink.size:
>         return QImage()
>     crop = crop[:ink[-1] + 1]
>     keep = np.ones(len(crop), dtype=bool)
>     for start, end in zip(np.r_[0, ink[:-1] + 1], ink):
>         if end - start > 10:
>             keep[start + 10:end] = False
>     crop = crop[keep]''')
> s=s.replace('        self.images = {}\n        self.groups = []','''        self.images = []
>         self.total_rows = 0
>         self.pitch = 32
>         self.setMouseTracking(True)''')
> s=s.replace('        self.images.clear()','''        self.images.clear()
>         self.total_rows = 0
>         self.pitch = max(max(self.fontMetrics().horizontalAdvance(label) + 4,
>                              right - left + 24)
>                          for _, (label, left, right) in self.columns)
>         self.loader.start(0)''')
> a=s.index('        # Detection already')
> b=s.index('    def wheelEvent',a)
> s=s[:a]+'''        self.rows = max(1, self.viewport().height() - self.header)
>         count = (self.total_rows + self.rows - 1) // self.rows
>         bar = self.horizontalScrollBar()
>         bar.setSingleStep(self.pitch * 3)
>         bar.setPageStep(self.viewport().width())
>         bar.setRange(0, max(0, count * self.pitch - self.viewport().width()))
>
>     def resizeEvent(self, event):
>         super().resizeEvent(event)
>         self.update_ranges()
>
>     def load_next(self):
>         # Append in page order so compression never shifts strips already shown.
>         path, (_, left, right) = self.columns[len(self.images)]
>         image = read_strip(path, left, right)
>         self.images.append((self.total_rows, image))
>         self.total_rows += image.height() if not image.isNull() else self.header
>         self.update_ranges()
>         self.viewport().update()
>         if len(self.images) < len(self.columns):
>             self.loader.start(0)
>
>     def mouseMoveEvent(self, event):
>         x = int(event.position().x()) + self.horizontalScrollBar().value()
>         row = x // self.pitch * self.rows + max(0, int(event.position().y()) - self.header)
>         tip = ""
>         if row < self.total_rows:
>             for i, (start, _) in enumerate(self.images):
>                 if start > row:
>                     break
>                 tip = str(self.columns[i][0])
>         self.viewport().setToolTip(tip)
>
>     def paintEvent(self, event):
>         painter = QPainter(self.viewport())
>         painter.fillRect(self.viewport().rect(), QColor("#25282c"))
>         scroll = self.horizontalScrollBar().value()
>         for i, (start, image) in enumerate(self.images):
>             label = self.columns[i][1][0]
>             painter.setPen(QColor("#ffce78" if label.endswith("*") else "#ffffff"))
>             height = image.height() if not image.isNull() else self.header
>             source = 0
>             while source < height:
>                 column, offset = divmod(start + source, self.rows)
>                 x = column * self.pitch - scroll
>                 if x >= self.viewport().width():
>                     return
>                 rows = min(self.rows - offset, height - source)
>                 if x + self.pitch > 0:
>                     y = self.header + offset
>                     if offset == 0:
>                         painter.drawText(QRect(x, 0, self.pitch, self.header), Qt.AlignCenter, label)
>                     if source == 0:
>                         # Mark the page boundary in the gutter, outside the scan.
>                         painter.fillRect(x, y, 2, min(rows, 8), painter.pen().color())
>                     if image.isNull():
>                         painter.drawText(QRect(x, y, self.pitch, rows), Qt.AlignCenter, "?")
>                     else:
>                         painter.drawImage(x + (self.pitch - image.width()) // 2, y,
>                                           image, 0, source, image.width(), rows)
>                 source += rows
>         if len(self.images) < len(self.columns):
>             painter.setPen(Qt.white)
>             painter.drawText(self.viewport().rect(), Qt.AlignRight | Qt.AlignTop,
>                              f"Loading {len(self.images)}/{len(self.columns)}")
>
> '''+s[b:]
> open(p,'w').write(s)
> PY`
>
> </details>
>
> The viewer now uses one continuous row count for the whole run, so the next page starts immediately after the previous one. I’ll test the joins after resizing and check that even a single pixel one shade below white keeps its row.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `python - <<'PY'
> p='src/epub_fxl_scanner/artifact_review.py'
> s=open(p).read().replace('    if image is None:\n        return QImage()', '    if image is None:\n        return None')
> s=s.replace('''    keep = np.ones(len(crop), dtype=bool)
>     for start, end in zip(np.r_[0, ink[:-1] + 1], ink):
>         if end - start > 10:
>             keep[start + 10:end] = False
>     crop = crop[keep]''','''    previous = np.full(len(crop), -1, dtype=np.intp)
>     previous[ink] = ink
>     keep = np.arange(len(crop)) - np.maximum.accumulate(previous) <= 10
>     crop = crop[keep]''').replace('if not image.isNull() else self.header','if image is not None else self.header').replace('if image.isNull():','if image is None:')
> s=s.replace('        self.setMouseTracking(True)','        self.setMouseTracking(True)\n        self.progress = QLabel()').replace('        self.loader.start(0)\n        self.horizontal','        self.progress.setText("Loading…")\n        self.loader.start(0)\n        self.horizontal')
> s=s.replace('            self.loader.start(0)\n\n    def mouseMoveEvent','''            self.progress.setText(f"Loading {len(self.images)}/{len(self.columns)}")
>             self.loader.start(0)
>         else:
>             self.progress.setText("" if self.total_rows else "All strips are white")
>
>     def mouseMoveEvent''')
> a=s.index('        if len(self.images) < len(self.columns):',s.index('    def paintEvent'))
> b=s.index('    def wheelEvent',a)
> s=s[:a]+'\n'+s[b:]
> s=s.replace('        layout.addWidget(self.info)','''        heading = QHBoxLayout()
>         heading.addWidget(self.info, 1)
>         heading.addWidget(self.strips.progress)
>         layout.addLayout(heading)''')
> open(p,'w').write(s)
> p='tests/test_artifact_review.py'
> s=open(p).read().replace('page_height=1500, ','').replace('        image[1200:, 15]', '        image[:, 15] = (254, 255, 255)\n        image[1200:, 15]')
> s=s.replace('    def test_review(self):','''    def test_white_gaps_and_padding(self):
>         image = np.full((200, 40, 3), 255, np.uint8)
>         image[25, 5, 0] = 254
>         image[100, 25, 2] = 254
>         image[105:120] = 140
>         image[140:, 0] = 0  # Outside the strip
>         cv2.imwrite(str(self.paths[0]), image)
>         strip = read_strip(self.paths[0], 15, 16)
>         self.assertEqual(strip.height(), 41)
>         self.assertEqual(strip.pixelColor(0, 10).blue(), 254)
>         self.assertEqual(strip.pixelColor(20, 21).red(), 254)
>         self.assertEqual(strip.pixelColor(10, 40).red(), 140)
>         self.assertTrue(read_strip(self.paths[0], 36, 37).isNull() is False)
>
>     def test_review(self):''').replace('        self.assertTrue(read_strip(self.paths[0], 36, 37).isNull() is False)','        image[:] = 255\n        cv2.imwrite(str(self.paths[0]), image)\n        self.assertTrue(read_strip(self.paths[0], 15, 16).isNull())')
> s=s.replace('if window.strips.images:', 'if len(window.strips.images) == len(self.paths):').replace('        self.assertGreater(strips.groups[0][2], 1)','        self.assertEqual(strips.total_rows, 1500 * len(self.paths))')
> a=s.index('            _, width, count, pitch')
> b=s.index('        QTest.keyClick(strips, Qt.Key_PageDown)',a)
> s=s[:a]+'''            x = (strips.pitch - 21) // 2 + 10
>             for row in range(3000):
>                 part, offset = divmod(row, strips.rows)
>                 color = view.pixelColor(x + part * strips.pitch, strips.header + offset)
>                 self.assertEqual(color.name(), "#ff0000" if row % 1500 >= 1200 else "#fffffe")
> '''+s[b:]
> open(p,'w').write(s)
> PY
> /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python -m unittest discover -s tests -p test_artifact_review.py -v; git diff --check`
> - Ran `sed -i '/image\[:, 15\] = (254/i\        image[:, 0] = 128' tests/test_artifact_review.py
> sed -n '30,160p' src/epub_fxl_scanner/artifact_review.py; /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python -m unittest discover -s tests -p test_artifact_review.py -v`
>
> </details>
</details>

Implemented all three changes.

- **Continuous flow** — page N+2 starts immediately where page N ends, without wasting the remaining column height.
- **Scanner padding removal** — trailing pure-white rows are removed completely.
- **Whitespace compression** — consecutive pure-white rows are reduced to at most 10 pixels.

Compression requires every pixel in the strip to be exactly white (`#FFFFFF`), preserving even very faint artifacts and the gray scanner background.

Small gutter markers indicate page boundaries. Hovering over a strip reveals its filename.

All four automated tests passed, including pixel-level checks across page boundaries.

> nice.
>
> but i do not like how the page numbers are repeated like "11 11 11 13 13 13 15 15 15". instead, only the start of a new page should be marked with its page number.
>
> another nitpick: it should be possible to kill the app by entering Ctrl+C in the terminal (we should install a signal handler to kill the Qt app). also the hotkey Ctrl+Q (in the GUI) should quit the app
>
> please add a zoom function, so i can use Ctrl+mousewheel or Ctrl+Plus or Ctrl+Minus to zoom in/out. the zoom steps should be rather large like 100% -> 200% -> 400%

<details><summary>4 previous messages</summary>

> I’ll put each page number beside its start, add doubling and halving zoom steps, and wire up both quit shortcuts. I’ll also test Ctrl+C against a running Qt process.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `cat src/epub_fxl_scanner/artifact_review.py; grep -nE 'pitch|header|rows|view|wheel' tests/test_artifact_review.py; grep -nE 'SIGINT|signal\.' bin/040*py src/epub_fxl_scanner/scan_viewer.py`
> - Ran `python - <<'PY'
> p='src/epub_fxl_scanner/artifact_review.py'
> s=open(p).read().replace('import os\n','import os\nimport signal\n')
> s=s.replace('        self.pitch = 32','''        self.pitch = 32
>         self.zoom = 1
>         self.zoom_label = QLabel("100%")
>         self.wheel_remainder = 0
>         for key in ("Ctrl++", "Ctrl+=", "Ctrl+Shift++"):
>             QShortcut(key, self, activated=lambda: self.change_zoom(1))
>         QShortcut("Ctrl+-", self, activated=lambda: self.change_zoom(-1))''')
> a=s.index('        self.pitch = max(max')
> b=s.index('        self.progress.setText',a)
> s=s[:a]+'''        self.strip_width = max(right - left + 20 for _, (_, left, right) in self.columns)
>         self.label_width = max(self.fontMetrics().horizontalAdvance(label)
>                                for _, (label, _, _) in self.columns)
> '''+s[b:]
> s=s.replace('    def update_ranges(self):\n        self.rows = max(1, self.viewport().height() - self.header)','''    def row_at(self, x, y):
>         column = (x + self.horizontalScrollBar().value()) // self.pitch
>         return column * self.rows + int(max(0, y - self.header) / self.zoom)
>
>     def change_zoom(self, steps, anchor=None):
>         zoom = min(8, max(0.5, self.zoom * 2 ** steps))
>         if zoom == self.zoom:
>             return
>         if anchor is None:
>             anchor = self.viewport().rect().topLeft()
>         row = min(self.row_at(anchor.x(), anchor.y()), max(0, self.total_rows - 1))
>         self.zoom = zoom
>         self.zoom_label.setText(f"{zoom:.0%}")
>         self.update_ranges()
>         self.horizontalScrollBar().setValue(row // self.rows * self.pitch - anchor.x())
>         self.viewport().update()
>
>     def update_ranges(self):
>         if not self.columns:
>             return
>         self.pitch = max(self.label_width, round(self.strip_width * self.zoom)) + 4
>         self.rows = max(1, int((self.viewport().height() - self.header) / self.zoom))''')
> s=s.replace('        x = int(event.position().x()) + self.horizontalScrollBar().value()\n        row = x // self.pitch * self.rows + max(0, int(event.position().y()) - self.header)','        row = self.row_at(int(event.position().x()), int(event.position().y()))')
> s=s.replace('                    y = self.header + offset\n                    if offset == 0:', '''                    y = self.header + round(offset * self.zoom)
>                     bottom = self.header + round((offset + rows) * self.zoom)
>                     if source == 0:''').replace('                    if source == 0:\n                        # Mark','                        # Mark')
> s=s.replace('min(rows, 8)', 'min(bottom - y, 8)').replace('QRect(x, y, self.pitch, rows)', 'QRect(x, y, self.pitch, bottom - y)')
> s=s.replace('''                        painter.drawImage(x + (self.pitch - image.width()) // 2, y,
>                                           image, 0, source, image.width(), rows)''','''                        width = round(image.width() * self.zoom)
>                         target = QRect(x + (self.pitch - width) // 2, y, width, bottom - y)
>                         painter.drawImage(target, image, QRect(0, source, image.width(), rows))''')
> s=s.replace('        distance = pixels.x()', '''        if event.modifiers() & Qt.ControlModifier:
>             self.wheel_remainder += delta.y() or delta.x()
>             steps = int(self.wheel_remainder / 120)
>             self.wheel_remainder -= steps * 120
>             if steps:
>                 self.change_zoom(steps, event.position().toPoint())
>             event.accept()
>             return
>         distance = pixels.x()''')
> s=s.replace('        self.runs = runs','        QShortcut("Ctrl+Q", self, activated=self.close)\n        self.runs = runs').replace('        heading.addWidget(self.strips.progress)','        heading.addWidget(self.strips.progress)\n        heading.addWidget(self.strips.zoom_label)').replace('Scroll horizontally with wheel or PgUp / PgDown','Scroll with wheel or PgUp / PgDown     Zoom with Ctrl+wheel or Ctrl+±')
> s=s.replace('    app.exec()','''    # Let Python dispatch SIGINT even while Qt is idle in its native event loop.
>     heartbeat = QTimer()
>     heartbeat.timeout.connect(lambda: None)
>     heartbeat.start(100)
>     previous = signal.signal(signal.SIGINT, lambda *_: app.exit(130))
>     try:
>         status = app.exec()
>     finally:
>         signal.signal(signal.SIGINT, previous)
>     if status:
>         raise SystemExit(status)''')
> open(p,'w').write(s)
> PY
> /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python -m unittest discover -s tests -p test_artifact_review.py -v`
> - Ran `python - <<'PY'
> p='tests/test_artifact_review.py'
> s=open(p).read().replace('    def test_conflict(self):','''    def test_zoom_labels_and_quit(self):
>         window = Review([run(self.paths[:3])])
>         window.resize(900, 450)
>         window.show()
>         QTest.qWaitForWindowExposed(window)
>         strips = window.strips
>         for _ in range(100):
>             QTest.qWait(10)
>             if len(strips.images) == 3:
>                 break
>         view = strips.viewport().grab().toImage()
>         def has_label(column):
>             return any(view.pixelColor(x, y).name() != "#25282c"
>                        for x in range(column * strips.pitch, (column + 1) * strips.pitch)
>                        for y in range(strips.header))
>         self.assertTrue(has_label(0))
>         self.assertFalse(has_label(1))
>         self.assertTrue(has_label(1500 // strips.rows))
>         QTest.keyClick(strips, Qt.Key_Plus, Qt.ControlModifier)
>         self.assertEqual(strips.zoom, 2)
>         wheel = QWheelEvent(QPointF(), QPointF(), QPoint(), QPoint(0, 120),
>                             Qt.NoButton, Qt.ControlModifier, Qt.ScrollUpdate, False)
>         QApplication.sendEvent(strips.viewport(), wheel)
>         self.assertEqual(strips.zoom, 4)
>         view = strips.viewport().grab().toImage()
>         x = (strips.pitch - 21 * 4) // 2 + 40
>         self.assertEqual([view.pixelColor(x + i, strips.header).name() for i in range(5)],
>                          ["#fffffe"] * 4 + ["#ffffff"])
>         QTest.keyClick(strips, Qt.Key_Minus, Qt.ControlModifier)
>         self.assertEqual(strips.zoom, 2)
>         QTest.keyClick(strips, Qt.Key_Q, Qt.ControlModifier)
>         self.assertFalse(window.isVisible())
>
>     def test_conflict(self):''')
> open(p,'w').write(s)
> PY
> /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python -m unittest discover -s tests -p test_artifact_review.py -v
> QT_QPA_PLATFORM=offscreen PYTHONPATH=src:tests timeout 5 /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python - <<'PY'
> import os, signal, threading
> from test_artifact_review import run
> from pathlib import Path
> from epub_fxl_scanner.artifact_review import review
> threading.Timer(.5, lambda: os.kill(os.getpid(),signal.SIGINT)).start()
> review([run([Path('001.tiff')])])
> PY
> echo "exit status $?"`
>
> </details>
>
> The zoom and quit tests passed, including a real SIGINT sent while Qt was idle. I also found that the strip loader could keep reading files after the window closed. I’ll stop it on close and check that labels stay readable when several short pages start in one column.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `sed -n '95,190p;285,325p' src/epub_fxl_scanner/artifact_review.py; git diff --stat`
> - Ran `python - <<'PY'
> p='src/epub_fxl_scanner/artifact_review.py'
> s=open(p).read().replace('import os\n','from collections import Counter\nimport os\n').replace('        self.header = self.fontMetrics().height() + 12','        self.line_height = self.fontMetrics().height() + 4\n        self.header = self.line_height')
> s=s.replace('        self.rows = max(1, int((self.viewport().height() - self.header) / self.zoom))','''        # Short strips can start in the same column. Stack their labels in order.
>         self.header = self.line_height
>         while True:
>             self.rows = max(1, int((self.viewport().height() - self.header) / self.zoom))
>             starts = Counter(start // self.rows for start, image in self.images
>                              if image is None or not image.isNull())
>             needed = max(starts.values(), default=1) * self.line_height
>             if needed <= self.header or self.rows == 1:
>                 break
>             self.header = needed''')
> s=s.replace('else self.header\n','else self.line_height\n').replace('        scroll = self.horizontalScrollBar().value()','        scroll = self.horizontalScrollBar().value()\n        labels = Counter()').replace('                        painter.drawText(QRect(x, 0, self.pitch, self.header), Qt.AlignCenter, label)','''                        top = labels[column] * self.line_height
>                         labels[column] += 1
>                         painter.drawText(QRect(x, top, self.pitch, self.line_height),
>                                          Qt.AlignCenter, label)''').replace('            event.ignore()\n','            event.ignore()\n        else:\n            self.strips.loader.stop()\n')
> open(p,'w').write(s)
> PY
> /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python -m unittest discover -s tests -p test_artifact_review.py -v; git diff --check`
> - Ran `sed -i 's/self.header = needed/self.header += self.line_height/' src/epub_fxl_scanner/artifact_review.py
> python - <<'PY'
> p='tests/test_artifact_review.py'
> s=open(p).read().replace('    def test_zoom_labels_and_quit(self):','''    def test_short_pages_share_column(self):
>         for path in self.paths[:3]:
>             cv2.imwrite(str(path), np.full((30, 40, 3), 140, np.uint8))
>         window = Review([run(self.paths[:3])])
>         window.resize(900, 450)
>         window.show()
>         QTest.qWaitForWindowExposed(window)
>         strips = window.strips
>         for _ in range(100):
>             QTest.qWait(10)
>             if len(strips.images) == 3:
>                 break
>         self.assertEqual(strips.header, 3 * strips.line_height)
>         self.assertGreater(strips.rows, 90)
>         window.close()
>
>     def test_zoom_labels_and_quit(self):''')
> open(p,'w').write(s)
> PY
> /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python -m unittest discover -s tests -p test_artifact_review.py; git diff --check`
>
> </details>
</details>

Implemented all three changes.

- **Page numbers** appear only where a new page starts.
- **Ctrl+C** in the terminal immediately terminates the GUI.
- **Ctrl+Q** closes the GUI, with a confirmation if broken scans are pending.

### Zoom controls

| Shortcut | Action |
|---|---|
| `Ctrl` + mouse wheel | Zoom in/out |
| `Ctrl` + `+` | Zoom in |
| `Ctrl` + `−` | Zoom out |

Zoom levels are **50% → 100% → 200% → 400% → 800%**. The layout automatically reflows at each zoom level, preserving horizontal-only scrolling.

All six automated tests passed. I also verified that sending SIGINT to the running Qt application terminates it with exit status 130.

> nice.
>
> as an alternative to scrolling (horizontally), i also want to "click and drag/pan" the strips view.
>
> also, hitting the space-bar should start/pause an "autoscroll" of the strips view, like in a video player. the autoscroll should scroll to the end of the strips view and then stop. when the strips view is scrolled to the end, hitting the space-bar restarts the autoscroll of the strips view.

<details><summary>2 previous messages</summary>

> I’ll add left-button drag-to-pan and Space to play or pause. I’ll also check that playback waits for strips still loading and restarts from the left after reaching the end.
>
> <details><summary>Ran 4 commands</summary>
>
> - Ran `grep -nE 'def |loader|scroll|Scroll|Shortcut|progress' src/epub_fxl_scanner/artifact_review.py; head -23 tests/test_artifact_review.py; git status --short | grep artifact`
> - Ran `git diff src/epub_fxl_scanner/artifact_review.py | head -80; sed -n '53,96p;229,267p' src/epub_fxl_scanner/artifact_review.py`
> - Ran `python - <<'PY'
> p='src/epub_fxl_scanner/artifact_review.py'
> s=open(p).read().replace('        self.setMouseTracking(True)','''        self.setMouseTracking(True)
>         self.drag_origin = None
>         self.viewport().setCursor(Qt.OpenHandCursor)
>         self.autoscroll = QTimer(self)
>         self.autoscroll.setInterval(20)
>         self.autoscroll.timeout.connect(self.advance_scroll)
>         self.play_button = QPushButton("Play (Space)")
>         self.play_button.clicked.connect(self.toggle_scroll)
>         QShortcut("Space", self, activated=self.toggle_scroll).setAutoRepeat(False)
>         self.horizontalScrollBar().sliderPressed.connect(self.pause_scroll)''').replace('    def set_run(self, run):','''    def pause_scroll(self):
>         self.autoscroll.stop()
>         self.play_button.setText("Play (Space)")
>
>     def toggle_scroll(self):
>         if self.autoscroll.isActive():
>             self.pause_scroll()
>             return
>         bar = self.horizontalScrollBar()
>         if bar.value() == bar.maximum() and len(self.images) == len(self.columns):
>             if not bar.maximum():
>                 return
>             bar.setValue(0)
>         self.play_button.setText("Pause (Space)")
>         self.autoscroll.start()
>
>     def advance_scroll(self):
>         bar = self.horizontalScrollBar()
>         bar.setValue(bar.value() + 2)
>         # The right edge can still grow while strips are being decoded.
>         if bar.value() == bar.maximum() and len(self.images) == len(self.columns):
>             self.pause_scroll()
>
>     def set_run(self, run):
>         self.pause_scroll()''').replace('    def scroll_screen(self, direction):','    def scroll_screen(self, direction):\n        self.pause_scroll()').replace('    def mouseMoveEvent(self, event):','''    def mousePressEvent(self, event):
>         if event.button() == Qt.LeftButton:
>             self.pause_scroll()
>             self.drag_origin = self.horizontalScrollBar().value() + event.position().x()
>             self.viewport().setCursor(Qt.ClosedHandCursor)
>             event.accept()
>         else:
>             super().mousePressEvent(event)
>
>     def mouseReleaseEvent(self, event):
>         if event.button() == Qt.LeftButton:
>             self.drag_origin = None
>             self.viewport().setCursor(Qt.OpenHandCursor)
>             event.accept()
>         else:
>             super().mouseReleaseEvent(event)
>
>     def mouseMoveEvent(self, event):
>         if self.drag_origin is not None:
>             self.horizontalScrollBar().setValue(round(self.drag_origin - event.position().x()))
>             event.accept()
>             return''').replace('        distance = pixels.x()', '        self.pause_scroll()\n        distance = pixels.x()').replace('        heading.addWidget(self.strips.zoom_label)','        heading.addWidget(self.strips.zoom_label)\n        heading.addWidget(self.strips.play_button)').replace('Scroll with wheel or PgUp / PgDown','Drag, wheel or PgUp / PgDown').replace('            self.strips.loader.stop()', '            self.strips.pause_scroll()\n            self.strips.loader.stop()')
> open(p,'w').write(s)
> p='tests/test_artifact_review.py'
> s=open(p).read().replace('    def test_conflict(self):','''    def test_pan_and_autoscroll(self):
>         window = Review([run(self.paths), run(self.paths[:2])])
>         window.resize(900, 450)
>         window.show()
>         QTest.qWaitForWindowExposed(window)
>         self.addCleanup(window.close)
>         strips = window.strips
>         bar = strips.horizontalScrollBar()
>         for _ in range(100):
>             QTest.qWait(10)
>             if len(strips.images) == len(self.paths):
>                 break
>         QTest.keyClick(strips, Qt.Key_Space)
>         QTest.qWait(100)
>         self.assertGreater(bar.value(), 0)
>         QTest.keyClick(strips, Qt.Key_Space)
>         paused = bar.value()
>         QTest.qWait(60)
>         self.assertEqual(bar.value(), paused)
>         QTest.keyClick(strips, Qt.Key_Space)
>         self.assertEqual(bar.value(), paused)
>         view = strips.viewport()
>         QTest.mousePress(view, Qt.LeftButton, pos=QPoint(300, 100))
>         QTest.mouseMove(view, QPoint(200, 125))
>         QTest.mouseRelease(view, Qt.LeftButton, pos=QPoint(200, 125))
>         self.assertEqual(bar.value(), paused + 100)
>         self.assertFalse(strips.autoscroll.isActive())
>         bar.setValue(bar.maximum() - 1)
>         strips.play_button.click()
>         QTest.qWait(80)
>         self.assertEqual(bar.value(), bar.maximum())
>         self.assertFalse(strips.autoscroll.isActive())
>         QTest.keyClick(strips, Qt.Key_Space)
>         self.assertEqual(bar.value(), 0)
>         self.assertTrue(strips.autoscroll.isActive())
>         QTest.keyClick(strips, Qt.Key_Right)
>         self.assertFalse(strips.autoscroll.isActive())
>
>     def test_conflict(self):''')
> open(p,'w').write(s)
> PY
> /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python -m unittest discover -s tests -p test_artifact_review.py -v; git diff --check`
> - Ran `python - <<'PY'
> p='tests/test_artifact_review.py'
> s=open(p).read().replace('        self.assertFalse(strips.autoscroll.isActive())\n\n    def test_conflict', '''        self.assertFalse(strips.autoscroll.isActive())
>         # A temporary right edge during loading must not stop playback.
>         self.assertEqual(len(strips.images), 0)
>         QTest.keyClick(strips, Qt.Key_Space)
>         strips.advance_scroll()
>         self.assertTrue(strips.autoscroll.isActive())
>         QTest.qWait(100)
>         self.assertFalse(strips.autoscroll.isActive())
>
>     def test_conflict''')
> open(p,'w').write(s)
> PY
> /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python -m unittest discover -s tests -p test_artifact_review.py; git diff --check`
>
> </details>
</details>

Implemented both features.

- **Left-click and drag** to pan horizontally, with a grabbing-hand cursor.
- **Space** to start, pause, or resume autoscrolling.
- Autoscroll stops at the end. Pressing Space again restarts from the beginning.
- Manual scrolling, dragging, or changing runs pauses playback.

I also added a clickable **Play/Pause** button and chose a default scrolling speed of 100 pixels per second.

All seven automated tests passed.

> ok, but the autoscroll should not be a smooth/continuous scroll ("a million small scrolls" which are expensive in terms of CPU time), but the autoscroll should jump "strip by strip", so the first visible strip always has the position X=0

<details><summary>2 previous messages</summary>

> I’ll switch autoscroll to one column per tick and align the left edge to X=0, including after a manual pan and at the final stop.
>
> <details><summary>Explored a file, ran a command</summary>
>
> <details><summary>Explored a file</summary>
>
> - Read `./src/epub_fxl_scanner/artifact_review.py`
>
> </details>
>
> - Ran `python - <<'PY'
> p='src/epub_fxl_scanner/artifact_review.py'
> s=open(p).read().replace('        self.autoscroll.setInterval(20)\n','').replace('        self.play_button.setText("Pause (Space)")','''        # A manual pan may have left the first column partly offscreen.
>         bar.setValue(bar.value() // self.pitch * self.pitch)
>         self.play_button.setText("Pause (Space)")''').replace('bar.value() + 2)', 'bar.value() + self.pitch)').replace('        self.horizontalScrollBar().setValue(row // self.rows * self.pitch - anchor.x())','''        position = row // self.rows * self.pitch - anchor.x()
>         if self.autoscroll.isActive():
>             position = position // self.pitch * self.pitch
>         self.horizontalScrollBar().setValue(position)''').replace('        bar.setRange(0, max(0, count * self.pitch - self.viewport().width()))','''        # Leave room on the right so even the last stop is column-aligned.
>         visible = self.viewport().width() // self.pitch
>         bar.setRange(0, max(0, count - visible) * self.pitch)
>         # One column per tick, keeping the average speed at 100 pixels/s.
>         interval = self.pitch * 10
>         if self.autoscroll.interval() != interval:
>             self.autoscroll.setInterval(interval)''')
> open(p,'w').write(s)
> p='tests/test_artifact_review.py'
> s=open(p).read().replace('        QTest.qWait(100)\n        self.assertGreater(bar.value(), 0)','''        self.assertEqual(strips.autoscroll.interval(), strips.pitch * 10)
>         strips.advance_scroll()
>         self.assertEqual(bar.value(), strips.pitch)
>         strips.advance_scroll()
>         self.assertEqual(bar.value(), 2 * strips.pitch)''').replace('        QTest.qWait(80)\n        self.assertEqual(bar.value(), bar.maximum())','''        self.assertEqual(bar.maximum() % strips.pitch, 0)
>         self.assertEqual(bar.value(), bar.maximum() - strips.pitch)
>         QTest.qWait(strips.autoscroll.interval() + 100)
>         self.assertEqual(bar.value(), bar.maximum())''').replace('        QTest.qWait(100)\n        self.assertFalse(strips.autoscroll.isActive())','''        QTest.qWait(strips.autoscroll.interval() + 100)
>         self.assertFalse(strips.autoscroll.isActive())''')
> open(p,'w').write(s)
> PY
> /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python -m unittest discover -s tests -p test_artifact_review.py -v; git diff --check`
>
> </details>
</details>

Autoscroll now jumps **one whole strip at a time**, keeping the first visible column aligned at X=0, including at the final stop.

The timer interval adapts to the strip width and zoom level, maintaining an average speed of 100 pixels per second with substantially fewer redraws.

Manual dragging remains unrestricted. Resuming autoscroll snaps back to the strip boundary.

All seven tests passed.

> ok, but the autoscroll is too slow. instead of jumping N strips, lets jump from page to page, so each page gets 0.2 seconds (like `self.page_time = 0.2` in `bin/view-pages.py`)

<details><summary>2 previous messages</summary>

> I’ll switch playback to one page every 0.2 seconds, using each page’s actual start after whitespace compression and keeping the left edge aligned to a strip.
>
> <details><summary>Explored a file, a search, ran 2 commands</summary>
>
> <details><summary>Explored a file, a search</summary>
>
> - Read `./src/epub_fxl_scanner/artifact_review.py`
> - Searched for `page_time` in `view-pages.py`
>
> </details>
>
> - Ran `python - <<'PY'
> p='src/epub_fxl_scanner/artifact_review.py'
> s=open(p).read().replace('from collections import Counter','from bisect import bisect_left\nfrom collections import Counter').replace('        self.autoscroll = QTimer(self)','''        self.page_time = 0.2
>         self.playback_page = None
>         self.autoscroll = QTimer(self)
>         self.autoscroll.setInterval(round(self.page_time * 1000))''')
> s=s.replace('        bar.setValue(bar.value() + self.pitch)','''        column = bar.value() // self.pitch
>         # Keep a page cursor because several short pages may share a column.
>         # Resynchronize after panning, zooming, or restarting at the left edge.
>         page = self.playback_page
>         if page is None or self.images[page][0] // self.rows != column:
>             page = bisect_left(self.images, column * self.rows, key=lambda item: item[0])
>             if page == len(self.images) or self.images[page][0] // self.rows > column:
>                 page -= 1
>         if page + 1 < len(self.images):
>             start = self.images[page + 1][0]
>             target = start // self.rows * self.pitch
>             if target > bar.maximum() and len(self.images) < len(self.columns):
>                 return
>             self.playback_page = page + 1
>             bar.setValue(target)
>         elif len(self.images) == len(self.columns):
>             bar.setValue(bar.maximum())''').replace('            bar.setValue(0)\n        # A manual','            bar.setValue(0)\n            self.playback_page = None\n        # A manual').replace('        self.columns = list(page_columns(run).items())','        self.playback_page = None\n        self.columns = list(page_columns(run).items())')
> a=s.index('        # One column per tick')
> b=s.index('    def resizeEvent',a)
> s=s[:a]+'\n'+s[b:]
> open(p,'w').write(s)
> p='tests/test_artifact_review.py'
> s=open(p).read().replace('self.assertEqual(strips.autoscroll.interval(), strips.pitch * 10)','self.assertEqual(strips.autoscroll.interval(), 200)').replace('self.assertEqual(bar.value(), strips.pitch)','self.assertEqual(bar.value(), (1500 // strips.rows) * strips.pitch)').replace('self.assertEqual(bar.value(), 2 * strips.pitch)','self.assertEqual(bar.value(), (3000 // strips.rows) * strips.pitch)')
> open(p,'w').write(s)
> PY
> /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python -m unittest discover -s tests -p test_artifact_review.py -v; git diff --check`
>
> - Ran `python - <<'PY'
> p='tests/test_artifact_review.py'
> s=open(p).read().replace('    def test_pan_and_autoscroll(self):','''    def test_playback_uses_compressed_page_starts(self):
>         for path in self.paths[:2]:
>             image = np.full((1500, 40, 3), 255, np.uint8)
>             image[:30] = 140
>             cv2.imwrite(str(path), image)
>         window = Review([run(self.paths)])
>         window.resize(900, 450)
>         window.show()
>         self.addCleanup(window.close)
>         QTest.qWaitForWindowExposed(window)
>         strips = window.strips
>         for _ in range(100):
>             QTest.qWait(10)
>             if len(strips.images) == len(self.paths):
>                 break
>         strips.toggle_scroll()
>         for page, start in enumerate((30, 60, 1560), 1):
>             strips.advance_scroll()
>             self.assertEqual(strips.playback_page, page)
>             self.assertEqual(strips.horizontalScrollBar().value(),
>                              start // strips.rows * strips.pitch)
>
>     def test_pan_and_autoscroll(self):''')
> open(p,'w').write(s)
> PY
> /nix/store/qpsz97jh32lswv6xfsbm8irvkz2q8l5c-python3-3.14.10-env/bin/python -m unittest discover -s tests -p test_artifact_review.py; git diff --check`
>
> </details>
</details>

Autoscroll now jumps **page by page at 0.2 seconds per page** (5 pages per second), matching `bin/view-pages.py`.

It uses the actual page boundaries after whitespace compression, regardless of zoom level. Strip alignment at X=0 is preserved.

All eight automated tests passed.
