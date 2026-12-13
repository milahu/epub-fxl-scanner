# Add cover page migration script

> add a python script "scripts/move-cover-pages.py", to migrate from the old config
> ```ini
> front_cover_page = { expr = "{num_pages} + 1" }
> back_cover_page = { expr = "{num_pages} + 2" }
> ```
>
> to the new config
> ```shell
> # new default config:
> # NOTE the "inside" cover pages are optional
> # NOTE this is the "case" of the hardcover
> #   because only some hardcover books have a "jacket"
> # NOTE cover_outside_front_page is "the book cover" in readme.md
>
> # inside, aka: flaps, french flaps, gatefold cover style
> # if false, the inside cover pages are empty
> cover_has_inside = false
>
> # cover_inside_back_page = { expr = "{num_pages} + 1" }
> # cover_outside_backspine_page = { expr = "{num_pages} + 2" }
> # cover_outside_front_page = { expr = "{num_pages} + 3" }
> # cover_inside_front_page = { expr = "{num_pages} + 4" }
>
> # some hardcover books have a "dust jacket"
> cover_has_jacket = false
>
> # NOTE only hardcover books can have a "jacket"
> # NOTE if jacket_outside_front_page exists
> #   then that should be used as "the book cover" in readme.md
> # NOTE the jacket "flaps" are called the jacket "inside"
> # jacket_inside_back_page = { expr = "{num_pages} + 5" }
> # jacket_outside_backspine_page = { expr = "{num_pages} + 6" }
> # jacket_outside_front_page = { expr = "{num_pages} + 7" }
> # jacket_inside_front_page = { expr = "{num_pages} + 8" }
> ```
>
> the script should move the files
> ```markdown
> 055-merge-scans/*.tiff
> 055-merge-scans/*.avif
> 090-ocr/*.hocr
> OEBPS/images/*.avif
> OEBPS/*.xhtml
> ```
>
> if files are tracked by git (usually files in OEBPS/) then the script should
>
> 1. in the current git repo, assert that no changes are staged
> 2. use "git mv" to move the files
> 3. add a commit with the commit message "move cover pages"
>
> the script should patch the moved files in `090-ocr/*.hocr` to fix the input image paths.
>
> example:
> ```xml
>   <div class='ocr_page' id='page_1' title='image "../055-merge-scans/210.tiff"; bbox 0 0 3231 4481; ppageno 0; scan_res 600 600'>
> ```
>
> here the input image path is "../055-merge-scans/210.tiff"
>
> finally the script should
>
> 1. in the current git repo, assert that no changes are staged
> 2. run "100-hocr2epub.py" to rebuild the EPUB files (from the hocr files in 090-ocr)
> 3. "git add" all the rebuilt EPUB files, and "git commit" with the commit message "rebuild EPUB files"
>
> in the load_config function in src/epub_fxl_scanner/shared.py, i have implemented my idea of "which cover page should end up on which ebook page":
> ```arduino
> if hasattr(config, "front_cover_page"):
>     raise ValueError(f"FIXME migrate config to: cover_outside_front_page = {config.front_cover_page}")
>
> if hasattr(config, "back_cover_page"):
>     raise ValueError(f"FIXME migrate config to: cover_outside_backspine_page = {config.back_cover_page}")
>
> if not hasattr(config, "cover_has_inside"):
>     config.cover_has_inside = False
>
> if not hasattr(config, "cover_inside_back_page"):
>     config.cover_inside_back_page = config.num_pages + 1
>
> if not hasattr(config, "cover_outside_backspine_page"):
>     config.cover_outside_backspine_page = config.cover_inside_back_page + 1
>
> if not hasattr(config, "cover_outside_front_page"):
>     config.cover_outside_front_page = config.cover_inside_back_page + 2
>
> if not hasattr(config, "cover_inside_front_page"):
>     config.cover_inside_front_page = config.cover_inside_back_page + 3
>
> if not hasattr(config, "cover_has_jacket"):
>     config.cover_has_jacket = False
>
> if not hasattr(config, "jacket_inside_back_page"):
>     # we have 4 cover pages, now we add 4 jacket pages
>     config.jacket_inside_back_page = config.num_pages + 4 + 1
>
> if not hasattr(config, "jacket_outside_backspine_page"):
>     config.jacket_outside_backspine_page = config.jacket_inside_back_page + 1
>
> if not hasattr(config, "jacket_outside_front_page"):
>     config.jacket_outside_front_page = config.jacket_inside_back_page + 2
>
> if not hasattr(config, "jacket_inside_front_page"):
>     config.jacket_inside_front_page = config.jacket_inside_back_page + 3
>
> config.main_book_cover_page = config.cover_outside_front_page
> if config.cover_has_jacket:
>     config.main_book_cover_page = config.jacket_outside_front_page
>
> if not hasattr(config, "cover_pages"):
>     config.cover_pages = []
>     if config.cover_has_inside:
>         config.cover_pages.extend([
>             config.cover_inside_back_page,
>             config.cover_outside_backspine_page,
>             config.cover_outside_front_page,
>             config.cover_inside_front_page,
>         ])
>     else:
>         config.cover_pages.extend([
>             config.cover_outside_backspine_page,
>             config.cover_outside_front_page,
>         ])
>
>     if config.cover_has_jacket:
>         config.cover_pages.extend([
>             config.jacket_inside_back_page,
>             config.jacket_outside_backspine_page,
>             config.jacket_outside_front_page,
>             config.jacket_inside_front_page,
>         ])
>
>     if config.extra_cover_pages:
>         config.cover_pages.extend(config.extra_cover_pages)
> ```
>
> future work, out of scope:
>
> to make this work in my custom epub reader, i will have to insert blank pages for missing pages.
>
> for example when `config.cover_has_inside` is False, then i have to add empty pages at config.cover_inside_back_page and config.cover_inside_front_page.
>
> in contrast, when `config.cover_has_jacket` is False, there is nothing to do, because adding or removing four pages does not affect the page parity of following pages

<details><summary>4 previous messages</summary>

> I’ll check how the scanner loads configs, names page files, and rebuilds EPUBs before implementing the migration.
>
> <details><summary>Explored 3 files, 2 searches, 2 lists, ran 7 commands</summary>
>
> - Ran `git status --short; rg --files -g '*hocr2epub*' -g '*config*' -g 'AGENTS.md' -g 'scripts/*' -g '*shared.py' -g 'pyproject.toml'`
>
> - Ran `ls -a; rg -n 'def load_config|toml|front_cover_page|back_cover_page' src/epub_fxl_scanner/shared.py config.toml
> rg -n 'argparse|load_config|epub|readme' bin/100-hocr2epub.py | tail -65
> cat scripts/shift-page-numbers.txt; head -100 scripts/import-config.py
> find .. -name AGENTS.md -print | head`
>
> <details><summary>Explored 3 files, 2 searches, 2 lists</summary>
>
> - Read `./src/epub_fxl_scanner/shared.py`
> - Read `./bin/100-hocr2epub.py`
> - Read `./config.toml`
> - Searched for `zfill|:0[0-9]|num_digits|color_image_pages|extra_cover_pages` in `shared.py`
> - Listed files
> - Searched for `^(OEBPS|META-INF|mimetype|.*\.epub$)`
> - Listed files in `.agents`
>
> </details>
>
> - Ran `sed -n '430,565p' src/epub_fxl_scanner/shared.py
> rg -n 'def get_page_num|cover_image|color_pages' src/epub_fxl_scanner/shared.py
> rg -n 'OEBPS|META-INF|mimetype|index.xhtml|git add' readme.md scripts bin | head -85
> find malcolm* -maxdepth 3 -type f | head -25
> ls -ld /home/user/src/archive-hocr-tools/bin/hocr-to-epub-fxl
> rg -n 'front_cover_page|back_cover_page' --glob '*.toml'`
>
> - Ran `rg -n 'output_unpacked|write.*index|write.*mimetype|fulltext.*\.html|\.xhtml"' /home/user/src/archive-hocr-tools/bin/hocr-to-epub-fxl | tail -50
> rg -n 'cover_image|color_pages|num_pages' config.toml | head -35
> cat bin/115-git-add-epub-files.sh
> rg -n 'output.*hocr|title.*image|\.hocr' bin/090-ocr.py | head -35
> ls -l scripts/*.py
> ls -l /home/user/src/archive-hocr-tools/bin/hocr-to-epub-fxl
> git log -5 --oneline`
>
> - Ran `sed -n '1810,1900p' /home/user/src/archive-hocr-tools/bin/hocr-to-epub-fxl
> rg -n 'extra_cover_pages|cover_type' src/epub_fxl_scanner/shared.py
> git show fd60518 --stat
> rg -n 'def write|replace\(' scripts/import-config.py | tail -15`
>
> - Ran `git show fd60518^:config.toml | sed -n '35,72p'; sed -n '195,215p' scripts/import-config.py; rg -n 'stage|git add' scripts/git-merge-upstream.py; rg -n 'image "' /home/user/src/archive-hocr-tools/bin/hocr-to-epub-fxl | head`
>
> - Ran `rg -n 'spine_cover_page|front_flap_page|back_flap_page|spine_width_px' --glob '*.py' bin src; rg -n 'scan_top_edge|num_pages' config.toml | head -15; rg -n 'num_pages.*\+' bin/055* | head`
>
> </details>
>
> The default migration moves the front cover from `num_pages + 1` to `num_pages + 3` and leaves the back cover at `num_pages + 2`. The EPUB builder writes an unpacked EPUB, so I’ll stage its four output paths for the rebuild commit.
>
> <details><summary>Ran 4 commands</summary>
>
> - Ran `cat > scripts/move-cover-pages.py <<'PY'
> #!/usr/bin/env python3
> """Migrate a book checkout's legacy cover page numbers and rebuild its EPUB."""
>
> import argparse
> from pathlib import Path
> import re
> import subprocess
> import sys
> import tomllib
>
> SCANNER_ROOT = Path(__file__).resolve().parents[1]
> sys.path.insert(0, str(SCANNER_ROOT / "src"))
> from epub_fxl_scanner.shared import _expand_config_references
>
>
> CONFIG = Path("config.toml")
> COVER_KEYS = {
>     "front_cover_page": ("cover_outside_front_page", 2),
>     "back_cover_page": ("cover_outside_backspine_page", 1),
> }
> PAGE_GLOBS = (
>     "055-merge-scans/*.tiff",
>     "055-merge-scans/*.avif",
>     "090-ocr/*.hocr",
>     "OEBPS/images/*.avif",
>     "OEBPS/*.xhtml",
> )
> EPUB_OUTPUTS = ("META-INF", "OEBPS", "index.xhtml", "mimetype")
> PAGE_PREFIX = re.compile(r"^[0-9]+")
> HOCR_IMAGE = re.compile(rb'(\btitle\s*=\s*[\x27"]image\s+(?:"|&quot;))([^";]+?)(?="|&quot;)')
>
>
> def git(*args, **kwargs):
>     return subprocess.run(["git", *args], check=True, **kwargs)
>
>
> def index_is_clean():
>     result = subprocess.run(["git", "diff", "--cached", "--quiet", "--"])
>     if result.returncode not in (0, 1):
>         result.check_returncode()
>     return result.returncode == 0
>
>
> def require_clean_index():
>     if not index_is_clean():
>         raise ValueError("the Git index already contains staged changes")
>
>
> def migrated_config(contents):
>     old_values = tomllib.loads(contents)
>     legacy_keys = COVER_KEYS.keys() & old_values.keys()
>     if not legacy_keys:
>         raise ValueError("config.toml has no legacy cover page assignments")
>
>     # Preserve the surrounding TOML and use explicit defaults so references to
>     # the old keys can also be updated (for example spine_cover_page).
>     newline = "\r\n" if "\r\n" in contents else "\n"
>     settings = []
>     for old_key, (new_key, offset) in COVER_KEYS.items():
>         if old_key in legacy_keys:
>             assignment = rf'(?m)^[ \t]*(?:{old_key}|"{old_key}"|\'{old_key}\')[ \t]*=[^\r\n]*(?:\r?\n|$)'
>             contents = re.sub(assignment, "", contents, count=1)
>             contents = re.sub(rf"(?<!\{{)\{{{old_key}\}}(?!\}})", "{" + new_key + "}", contents)
>         if new_key not in old_values:
>             if "cover_inside_back_page" in old_values:
>                 expression = f"{{cover_inside_back_page}} + {offset}"
>             else:
>                 expression = f"{{num_pages}} + {offset + 1}"
>             settings.append(f'{new_key} = {{ expr = "{expression}" }}')
>
>     for key, default in (
>         ("cover_has_inside", "false"),
>         ("cover_has_jacket", "false"),
>         ("extra_cover_pages", "[]"),
>     ):
>         if key not in old_values:
>             settings.append(f"{key} = {default}")
>
>     if settings:
>         contents = newline.join([*settings, "", contents])
>
>     new_values = tomllib.loads(contents)
>     if new_values.keys() & COVER_KEYS.keys():
>         raise ValueError("could not remove the legacy cover assignments from config.toml")
>     old_pages = _expand_config_references(old_values)
>     new_pages = _expand_config_references(new_values)
>     page_numbers = {}
>     destinations = set()
>     for old_key, (new_key, _) in COVER_KEYS.items():
>         if old_key not in legacy_keys:
>             continue
>         source, target = old_pages[old_key], new_pages[new_key]
>         if any(type(page) is not int or page < 1 for page in (source, target)):
>             raise ValueError(f"{old_key} and {new_key} must be positive integer page numbers")
>         if source in page_numbers or target in destinations:
>             raise ValueError("the front and back covers must have distinct page numbers")
>         page_numbers[source] = target
>         destinations.add(target)
>     return contents, page_numbers
>
>
> def renumber(filename, page_numbers):
>     prefix = PAGE_PREFIX.match(filename)
>     if prefix is None:
>         return filename
>     number = int(prefix[0])
>     target = page_numbers.get(number, number)
>     if target == number:
>         return filename
>     return str(target).zfill(len(prefix[0])) + filename[prefix.end():]
>
>
> def plan_moves(page_numbers, tracked):
>     moves = {}
>     for pattern in PAGE_GLOBS:
>         for path in sorted(Path(".").glob(pattern)):
>             if not path.is_file():
>                 continue
>             target = path.with_name(renumber(path.name, page_numbers))
>             if target != path:
>                 moves[path] = target
>
>     for target in moves.values():
>         if target not in moves and (target.exists() or target.is_symlink() or target in tracked):
>             raise ValueError(f"cover destination already exists: {target}")
>     if len(set(moves.values())) != len(moves):
>         raise ValueError("multiple cover files have the same destination")
>
>     # Move a file out of the way before reusing its old path.
>     ordered = {}
>     while moves:
>         ready = {source: target for source, target in moves.items() if target not in moves}
>         if not ready:
>             raise ValueError("cover destinations form a cycle")
>         ordered.update(ready)
>         for source in ready:
>             del moves[source]
>     return ordered
>
>
> def patch_hocr(contents, page_numbers):
>     def replace(match):
>         directory, _, filename = match[2].rpartition(b"/")
>         if directory.rsplit(b"/", 1)[-1] != b"055-merge-scans" or not filename.endswith(b".tiff"):
>             return match[0]
>         new_name = renumber(filename.decode("utf-8"), page_numbers).encode("utf-8")
>         return match[1] + directory + b"/" + new_name
>
>     return HOCR_IMAGE.sub(replace, contents)
>
>
> def migrate():
>     contents, page_numbers = migrated_config(CONFIG.read_bytes().decode("utf-8"))
>     tracked = {
>         Path(path.decode(sys.getfilesystemencoding(), errors="surrogateescape"))
>         for path in git("ls-files", "-z", "--", ".", stdout=subprocess.PIPE).stdout.split(b"\0")
>         if path
>     }
>     moves = plan_moves(page_numbers, tracked)
>     patches = {}
>     for source, target in moves.items():
>         if source.suffix == ".hocr":
>             original = source.read_bytes()
>             updated = patch_hocr(original, page_numbers)
>             if updated != original:
>                 patches[target] = updated
>
>     for source, target in moves.items():
>         if source in tracked:
>             git("mv", "--", source, target)
>         else:
>             source.rename(target)
>     for target, updated in patches.items():
>         target.write_bytes(updated)
>
>     CONFIG.write_bytes(contents.encode("utf-8"))
>     stage = [target for source, target in moves.items() if source in tracked and target in patches]
>     if CONFIG in tracked:
>         stage.append(CONFIG)
>     if stage:
>         git("add", "--", *stage)
>     if not index_is_clean():
>         git("commit", "-m", "move cover pages")
>
>
> def rebuild():
>     require_clean_index()
>     builder = Path("bin/100-hocr2epub.py")
>     if not builder.is_file():
>         builder = SCANNER_ROOT / builder
>     subprocess.run([sys.executable, builder], check=True)
>     require_clean_index()
>     git("add", "-A", "--", *EPUB_OUTPUTS)
>     if not index_is_clean():
>         git("commit", "-m", "rebuild EPUB files")
>
>
> def main():
>     parser = argparse.ArgumentParser(description=__doc__)
>     parser.add_argument("--rebuild-only", action="store_true", help="retry the rebuild after migrating")
>     args = parser.parse_args()
>     try:
>         require_clean_index()
>         if not args.rebuild_only:
>             migrate()
>         rebuild()
>     except (OSError, ValueError, subprocess.CalledProcessError) as exc:
>         parser.exit(1, f"error: {exc}\n")
>
>
> if __name__ == "__main__":
>     main()
> PY
> chmod +x scripts/move-cover-pages.py
> python3 scripts/move-cover-pages.py --help
> git diff --check`
> - Ran `python3 - <<'PY'
> from pathlib import Path
> import subprocess
> import sys
> import tempfile
>
> script = Path("scripts/move-cover-pages.py").resolve()
> with tempfile.TemporaryDirectory() as tmp:
>     root = Path(tmp)
>     def run(*args, check=True):
>         return subprocess.run(args, cwd=root, check=check, capture_output=True, text=True)
>     def write(path, data):
>         file = root / path
>         file.parent.mkdir(parents=True, exist_ok=True)
>         file.write_text(data)
>
>     run("git", "init")
>     run("git", "config", "user.email", "test@example.com")
>     run("git", "config", "user.name", "Test")
>     write("config.toml", """# book configuration
> num_pages = 209
> front_cover_page = { expr = "{num_pages} + 1" }
> back_cover_page = { expr = "{num_pages} + 2" }
> spine_cover_page = { expr = "{back_cover_page}" }
> """)
>     write("055-merge-scans/210.tiff", "front TIFF")
>     write("055-merge-scans/210.avif", "front AVIF")
>     write("055-merge-scans/211.tiff", "back TIFF")
>     write("090-ocr/210.hocr", """<div class='ocr_page' id='page_1' title='image "../055-merge-scans/210.tiff"; bbox 0 0 3231 4481; ppageno 0; scan_res 600 600'>
> """)
>     write("090-ocr/211.hocr", "back")
>     write("OEBPS/images/210.avif", "front image")
>     write("OEBPS/210.xhtml", "old front XHTML")
>     write("OEBPS/211.xhtml", "old back XHTML")
>     write("bin/100-hocr2epub.py", """
> from pathlib import Path
> import tomllib
>
> config = tomllib.loads(Path('config.toml').read_text())
> assert 'front_cover_page' not in config and 'back_cover_page' not in config
> assert config['cover_outside_front_page']['expr'] == '{num_pages} + 3'
> assert config['cover_outside_backspine_page']['expr'] == '{num_pages} + 2'
> assert config['spine_cover_page']['expr'] == '{cover_outside_backspine_page}'
> assert config['cover_has_inside'] is config['cover_has_jacket'] is False
> assert '../055-merge-scans/212.tiff' in Path('090-ocr/212.hocr').read_text()
> assert Path('055-merge-scans/212.tiff').read_text() == 'front TIFF'
> assert Path('055-merge-scans/212.avif').read_text() == 'front AVIF'
> assert Path('OEBPS/images/212.avif').read_text() == 'front image'
> assert Path('OEBPS/212.xhtml').read_text() == 'old front XHTML'
> assert Path('OEBPS/211.xhtml').read_text() == 'old back XHTML'
> assert not any(Path().glob('*/210.*'))
> Path('OEBPS/212.xhtml').write_text('rebuilt front XHTML')
> Path('META-INF').mkdir()
> Path('META-INF/container.xml').write_text('container')
> Path('index.xhtml').write_text('index')
> Path('mimetype').write_text('application/epub+zip')
> """)
>     run("git", "add", "config.toml", "OEBPS", "bin", "090-ocr/210.hocr")
>     run("git", "commit", "-m", "fixture")
>     write("unrelated", "staged")
>     run("git", "add", "unrelated")
>     blocked = run(sys.executable, script, check=False)
>     assert blocked.returncode == 1 and "staged changes" in blocked.stderr
>     assert (root / "055-merge-scans/210.tiff").exists()
>     run("git", "restore", "--staged", "unrelated")
>     write("055-merge-scans/212.tiff", "existing")
>     blocked = run(sys.executable, script, check=False)
>     assert blocked.returncode == 1 and "destination already exists" in blocked.stderr
>     assert (root / "055-merge-scans/212.tiff").read_text() == "existing"
>     (root / "055-merge-scans/212.tiff").unlink()
>
>     result = run(sys.executable, script, check=False)
>     assert result.returncode == 0, (result.stdout, result.stderr)
>     assert run("git", "log", "-2", "--format=%s").stdout.splitlines() == [
>         "rebuild EPUB files", "move cover pages",
>     ]
>     assert run("git", "show", "HEAD^:OEBPS/212.xhtml").stdout == "old front XHTML"
>     assert run("git", "show", "HEAD:OEBPS/212.xhtml").stdout == "rebuilt front XHTML"
>     assert "unrelated" not in run("git", "ls-files").stdout
>     print("Passed migration, staged-index guard, destination guard, hOCR rewrite, and commit checks")
> PY`
> - Ran `rg -n 'def process_page|cache|page_base\s*=' /home/user/src/archive-hocr-tools/bin/hocr-to-epub-fxl | head -55
> git status --short -- scripts/move-cover-pages.py; git diff --no-index --check /dev/null scripts/move-cover-pages.py`
> - Ran `python3 - <<'PY'
> import importlib.util
> from pathlib import Path
> import subprocess
> import tempfile
>
> spec = importlib.util.spec_from_file_location('move_cover_pages', 'scripts/move-cover-pages.py')
> migration = importlib.util.module_from_spec(spec)
> spec.loader.exec_module(migration)
> from epub_fxl_scanner.shared import load_config
>
> old = subprocess.check_output(['git', 'show', 'fd60518^:config.toml'], text=True)
> new, pages = migration.migrated_config(old.replace('num_pages = 0', 'num_pages = 209'))
> with tempfile.TemporaryDirectory() as temp:
>     path = Path(temp) / 'config.toml'
>     path.write_text(new)
>     config = load_config(path)
>     assert pages == {210: 212, 211: 211}
>     assert config.cover_pages == [211, 212]
>     assert config.main_book_cover_page == 212
>     assert config.spine_cover_page == 211
>     print('Historical config loads with the intended cover order')
> PY
> git diff --no-index --check /dev/null scripts/move-cover-pages.py`
>
> </details>
</details>

Added [scripts/move-cover-pages.py](./scripts/move-cover-pages.py). Run it from the book checkout. It updates `config.toml`, moves the cover files, and fixes the image paths in moved hOCR files. With the default numbering, the front cover moves from `num_pages + 1` to `num_pages + 3`, while the back cover stays at `num_pages + 2`.

The script checks for staged changes, uses `git mv` for tracked files, and records the migration as `move cover pages`. It then runs `100-hocr2epub.py` and commits the unpacked EPUB changes as `rebuild EPUB files`. If the builder fails after the migration commit, rerun with `--rebuild-only`.

Verified the historical config with the real config loader and tested the file moves, hOCR rewrite, safety checks, and both commits in a temporary Git repository using a stub EPUB builder. Full EPUB generation was unverified.

> > it updates `config.toml`
>
> that step should be optional, because in most cases, the migration of config.toml has already been done via scripts/git-merge-upstream.py, because most old config.toml files just have the default config
> ```ini
> front_cover_page = { expr = "{num_pages} + 1" }
> back_cover_page = { expr = "{num_pages} + 2" }
> ```
>
> which "git merge" replaces with the new default config (which breaks the cover pages, which is why i need the "move cover pages" migration script)
>
> Response annotation
>
> > t updates config.toml

<details><summary>2 previous messages</summary>

> I’ll make the script accept an already-merged config and use the old default page numbers to find the cover files.
>
> <details><summary>Edited a file, ran a command</summary>
>
> - Wrote `./scripts/move-cover-pages.py` (+25 -11)
> - Wrote `./scripts/move-cover-pages.py` (+7 -1)
> - Ran `python3 - <<'PY'
> from pathlib import Path
> import subprocess
> import sys
> import tempfile
>
> script = Path("scripts/move-cover-pages.py").resolve()
> merged = b"""num_pages = 209\r\ncover_has_inside = false\r\ncover_has_jacket = false\r\nextra_cover_pages = []\r\n"""
> legacy = b"""num_pages = 209\nfront_cover_page = { expr = "{num_pages} + 1" }\nback_cover_page = { expr = "{num_pages} + 2" }\n"""
> for config in (merged, legacy):
>     with tempfile.TemporaryDirectory() as tmp:
>         root = Path(tmp)
>         def run(*args):
>             return subprocess.check_output(args, cwd=root, text=True)
>         def write(path, data):
>             file = root / path
>             file.parent.mkdir(parents=True, exist_ok=True)
>             file.write_bytes(data)
>         run("git", "init", "-q")
>         run("git", "config", "user.email", "test@example.com")
>         run("git", "config", "user.name", "Test")
>         write("config.toml", config)
>         write("055-merge-scans/210.tiff", b"front")
>         write("090-ocr/210.hocr", b"""<div title='image "../055-merge-scans/210.tiff"; bbox 0 0 1 1'>""")
>         write("OEBPS/210.xhtml", b"original front")
>         write("OEBPS/211.xhtml", b"back")
>         write("bin/100-hocr2epub.py", b"""
> from pathlib import Path
> assert Path('055-merge-scans/212.tiff').read_bytes() == b'front'
> assert b'../055-merge-scans/212.tiff' in Path('090-ocr/212.hocr').read_bytes()
> assert Path('OEBPS/212.xhtml').read_bytes() == b'original front'
> assert Path('OEBPS/211.xhtml').read_bytes() == b'back'
> Path('OEBPS/212.xhtml').write_bytes(b'rebuilt front')
> Path('META-INF').mkdir()
> Path('META-INF/container.xml').touch()
> Path('index.xhtml').touch()
> Path('mimetype').touch()
> """)
>         run("git", "add", "config.toml", "OEBPS")
>         run("git", "commit", "-qm", "fixture")
>         run(sys.executable, script)
>         assert run("git", "log", "-2", "--format=%s").splitlines() == ["rebuild EPUB files", "move cover pages"]
>         actual = (root / "config.toml").read_bytes()
>         files = run("git", "diff", "--name-only", "HEAD~2", "HEAD^").splitlines()
>         if config is merged:
>             assert actual == merged and "config.toml" not in files
>         else:
>             assert b"cover_outside_front_page" in actual and "config.toml" in files
> print("Both config states passed end-to-end migration with a stub EPUB builder.")
> PY
> git diff --no-index --check /dev/null scripts/move-cover-pages.py`
>
> </details>
</details>

[scripts/move-cover-pages.py](./scripts/move-cover-pages.py) now leaves `config.toml` untouched when the upstream merge has already migrated it. It finds the old covers at `num_pages + 1` and `num_pages + 2` and moves them to the new configured positions. If legacy cover keys are still present, the script updates the config as part of the migration. :codex-annotation{index="1" id="4228081d-35bd-4023-959f-18b9b32fe773"}

Verified both cases in temporary Git repositories with a stub EPUB builder, including that the already-merged config stayed byte-for-byte identical.

> now the script fails with
>
> > error: cover destination already exists: 055-merge-scans/211.tiff
>
> the problem here is that page 211 contains the new config.cover_inside_back_page (aka "the back flap of the softcover")
>
> in the old config, this was specified as
> ```ini
> # NOTE this book has only a back flap
> front_flap_page = 0
> back_flap_page = { expr = "{num_pages} + 3" }
> ```
>
> but that config was lost in the "git merge" of the new config...
>
> so for the "move cover pages" script, i need optional CLI arguments to set the "source page numbers" for the new config values, for example "--old-cover-inside-back-page 211"
>
> also, when moving files, the script has to handle filename collisions. in effect, the script needs a way to "swap files"...
>
> example: swap pages 209 and 2011
>
> this would be wrong, because the old page 209 would be lost:
> ```sql
> mv 055-merge-scans/211.tiff 055-merge-scans/209.tiff
> mv 055-merge-scans/209.tiff 055-merge-scans/211.tiff
> ```
>
> in this example: `num_pages = 208`

<details><summary>2 previous messages</summary>

> I’ll add source-page overrides for the cover and jacket slots and make swaps safe for both tracked and untracked files.
>
> <details><summary>Edited a file, ran a command</summary>
>
> - Wrote `./scripts/move-cover-pages.py` (+77 -30)
> - Ran `python3 - <<'PY'
> from pathlib import Path
> import subprocess
> import sys
> import tempfile
>
> script = Path('scripts/move-cover-pages.py').resolve()
> with tempfile.TemporaryDirectory() as temp:
>     root = Path(temp)
>     def run(*args, check=True):
>         return subprocess.run(args, cwd=root, check=check, capture_output=True, text=True)
>     def write(path, data):
>         file = root / path
>         file.parent.mkdir(parents=True, exist_ok=True)
>         file.write_text(data)
>     run('git', 'init', '-q')
>     run('git', 'config', 'user.email', 'test@example.com')
>     run('git', 'config', 'user.name', 'Test')
>     write('config.toml', 'num_pages = 208\ncover_has_inside = true\n')
>     for page, content in ((209, 'front'), (210, 'back'), (211, 'flap')):
>         for path in (f'055-merge-scans/{page}.tiff', f'055-merge-scans/{page}.avif',
>                      f'OEBPS/{page}.xhtml', f'OEBPS/images/{page}.avif'):
>             write(path, content)
>         write(f'090-ocr/{page}.hocr', f"""<div title='image "../055-merge-scans/{page}.tiff"; bbox 0 0 1 1'>{content}</div>""")
>     write('bin/100-hocr2epub.py', """
> from pathlib import Path
>
> for page, content in ((209, 'flap'), (210, 'back'), (211, 'front')):
>     for path in (f'055-merge-scans/{page}.tiff', f'055-merge-scans/{page}.avif',
>                  f'OEBPS/{page}.xhtml', f'OEBPS/images/{page}.avif'):
>         assert Path(path).read_text() == content, path
>     hocr = Path(f'090-ocr/{page}.hocr').read_text()
>     assert f'../055-merge-scans/{page}.tiff' in hocr and f'>{content}</div>' in hocr
> Path('META-INF').mkdir()
> Path('META-INF/container.xml').touch()
> Path('index.xhtml').touch()
> Path('mimetype').touch()
> """)
>     run('git', 'add', 'config.toml', 'OEBPS', '090-ocr/209.hocr', '055-merge-scans/211.avif')
>     run('git', 'commit', '-qm', 'fixture')
>     result = run(sys.executable, script, check=False)
>     assert 'cover destination already exists' in result.stderr
>     result = run(sys.executable, script, '--old-cover-inside-back-page', '211', check=False)
>     assert result.returncode == 0, (result.stdout, result.stderr)
>     assert run('git', 'log', '-2', '--format=%s').stdout.splitlines() == ['rebuild EPUB files', 'move cover pages']
>     assert run('git', 'show', 'HEAD^:090-ocr/211.hocr').stdout.endswith('>front</div>')
>     assert run('git', 'show', 'HEAD^:055-merge-scans/209.avif').stdout == 'flap'
>     assert not list(root.glob('.move-cover-pages-*'))
>     assert (root / 'config.toml').read_text() == 'num_pages = 208\ncover_has_inside = true\n'
> print('Verified the 209/211 swap, mixed tracking, hOCR updates, and both commits with a stub builder.')
> PY
> git diff --no-index --check /dev/null scripts/move-cover-pages.py`
>
> </details>
</details>

Run [move-cover-pages.py](./scripts/move-cover-pages.py) from the book checkout with `--old-cover-inside-back-page 211`.

With `num_pages = 208`, this swaps the back flap on page 211 with the front cover on page 209. The back cover stays on page 210. The script uses a temporary path to preserve both files during the swap and updates the moved hOCR image paths.

All eight cover and jacket slots now accept `--old-…-page` source overrides. Verified the swap with a mix of tracked and untracked files and checked both Git commits using a stub EPUB builder.

> currently, the "move cover pages" commit contains both file moves and file edits, which breaks git history. the "move cover pages" should contain only file moves, and all file edits should be in a separate commit "patch cover pages"

<details><summary>2 previous messages</summary>

> I’ll commit the tracked renames before editing the hOCR files or config, then commit those edits as `patch cover pages`.
>
> <details><summary>Edited a file, ran a command</summary>
>
> - Wrote `./scripts/move-cover-pages.py` (+4 -1)
> - Ran `python3 - <<'PY'
> from pathlib import Path
> import subprocess
> import sys
> import tempfile
>
> script = Path('scripts/move-cover-pages.py').resolve()
> with tempfile.TemporaryDirectory() as temp:
>     root = Path(temp)
>     def run(*args):
>         return subprocess.check_output(args, cwd=root, text=True)
>     def write(path, data):
>         file = root / path
>         file.parent.mkdir(parents=True, exist_ok=True)
>         file.write_text(data)
>
>     run('git', 'init', '-q')
>     run('git', 'config', 'user.email', 'test@example.com')
>     run('git', 'config', 'user.name', 'Test')
>     old_config = 'num_pages = 208\nfront_cover_page = 209\nback_cover_page = 210\n'
>     old_hocr = """<div title='image "../055-merge-scans/209.tiff"; bbox 0 0 1 1'>"""
>     write('config.toml', old_config)
>     write('090-ocr/209.hocr', old_hocr)
>     write('OEBPS/209.xhtml', 'front')
>     write('bin/100-hocr2epub.py', """
> from pathlib import Path
> assert '../055-merge-scans/211.tiff' in Path('090-ocr/211.hocr').read_text()
> Path('OEBPS/211.xhtml').write_text('rebuilt')
> Path('META-INF').mkdir()
> Path('META-INF/container.xml').touch()
> Path('index.xhtml').touch()
> Path('mimetype').touch()
> """)
>     run('git', 'add', 'config.toml', '090-ocr', 'OEBPS')
>     run('git', 'commit', '-qm', 'fixture')
>     run(sys.executable, script)
>     assert run('git', 'log', '-3', '--format=%s').splitlines() == [
>         'rebuild EPUB files', 'patch cover pages', 'move cover pages']
>     assert run('git', 'show', 'HEAD~2:090-ocr/211.hocr') == old_hocr
>     assert run('git', 'show', 'HEAD~2:config.toml') == old_config
>     assert run('git', 'diff', '--name-status', '-M100%', 'HEAD~3', 'HEAD~2').splitlines() == [
>         'R100\t090-ocr/209.hocr\t090-ocr/211.hocr', 'R100\tOEBPS/209.xhtml\tOEBPS/211.xhtml']
>     assert run('git', 'diff', '--name-status', 'HEAD~2', 'HEAD~1').splitlines() == [
>         'M\t090-ocr/211.hocr', 'M\tconfig.toml']
>     assert run('git', 'show', 'HEAD:OEBPS/211.xhtml') == 'rebuilt'
> print('Verified rename-only, patch-only, and rebuild commits with a stub EPUB builder.')
> PY`
>
> </details>
</details>

Updated the migration to create separate commits for each step.

1. `move cover pages` contains only tracked file moves.
2. `patch cover pages` contains edits to tracked hOCR files and any config changes.
3. `rebuild EPUB files` contains the generated EPUB changes.

Verified in a temporary Git repository with a stub EPUB builder. Git detected the moves in the first commit as 100% identical renames.

> the "move cover pages" commit still contains both file moves and file edits...
>
> also, swapping files seems to break git history, so when we have to swap files, then we have to split the "move files" commit into two commits
>
> also, the "move cover pages" script should be more verbose, specifically, it should print commands to revert all its non-git changes, for example
> `echo swapping pages 209 and 211 && mmv "055-merge-scans/209.tiff*" "055-merge-scans/tmp.211.tiff#1" && mmv "055-merge-scans/211.tiff*" "055-merge-scans/209.tiff#1" && mmv "055-merge-scans/tmp.211.tiff*" "055-merge-scans/211.tiff#1" && mv -vn 090-ocr/209.hocr 090-ocr/tmp.211.hocr && mv -vn 090-ocr/211.hocr 090-ocr/209.hocr && mv -vn 090-ocr/tmp.211.hocr 090-ocr/211.hocr  && sed -i s/211.tiff/209.tiff/ 090-ocr/209.hocr && sed -i s/211.tiff/209.tiff/ 090-ocr/209.hocr`
>
> reverting the git changes is as trivial as "git reset --hard HEAD\~2" or so

<details><summary>2 previous messages</summary>

> I’ll check what Git stages when a moved file already has edits. I’ll also split swaps into two move commits and print recovery commands for changes outside Git.
>
> <details><summary>Edited a file, explored 2 files, ran 4 commands</summary>
>
> - Ran `cat scripts/move-cover-pages.py; git status --short -- scripts/move-cover-pages.py`
>
> - Ran `python3 - <<'PY'
> import subprocess as s, tempfile
> from pathlib import Path
> with tempfile.TemporaryDirectory() as d:
>  p=Path(d); (p/'a').write_text('index')
>  def g(*args): return s.check_output(['git',*args],cwd=d).decode().strip()
>  g('init','-q'); g('add','a'); g('-c','user.name=T','-c','user.email=t@t','commit','-qm','test'); (p/'a').write_text('worktree'); g('mv','a','b')
>  print(g('show',':b'),g('diff','--cached','--name-status'))
> PY`
>
> - Wrote `./scripts/move-cover-pages.py` (+72 -27)
>
> - Ran `sed -n '145,265p' scripts/move-cover-pages.py
> git diff --no-index --check /dev/null scripts/move-cover-pages.py`
>
> <details><summary>Explored 2 files</summary>
>
> - Read `/home/user/src/archive-hocr-tools/bin/hocr-to-epub-fxl`
> - Read `./.gitignore`
>
> </details>
>
> - Wrote `./scripts/move-cover-pages.py` (+2 -3)
>
> - Ran `python3 - <<'PY'
> from pathlib import Path
> import subprocess as sp
> import tempfile
> import sys
> import shutil
> import re
>
> script = Path('scripts/move-cover-pages.py').resolve()
> with tempfile.TemporaryDirectory() as temp:
>     root = Path(temp)
>     def run(*args):
>         return sp.check_output(args, cwd=root, text=True)
>     def write(path, data):
>         file = root / path
>         file.parent.mkdir(parents=True, exist_ok=True)
>         file.write_text(data)
>     run('git', 'init', '-q')
>     run('git', 'config', 'user.email', 'test@example.com')
>     run('git', 'config', 'user.name', 'Test')
>     write('config.toml', 'num_pages = 208\n')
>     for num in (209, 211):
>         write(f'055-merge-scans/{num}.tiff', f'image {num}')
>         write(f'OEBPS/{num}.xhtml', f'original {num}')
>         write(f'090-ocr/{num}.hocr', f"""<div title='image "../055-merge-scans/{num}.tiff"; bbox 0 0 1 1'>{num}</div>""")
>     write('bin/100-hocr2epub.py', """
> from pathlib import Path
> assert Path('055-merge-scans/209.tiff').read_text() == 'image 211'
> assert Path('055-merge-scans/211.tiff').read_text() == 'image 209'
> assert '../055-merge-scans/209.tiff' in Path('090-ocr/209.hocr').read_text()
> assert Path('OEBPS/211.xhtml').read_text() == 'edited front'
> Path('OEBPS/211.xhtml').write_text('rebuilt')
> Path('META-INF').mkdir()
> Path('META-INF/container.xml').touch()
> Path('index.xhtml').touch()
> Path('mimetype').touch()
> """)
>     run('git', 'add', 'OEBPS', 'config.toml', '090-ocr/211.hocr')
>     run('git', 'commit', '-qm', 'fixture')
>     original = run('git', 'rev-parse', 'HEAD').strip()
>     write('OEBPS/209.xhtml', 'edited front')
>     original_files = {str(path.relative_to(root)): path.read_bytes()
>                       for folder in ('OEBPS', '090-ocr', '055-merge-scans')
>                       for path in (root / folder).iterdir()}
>     output = run(sys.executable, script, '--old-cover-inside-back-page', '211')
>     backup = Path(re.search(r'^Recovery copies: (.+)$', output, re.M)[1])
>     try:
>         assert run('git', 'log', '-4', '--format=%s').splitlines() == [
>             'rebuild EPUB files', 'patch cover pages', 'move cover pages',
>             'move cover pages to temporary paths']
>         for before, after in (('HEAD~4', 'HEAD~3'), ('HEAD~3', 'HEAD~2')):
>             assert all(line.startswith('R100\t') for line in
>                        run('git', 'diff', '--name-status', '-M100%', before, after).splitlines())
>         assert run('git', 'show', 'HEAD~2:OEBPS/211.xhtml') == 'original 209'
>         run('git', 'reset', '--hard', original)
>         commands = output.split('after restoring the Git revision above:\n', 1)[1].split('\n+ ', 1)[0].strip()
>         run('bash', '-c', commands)
>         for name, contents in original_files.items():
>             assert (root / name).read_bytes() == contents, name
>         assert not list(root.glob('.move-cover-pages-*'))
>     finally:
>         shutil.rmtree(backup)
> print('Verified pure renames in both swap commits and restored the original tracked edits and untracked files using the printed commands.')
> PY
> git diff --no-index --check /dev/null scripts/move-cover-pages.py`
>
> </details>
</details>

Swaps now use two commits: `move cover pages to temporary paths` and `move cover pages`. Git can detect each step as a rename because each destination is vacant in the preceding commit. hOCR and config edits still go into `patch cover pages`.

The script now logs moves and patches, prints the starting Git revision, and saves recovery copies in a temporary directory. It prints shell commands to restore untracked migration files and affected local edits after you restore that Git revision.

Verified the 209↔211 swap in a temporary repository. Git reported only `R100` renames in both move commits, and the printed commands restored the original files byte-for-byte. The test used a stub EPUB builder, so recovery of caches created by the real converter was not verified.

> ok, but the script should not store the "undo" files in /tmp/ because a system reboot (or crash) would remove these files! so the "undo" files should be stored in the workdir
>
> also, the script should produce an "undo-move-pages" python script, probably inside the "undo" directory in the workdir. this "undo" python script runs "git reset --hard {git_revision_before_migration}" and then reverts all the non-git changes

<details><summary>2 previous messages</summary>

> I’ll store each recovery bundle in the book checkout and generate an executable Python script that resets Git to the starting revision and restores the saved files.
>
> <details><summary>Edited a file, ran 2 commands</summary>
>
> - Wrote `./scripts/move-cover-pages.py` (+57 -27)
> - Wrote `./scripts/move-cover-pages.py` (+1 -1)
> - Ran `python3 - <<'PY'
> from pathlib import Path
> import subprocess as sp
> import tempfile
> import sys
>
> script = Path('scripts/move-cover-pages.py').resolve()
> for fail_rebuild in (False, True):
>     with tempfile.TemporaryDirectory() as temp:
>         root = Path(temp)
>         def run(*args, check=True, cwd=root):
>             return sp.run(args, cwd=cwd, check=check, capture_output=True, text=True)
>         def write(path, data):
>             file = root / path
>             file.parent.mkdir(parents=True, exist_ok=True)
>             file.write_text(data)
>         run('git', 'init', '-q')
>         run('git', 'config', 'user.email', 'test@example.com')
>         run('git', 'config', 'user.name', 'Test')
>         write('config.toml', 'num_pages = 208\n')
>         for num in (209, 211):
>             write(f'055-merge-scans/{num}.tiff', f'image {num}')
>             write(f'OEBPS/{num}.xhtml', f'original {num}')
>             write(f'090-ocr/{num}.hocr', f"""<div title='image "../055-merge-scans/{num}.tiff"; bbox 0 0 1 1'>{num}</div>""")
>         write('bin/100-hocr2epub.py', 'raise SystemExit(1)\n' if fail_rebuild else """
> from pathlib import Path
> assert Path('055-merge-scans/209.tiff').read_text() == 'image 211'
> assert '../055-merge-scans/209.tiff' in Path('090-ocr/209.hocr').read_text()
> assert Path('OEBPS/211.xhtml').read_text() == 'edited front'
> Path('OEBPS/211.xhtml').write_text('rebuilt')
> Path('META-INF').mkdir()
> Path('META-INF/container.xml').touch()
> Path('index.xhtml').touch()
> Path('mimetype').touch()
> """)
>         run('git', 'add', 'OEBPS', 'config.toml', '090-ocr/211.hocr')
>         run('git', 'commit', '-qm', 'fixture')
>         original = run('git', 'rev-parse', 'HEAD').stdout
>         write('OEBPS/209.xhtml', 'edited front')
>         before = {path.relative_to(root): path.read_bytes()
>                   for folder in ('OEBPS', '090-ocr', '055-merge-scans')
>                   for path in (root / folder).iterdir()}
>         result = run(sys.executable, script, '--old-cover-inside-back-page', '211', check=False)
>         assert result.returncode == int(fail_rebuild), result.stderr
>         undo, = root.glob('undo-move-pages-*/undo-move-pages.py')
>         assert str(undo) in result.stdout
>         assert (undo.parent / 'files/055-merge-scans/211.tiff').is_file()
>         run(undo, cwd=root.parent)
>         assert run('git', 'rev-parse', 'HEAD').stdout == original
>         assert all((root / path).read_bytes() == data for path, data in before.items())
>         assert not (root / 'index.xhtml').exists()
>         assert undo.is_file()
> print('Persistent undo restored Git and local files after a successful swap and after a failed rebuild.')
> PY
> git diff --no-index --check /dev/null scripts/move-cover-pages.py`
> - Wrote `./scripts/move-cover-pages.py` (+10 -3)
> - Ran `python3 - <<'PY'
> from pathlib import Path
> import tempfile
> import subprocess as s
> import sys
> migration = Path('scripts/move-cover-pages.py').resolve()
> with tempfile.TemporaryDirectory() as temp:
>     root = Path(temp)
>     def run(*args, check=True):
>         return s.run(args, cwd=root, check=check, capture_output=True, text=True)
>     run('git', 'init', '-q')
>     run('git', 'config', 'user.email', 'test@example.com')
>     run('git', 'config', 'user.name', 'Test')
>     (root/'config.toml').write_text('num_pages = 208\n')
>     (root/'OEBPS').mkdir()
>     (root/'OEBPS/209.xhtml').write_text('original')
>     (root/'OEBPS/extra').write_text('preexisting')
>     (root/'bin').mkdir()
>     (root/'bin/100-hocr2epub.py').write_text("""
> from pathlib import Path
> Path('OEBPS/extra').write_text('modified')
> Path('OEBPS/partial').touch()
> Path('index.xhtml').touch()
> raise SystemExit(1)
> """)
>     run('git', 'add', 'config.toml', 'OEBPS/209.xhtml')
>     run('git', 'commit', '-qm', 'fixture')
>     result = run(sys.executable, migration, check=False)
>     assert result.returncode == 1
>     undo, = root.glob('undo-move-pages-*/undo-move-pages.py')
>     run(undo)
>     assert (root/'OEBPS/209.xhtml').read_text() == 'original'
>     assert (root/'OEBPS/extra').read_text() == 'preexisting'
>     assert not (root/'OEBPS/partial').exists()
>     assert not (root/'index.xhtml').exists()
> print('Undo also restores pre-existing untracked EPUB files and removes partial rebuild outputs.')
> PY`
>
> </details>
</details>

The migration now creates an `undo-move-pages-*` directory in the book checkout before making changes. It stores recovery copies there and prints the path to the executable `undo-move-pages.py`.

Running that script resets Git to the exact pre-migration commit, restores saved local files, and removes files added under the EPUB output paths. It leaves the recovery bundle in place.

Verified undo after a successful swap and after a rebuild failed with partial output. Converter caches outside the EPUB output paths are outside the undo script’s scope.

> ok!
>
> nitpick: the script should avoid printing absolute file paths. instead, it should print file paths relative to the current workdir
>
> example:
> `To undo the migration and reset Git, run /path/to/undo-move-pages-q1x3_9_n/undo-move-pages.py`
> should be
> `To undo the migration and reset Git, run undo-move-pages-q1x3_9_n/undo-move-pages.py`
>
> example:
> `+ git mv -- /path/to/undo-move-pages-q1x3_9_n/moves/8/209.avif OEBPS/images/211.avif`
> should be
> `+ git mv -- undo-move-pages-q1x3_9_n/moves/8/209.avif OEBPS/images/211.avif`

<details><summary>2 previous messages</summary>

> I’ll make the logged paths relative to the workdir, including the undo command and temporary rename paths.
>
> <details><summary>Edited a file, ran a command</summary>
>
> - Wrote `./scripts/move-cover-pages.py` (+3 -3)
> - Ran `python3 - <<'PY'
> import os
> from pathlib import Path
> import tempfile
> import subprocess as sp
> import sys
>
> script = Path('scripts/move-cover-pages.py').resolve()
> with tempfile.TemporaryDirectory() as tmp:
>     root = Path(tmp)
>     def run(*args, check=True):
>         return sp.run(args, cwd=root, capture_output=True, text=True, check=check)
>     run('git', 'init', '-q')
>     run('git', 'config', 'user.email', 'test@example.com')
>     run('git', 'config', 'user.name', 'Test')
>     (root/'config.toml').write_text('num_pages = 208\n')
>     (root/'OEBPS').mkdir()
>     (root/'OEBPS/209.xhtml').write_text('front')
>     (root/'OEBPS/211.xhtml').write_text('flap')
>     (root/'bin').mkdir()
>     (root/'bin/100-hocr2epub.py').write_text('raise SystemExit(1)\n')
>     run('git', 'add', 'config.toml', 'OEBPS')
>     run('git', 'commit', '-qm', 'fixture')
>     result = run(sys.executable, script, '--old-cover-inside-back-page', '211', check=False)
>     assert result.returncode == 1
>     undo, = root.glob('undo-move-pages-*/undo-move-pages.py')
>     relative = undo.relative_to(root)
>     assert f'To undo the migration and reset Git, run {relative}' in result.stdout
>     assert f'+ git mv -- {relative.parent}/moves/0/209.xhtml OEBPS/211.xhtml' in result.stdout
>     assert tmp not in result.stdout
>     run(str(relative))
>     assert (root/'OEBPS/209.xhtml').read_text() == 'front'
> print('Verified relative undo and swap paths, and ran the printed undo command.')
> PY`
>
> </details>
</details>

The migration now logs paths relative to the workdir, including the undo command, temporary `git mv` paths, and EPUB builder command. Verified the output in a test swap and ran the printed undo command successfully.

> ok, the message `To undo the migration and reset Git, run undo-move-pages-gld2nc0x/undo-move-pages.py` should be printed again at the end of the script run

<details><summary>2 previous messages</summary>

> I’ll repeat the undo command when the script exits, including when a move or rebuild fails after recovery is prepared.
>
> <details><summary>Edited a file, ran a command</summary>
>
> - Wrote `./scripts/move-cover-pages.py` (+4 -1)
> - Ran `python3 - <<'PY'
> from pathlib import Path
> import tempfile
> import subprocess as sp
> import sys
>
> script = Path('scripts/move-cover-pages.py').resolve()
> with tempfile.TemporaryDirectory() as tmp:
>     root = Path(tmp)
>     def run(*args, check=True):
>         return sp.run(args, cwd=root, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, check=check)
>     run('git', 'init', '-q')
>     run('git', 'config', 'user.email', 'test@example.com')
>     run('git', 'config', 'user.name', 'Test')
>     run('git', 'commit', '--allow-empty', '-qm', 'fixture')
>     (root/'bin').mkdir()
>     builder = root/'bin/100-hocr2epub.py'
>     for fail in (True, False):
>         builder.write_text('raise SystemExit(1)\n' if fail else """
> from pathlib import Path
> for name in ('META-INF/container.xml', 'OEBPS/package.opf', 'index.xhtml', 'mimetype'):
>     path = Path(name)
>     path.parent.mkdir(exist_ok=True)
>     path.touch()
> """)
>         result = run(sys.executable, script, '--rebuild-only', check=False)
>         assert result.returncode == int(fail), result.stdout
>         lines = result.stdout.splitlines()
>         messages = [line for line in lines if line.startswith('To undo the migration')]
>         assert len(messages) == 2 and messages[0] == messages[1] == lines[-1], result.stdout
> print('Undo command is the final line after both successful and failed rebuilds.')
> PY`
>
> </details>
</details>

The script now prints the same relative undo command when recovery is prepared and again as the final line. Verified this for both successful and failed rebuilds.
