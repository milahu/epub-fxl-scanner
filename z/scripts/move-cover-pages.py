#!/usr/bin/env python3
"""Migrate a book checkout's legacy cover page numbers and rebuild its EPUB."""

import argparse
import atexit
from pathlib import Path
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib

SCANNER_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCANNER_ROOT / "src"))
from epub_fxl_scanner.shared import _expand_config_references


CONFIG = Path("config.toml")
COVER_KEYS = {
    "front_cover_page": ("cover_outside_front_page", 2),
    "back_cover_page": ("cover_outside_backspine_page", 1),
}
PAGE_GROUPS = {
    "cover": 1,
    "jacket": 5,
}
PAGE_POSITIONS = ("inside_back", "outside_backspine", "outside_front", "inside_front")
PAGE_GLOBS = (
    "055-merge-scans/*.tiff",
    "055-merge-scans/*.avif",
    "090-ocr/*.hocr",
    "OEBPS/images/*.avif",
    "OEBPS/*.xhtml",
)
EPUB_OUTPUTS = ("META-INF", "OEBPS", "index.xhtml", "mimetype")
PAGE_PREFIX = re.compile(r"^[0-9]+")
HOCR_IMAGE = re.compile(rb'(\btitle\s*=\s*[\x27"]image\s+(?:"|&quot;))([^";]+?)(?="|&quot;)')


def git(*args, **kwargs):
    if "stdout" not in kwargs:
        print("+ " + shlex.join(["git", *map(str, args)]), flush=True)
    return subprocess.run(["git", *args], check=True, **kwargs)


def index_is_clean():
    result = subprocess.run(["git", "diff", "--cached", "--quiet", "--"])
    if result.returncode not in (0, 1):
        result.check_returncode()
    return result.returncode == 0


def require_clean_index():
    if not index_is_clean():
        raise ValueError("the Git index already contains staged changes")


def migrated_config(contents, source_overrides):
    old_values = tomllib.loads(contents)
    legacy_keys = COVER_KEYS.keys() & old_values.keys()
    if not legacy_keys:
        # An upstream merge may have updated the config before the files.
        new_pages = _expand_config_references(old_values)
        old_pages = {
            "front_cover_page": new_pages["num_pages"] + 1,
            "back_cover_page": new_pages["num_pages"] + 2,
        }
        return contents, cover_page_numbers(old_pages, new_pages, source_overrides)

    # Preserve the surrounding TOML and use explicit defaults so references to
    # the old keys can also be updated (for example spine_cover_page).
    newline = "\r\n" if "\r\n" in contents else "\n"
    settings = []
    for old_key, (new_key, offset) in COVER_KEYS.items():
        if old_key in legacy_keys:
            assignment = rf'(?m)^[ \t]*(?:{old_key}|"{old_key}"|\'{old_key}\')[ \t]*=[^\r\n]*(?:\r?\n|$)'
            contents = re.sub(assignment, "", contents, count=1)
            contents = re.sub(rf"(?<!\{{)\{{{old_key}\}}(?!\}})", "{" + new_key + "}", contents)
        if new_key not in old_values:
            if "cover_inside_back_page" in old_values:
                expression = f"{{cover_inside_back_page}} + {offset}"
            else:
                expression = f"{{num_pages}} + {offset + 1}"
            settings.append(f'{new_key} = {{ expr = "{expression}" }}')

    for key, default in (
        ("cover_has_inside", "false"),
        ("cover_has_jacket", "false"),
        ("extra_cover_pages", "[]"),
    ):
        if key not in old_values:
            settings.append(f"{key} = {default}")

    if settings:
        contents = newline.join([*settings, "", contents])

    new_values = tomllib.loads(contents)
    if new_values.keys() & COVER_KEYS.keys():
        raise ValueError("could not remove the legacy cover assignments from config.toml")
    return contents, cover_page_numbers(
        _expand_config_references(old_values), _expand_config_references(new_values),
        source_overrides,
    )


def cover_page_numbers(old_pages, new_pages, source_overrides):
    sources = {
        new_key: old_pages[old_key]
        for old_key, (new_key, _) in COVER_KEYS.items()
        if old_key in old_pages
    }
    sources.update(source_overrides)
    targets = {}
    for group, first_page_offset in PAGE_GROUPS.items():
        inside_back = new_pages.get(
            f"{group}_inside_back_page", new_pages["num_pages"] + first_page_offset
        )
        for offset, position in enumerate(PAGE_POSITIONS):
            key = f"{group}_{position}_page"
            targets[key] = new_pages.get(key, inside_back + offset)

    page_numbers = {}
    destinations = set()
    for key, source in sources.items():
        target = targets[key]
        if any(type(page) is not int or page < 1 for page in (source, target)):
            raise ValueError(f"source and destination for {key} must be positive integer page numbers")
        if source in page_numbers or target in destinations:
            raise ValueError(f"duplicate cover source or destination for {key}: {source} -> {target}")
        page_numbers[source] = target
        destinations.add(target)
    return page_numbers


def renumber(filename, page_numbers):
    prefix = PAGE_PREFIX.match(filename)
    if prefix is None:
        return filename
    number = int(prefix[0])
    target = page_numbers.get(number, number)
    if target == number:
        return filename
    return str(target).zfill(len(prefix[0])) + filename[prefix.end():]


def plan_moves(page_numbers, tracked):
    moves = {}
    for pattern in PAGE_GLOBS:
        for path in sorted(Path(".").glob(pattern)):
            if not path.is_file():
                continue
            target = path.with_name(renumber(path.name, page_numbers))
            if target != path:
                moves[path] = target

    for target in moves.values():
        if target not in moves and (target.exists() or target.is_symlink() or target in tracked):
            raise ValueError(f"cover destination already exists: {target}")
    if len(set(moves.values())) != len(moves):
        raise ValueError("multiple cover files have the same destination")

    return moves


def move_files(moves, tracked, temporary):
    def move(source, target, is_tracked):
        if is_tracked:
            git("mv", "--", source, target)
        else:
            print("+ " + shlex.join(["mv", "--", str(source), str(target)]), flush=True)
            source.rename(target)

    # Keep paths vacated in one commit out of that commit's destinations.
    # Otherwise Git can report a swap as edits to two existing paths.
    occupied = moves.keys() & set(moves.values())
    temporary_paths = {}
    if occupied:
        temporary.mkdir()
        for index, source in enumerate(sorted(occupied)):
            intermediate = temporary / str(index) / source.name
            intermediate.parent.mkdir()
            move(source, intermediate, source in tracked)
            temporary_paths[source] = intermediate
        if not index_is_clean():
            git("commit", "-m", "move cover pages to temporary paths")
        require_clean_index()

    for source, target in moves.items():
        move(temporary_paths.get(source, source), target, source in tracked)
    if occupied:
        for intermediate in temporary_paths.values():
            intermediate.parent.rmdir()
        temporary.rmdir()
    if not index_is_clean():
        git("commit", "-m", "move cover pages")
    require_clean_index()


def git_paths(*args):
    output = git(*args, stdout=subprocess.PIPE).stdout
    return {Path(os.fsdecode(path)) for path in output.split(b"\0") if path}


def prepare_recovery(moves, tracked, config_changed):
    affected = set(moves)
    if config_changed:
        affected.add(CONFIG)
    dirty = git_paths("diff", "--name-only", "-z", "--", *sorted(affected), *EPUB_OUTPUTS)
    untracked_outputs = git_paths("ls-files", "--others", "-z", "--", *EPUB_OUTPUTS)
    originals = (affected - tracked) | dirty | untracked_outputs
    removals = set(moves.values()) - tracked
    original_head = git("rev-parse", "HEAD", stdout=subprocess.PIPE).stdout.decode().strip()
    recovery = Path(os.path.relpath(tempfile.mkdtemp(prefix="undo-move-pages-", dir=".")))
    backups = []
    for path in sorted(originals):
        if not path.exists() and not path.is_symlink():
            removals.add(path)
            continue
        saved = recovery / "files" / path
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, saved, follow_symlinks=False)
        backups.append(str(path))

    undo_script = recovery / "undo-move-pages.py"
    undo_script.write_text(f'''#!/usr/bin/env python3
"""Reset Git to the pre-migration revision and restore local files."""

from pathlib import Path
import os
import shutil
import subprocess


def main():
    recovery = Path(__file__).resolve().parent
    workdir = recovery.parent
    revision = {original_head!r}
    removals = set({sorted(map(str, removals))!r})
    backups = {backups!r}
    original_untracked_outputs = set({sorted(map(str, untracked_outputs))!r})

    print(f"Resetting Git to {{revision}}", flush=True)
    subprocess.run(["git", "reset", "--hard", revision], cwd=workdir, check=True)
    output = subprocess.check_output(
        ["git", "ls-files", "--others", "-z", "--", *{EPUB_OUTPUTS!r}], cwd=workdir
    )
    current_untracked_outputs = {{os.fsdecode(path) for path in output.split(b"\\0") if path}}
    removals.update(current_untracked_outputs - original_untracked_outputs)
    for name in sorted(removals):
        (workdir / name).unlink(missing_ok=True)
    for name in backups:
        target = workdir / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.unlink(missing_ok=True)
        shutil.copy2(recovery / "files" / name, target, follow_symlinks=False)
        print(f"Restored {{name}}")
    temporary = recovery / "moves"
    if temporary.exists():
        shutil.rmtree(temporary)


if __name__ == "__main__":
    main()
''', encoding="utf-8")
    undo_script.chmod(0o700)
    print(f"Git revision before migration: {original_head}", flush=True)
    undo_message = "To undo the migration and reset Git, run " + shlex.join([str(undo_script)])
    print(undo_message, flush=True)
    atexit.register(print, undo_message, flush=True)
    return recovery


def patch_hocr(contents, page_numbers):
    def replace(match):
        directory, _, filename = match[2].rpartition(b"/")
        if directory.rsplit(b"/", 1)[-1] != b"055-merge-scans" or not filename.endswith(b".tiff"):
            return match[0]
        new_name = renumber(filename.decode("utf-8"), page_numbers).encode("utf-8")
        return match[1] + directory + b"/" + new_name

    return HOCR_IMAGE.sub(replace, contents)


def migrate(source_overrides):
    original_config = CONFIG.read_bytes().decode("utf-8")
    contents, page_numbers = migrated_config(original_config, source_overrides)
    tracked = git_paths("ls-files", "-z", "--", ".")
    moves = plan_moves(page_numbers, tracked)
    patches = {}
    for source, target in moves.items():
        if source.suffix == ".hocr":
            original = source.read_bytes()
            updated = patch_hocr(original, page_numbers)
            if updated != original:
                patches[target] = updated

    recovery = prepare_recovery(moves, tracked, contents != original_config)
    move_files(moves, tracked, recovery / "moves")

    for target, updated in patches.items():
        print(f"Patching hOCR image paths in {target}", flush=True)
        target.write_bytes(updated)

    stage = [target for source, target in moves.items() if source in tracked and target in patches]
    if contents != original_config:
        print(f"Migrating {CONFIG}", flush=True)
        CONFIG.write_bytes(contents.encode("utf-8"))
        if CONFIG in tracked:
            stage.append(CONFIG)
    if stage:
        git("add", "--", *stage)
    if not index_is_clean():
        git("commit", "-m", "patch cover pages")


def rebuild():
    require_clean_index()
    builder = Path("bin/100-hocr2epub.py")
    if not builder.is_file():
        builder = SCANNER_ROOT / builder
    print("+ " + shlex.join([os.path.relpath(sys.executable), os.path.relpath(builder)]), flush=True)
    subprocess.run([sys.executable, builder], check=True)
    require_clean_index()
    git("add", "-A", "--", *EPUB_OUTPUTS)
    if not index_is_clean():
        git("commit", "-m", "rebuild EPUB files")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=(
            "If config.toml already uses the new cover keys, leave it untouched "
            "and locate the old covers at num_pages + 1 and num_pages + 2."
        ),
    )
    parser.add_argument("--rebuild-only", action="store_true", help="retry the rebuild after migrating")
    for group in PAGE_GROUPS:
        for position in PAGE_POSITIONS:
            key = f"{group}_{position}_page"
            parser.add_argument(
                "--old-" + key.replace("_", "-"),
                dest=key, type=int, metavar="PAGE", default=argparse.SUPPRESS,
                help=f"source page number for {key}",
            )
    args = parser.parse_args()
    source_overrides = vars(args).copy()
    del source_overrides["rebuild_only"]
    if args.rebuild_only and source_overrides:
        parser.error("source page overrides require a migration")
    try:
        require_clean_index()
        if args.rebuild_only:
            prepare_recovery({}, set(), False)
        else:
            migrate(source_overrides)
        rebuild()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
