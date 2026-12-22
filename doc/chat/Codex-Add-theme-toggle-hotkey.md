# Add theme toggle hotkey

> modify the python script bin/view-pages.py
>
> add a hotkey to switch between lightmode and darkmode. by default, it should continue to use the system color theme at startup, but the user should have the option to override the color theme afterwards.
>
> is there some established/mainstream/quasi-standard hotkey for toggling between lightmode and darkmode? if yes, then use it. if no, then i would suggest we use the "L" key as in "Light" as in "Light on/off"

<details><summary>4 previous messages</summary>

> I’ll check the viewer’s existing shortcuts and theme handling, then look for a common toggle shortcut before wiring it in.
>
> <details><summary>Edited a file, ran 8 commands, searched the web</summary>
>
> - Ran `git status --short; grep -inE 'theme|dark|light|key|palette|color|style|background|import ' bin/view-pages.py`
>
> Searched the web for `site:code.visualstudio.com toggle light dark themes keyboard shortcut unassigned ...`
>
> - Ran `sed -n '610,646p;1100,1192p;1320,1370p' bin/view-pages.py; grep -nE 'class |\.update\(|invert|shortcut|Full[sS]creen' bin/view-pages.py; python -c 'import PySide6; print(PySide6.__version__)'`
>
> Searched the web for `site:code.visualstudio.com "Toggle between Light/Dark Themes" shortcut ...`
>
> - Ran `sed -n '978,999p;2209,2229p;56,78p' bin/view-pages.py; ls -d .venv* /nix/store/*pyside6*/lib/python*/site-packages 2>/dev/null | head`
>
> - Ran `python -V; ls -d /nix/store/*shiboken6-6.12*/lib/python*/site-packages /nix/store/*qtbase-6.12*/lib/qt-6/plugins; sed -n '371,390p;2053,2088p' bin/view-pages.py`
>
> - Wrote `./bin/view-pages.py` (+23 -0)
>
> - Ran `export PYTHONPATH=$(echo /nix/store/*-pyside6-6.12.0/lib/python*/site-packages):$(echo /nix/store/*-shiboken6-6.12.0/lib/python*/site-packages) QT_QPA_PLATFORM=offscreen QT_PLUGIN_PATH=$(echo /nix/store/*-qtbase-6.12.0/lib/qt-6/plugins)
> python bin/view-pages.py --help | head; git diff --check; grep -n '_dark_mode_override\|def _build_menu' bin/view-pages.py`
>
> - Ran `ls /nix/store/*-python3-3.14.*/bin/python3 | tail; sed -n '1398,1445p' bin/view-pages.py`
>
> - Ran `export PYTHONPATH=$(echo /nix/store/*-pyside6-6.12.0/lib/python*/site-packages):$(echo /nix/store/*-shiboken6-6.12.0/lib/python*/site-packages) QT_QPA_PLATFORM=offscreen QT_PLUGIN_PATH=$(echo /nix/store/*-qtbase-6.12.0/lib/qt-6/plugins)
> /nix/store/zji4l*/bin/python3 - <<'PY'
> import ast
> s=ast.parse(open('bin/view-pages.py').read())
> exec(compile(ast.Module([n for n in s.body if isinstance(n,(ast.Import,ast.ImportFrom,ast.ClassDef)) and getattr(n,'module','')!='epub_fxl_scanner.shared'],[]),'viewer','exec'))
> from PySide6.QtTest import QTest
> app=QApplication([])
> w=BookViewer.__new__(BookViewer)
> QMainWindow.__init__(w)
> w._dark_mode_override=None
> w.canvas=BookCanvas(w)
> w.setCentralWidget(w.canvas)
> w.previous_button=QPushButton()
> w.next_button=QPushButton()
> w.status_label=QLabel()
> w._build_menu()
> w.showFullScreen()
> w.menuBar().hide()
> app.processEvents()
> start=w.is_dark_mode()
> for expected in [not start,start]:
>  QTest.keyClick(w.canvas,Qt.Key_L)
>  app.processEvents()
>  assert w.is_dark_mode()==expected
>  assert w.canvas.background_color().red()==(13 if expected else 242)
> print("passed")
> PY`
>
> - Ran `ls -d /nix/store/*-shiboken6-6.11.1/lib/python*/site-packages /nix/store/*-qtbase-6.11.1/lib/qt-6/plugins; ls core*`
>
> </details>
>
> I found no common shortcut across apps, so I used **L** and added it to the View menu. I’m checking that it works in fullscreen with the menu hidden.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `export PYTHONPATH=$(echo /nix/store/40f*-pyside6-6.11.1/lib/python*/site-packages):$(echo /nix/store/8hf*-shiboken6-6.11.1/lib/python*/site-packages) QT_QPA_PLATFORM=offscreen QT_PLUGIN_PATH=$(echo /nix/store/*-qtbase-6.11.1/lib/qt-6/plugins)
> python - <<'PY'
> import ast
> s=ast.parse(open('bin/view-pages.py').read())
> exec(compile(ast.Module([n for n in s.body if isinstance(n,(ast.Import,ast.ImportFrom,ast.ClassDef)) and getattr(n,'module','')!='epub_fxl_scanner.shared'],[]),'viewer','exec'))
> from PySide6.QtTest import QTest
> app=QApplication([])
> w=BookViewer.__new__(BookViewer)
> QMainWindow.__init__(w)
> w._dark_mode_override=None
> w.canvas=BookCanvas(w)
> w.setCentralWidget(w.canvas)
> w.previous_button=QPushButton()
> w.next_button=QPushButton()
> w.status_label=QLabel()
> w._build_menu()
> w.showFullScreen()
> w.menuBar().hide()
> app.processEvents()
> start=w.is_dark_mode()
> for expected in [not start,start]:
>  QTest.keyClick(w.canvas,Qt.Key_L)
>  app.processEvents()
>  assert w.is_dark_mode()==expected
>  assert w.canvas.background_color().red()==(13 if expected else 242)
> print("passed")
> PY`
> - Ran `export PYTHONPATH=$(echo /nix/store/40f*-pyside6-6.11.1/lib/python*/site-packages):$(echo /nix/store/8hf*-shiboken6-6.11.1/lib/python*/site-packages) QT_QPA_PLATFORM=offscreen QT_PLUGIN_PATH=$(echo /nix/store/*-qtbase-6.11.1/lib/qt-6/plugins)
> python - <<'PY'
> import ast
> s=ast.parse(open('bin/view-pages.py').read())
> exec(compile(ast.Module([n for n in s.body if isinstance(n,(ast.Import,ast.ImportFrom,ast.ClassDef)) and getattr(n,'module','')!='epub_fxl_scanner.shared'],[]),'viewer','exec'))
> from PySide6.QtTest import QTest
> app=QApplication([])
> w=BookViewer.__new__(BookViewer)
> QMainWindow.__init__(w)
> w._dark_mode_override=None
> w.canvas=BookCanvas(w)
> w.setCentralWidget(w.canvas)
> w.previous_button=QPushButton()
> w.next_button=QPushButton()
> w.status_label=QLabel()
> w.current_page_edit=QLineEdit()
> w._build_menu()
> w.showFullScreen()
> w.menuBar().hide()
> app.processEvents()
> start=w.is_dark_mode()
> for expected in [not start,start]:
>  QTest.keyClick(w.canvas,Qt.Key_L)
>  app.processEvents()
>  assert w.is_dark_mode()==expected
>  assert w.canvas.background_color().red()==(13 if expected else 242)
> print("passed")
> PY`
> - Ran `export PYTHONPATH=$(echo /nix/store/40f*-pyside6-6.11.1/lib/python*/site-packages):$(echo /nix/store/8hf*-shiboken6-6.11.1/lib/python*/site-packages) QT_QPA_PLATFORM=offscreen QT_PLUGIN_PATH=$(echo /nix/store/*-qtbase-6.11.1/lib/qt-6/plugins)
> python - <<'PY'
> import ast
> s=ast.parse(open('bin/view-pages.py').read())
> exec(compile(ast.Module([n for n in s.body if isinstance(n,(ast.Import,ast.ImportFrom,ast.ClassDef)) and getattr(n,'module','')!='epub_fxl_scanner.shared'],[]),'viewer','exec'))
> from PySide6.QtTest import QTest
> app=QApplication([])
> w=BookViewer.__new__(BookViewer)
> QMainWindow.__init__(w)
> w._dark_mode_override=None
> w.canvas=BookCanvas(w)
> w.setCentralWidget(w.canvas)
> w.previous_button=QPushButton()
> w.next_button=QPushButton()
> w.status_label=QLabel()
> w.current_page_edit=QLineEdit()
> w._initial_fit_pending=False
> w._build_menu()
> w.showFullScreen()
> w.menuBar().hide()
> app.processEvents()
> start=w.is_dark_mode()
> for expected in [not start,start]:
>  QTest.keyClick(w.canvas,Qt.Key_L)
>  app.processEvents()
>  assert w.is_dark_mode()==expected
>  assert w.canvas.background_color().red()==(13 if expected else 242)
> print("passed")
> PY`
>
> </details>
</details>

Added **L** to toggle light and dark mode in `bin/view-pages.py`.

- Startup still follows the system theme.
- Press **L** to switch modes, including in fullscreen.
- The override lasts until the viewer closes.
- The View menu also includes the toggle.

I found no widely established cross-application shortcut, so I used your suggestion.

Verified both toggle directions with an offscreen Qt test in fullscreen mode.
