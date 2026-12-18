# Add Amazon metadata importer

> add a python script `bin/import-metadata.py` to import book metadata from amazon.de (or amazon.com) to `config.toml`
>
> such a script is useful to speed up the initialization of a new book-scanning project, so later i want to re-use its functions in a `bin/init-book-repo.py` script (but that is out of scope for now)
>
> the amazon-importer should use [https://github.com/kovidgoyal/calibre/blob/master/src/calibre/ebooks/metadata/sources/amazon.py](https://github.com/kovidgoyal/calibre/blob/master/src/calibre/ebooks/metadata/sources/amazon.py)
>
> the calibre pythonpath is `os.environ["CALIBRE_PYTHONPATH"]`. calibre is a large project, with 40 MB of source code, so i do not want to add it as a gitmodule to my `epub-fxl-scanner` repo, but the "installation" of the calibre source tree should be done in `shell.nix`, for example calibre's amazon.py file is at `"${calibre}/lib/calibre/calibre/ebooks/metadata/sources/amazon.py"` so the `CALIBRE_PYTHONPATH` env is `"${calibre}/lib/calibre"` so we can do `import calibre.ebooks.metadata.sources.amazon` etc
>
> so far, for this task, i have been using the python script `parse_amazon.py` (in workdir) to convert amazon HTML files to markdown files (the output files are written with a .txt file extension)
>
> the new importer script should update all config values in config.toml, for example it should:
>
> - set `config.isbn` to the ISBN-13 number
> - set `config.title` to the main book title (the title part before ":")
> - set `config.subtitle` to the book subtitlte (the optinal title part after ":")
> - set `config.author`
> - ...
>
> the new importer should accept a positional CLI argument with one of:
>
> - a path to a local HTML file (which was downloaded manually by the user)
> - an URL to an amazon product page (then the HTML is fetched from that URL)
> - an ISBN number (ISBN-13 or ISBN-10) (usually the amazon product pages have the URL format `f"https://www.amazon.de/dp/{isbn_10}"` so in most cases we can derive the amazon product URL from the ISBN number)
>
> you can use the example files in the directories
>
> - example-amazon-html-files
> - example-amazon-txt-files (output files of parse_amazon.py)

<details><summary>8 previous messages</summary>

> I’ll inspect the config schema, sample pages, and Calibre’s parser, then build the importer and test it against the local examples.
>
> <details><summary>Ran 7 commands</summary>
>
> - Ran `ls; ls bin; cat shell.nix; ls example-amazon* | head -40; git status --short; which nix-shell; echo $CALIBRE_PYTHONPATH; ls /nix/store/*/lib/calibre/calibre/ebooks/metadata/sources/amazon.py`
> - Ran `head -110 config.toml; ls calibre |head; head -50 example-amazon-txt-files/Blink*; which python3 calibre-debug; python3 -c 'import lxml,tomlkit,requests'; find calibre -name amazon.py |head; head -70 parse_amazon.py`
> - Ran `sed -n '80,260p' parse_amazon.py; readlink -f $(which calibre-debug); calibre-debug -c 'import sys, calibre.ebooks.metadata.sources.amazon as a; print(a.__file__); import tomlkit' ; python3 -c 'import tomlkit,requests'; ls -a |grep env; ls src; grep -nE 'def (parse|__init__)' calibre/src/calibre/ebooks/metadata/sources/amazon.py |head -40`
> - Ran `a=$(dirname $(dirname $(readlink -f $(which calibre))))/lib/calibre/calibre/ebooks/metadata/sources/amazon.py; sed -n '220,263p;515,554p;1086,1138p' $a; ls -d /nix/store/*tomlkit*/lib/python*/site-packages |tail; ls src/epub*; head -35 bin/update-readme.py; grep -nE 'author|extent|date' src/epub*/config.py|head -30`
> - Ran `a=$(dirname $(dirname $(readlink -f $(which calibre))))/lib/calibre/calibre/ebooks/metadata/sources/amazon.py; sed -n '187,222p;458,501p;587,610p;1040,1089p' $a; grep -nE 'author|extent|edition|description' src/epub*/shared.py|head -35; grep -nE 'author|extent|edition|description' bin/update-readme.py|tail -24; calibre-debug -c 'import sys;print(sys.argv)' -- foo bar; head -25 malcolm*/config.toml`
> - Ran `a=$(dirname $(dirname $(readlink -f $(which calibre))))/lib/calibre/calibre/ebooks/metadata/sources/amazon.py; sed -n '135,187p;615,666p' $a; grep -nE 'def .*isbn' ${a%/sources/*}/__init__.py; head -55 src/epub*/shared.py; grep -E 'canonical|id="bylineInfo"|class="author |class="contribution|id="productSubtitle"|id="productTitle"' example-amazon-html-files/Blink*|cut -c1-220|head -16; python3 -V; cat src/epub*/__init__.py|head`
> - Ran `a=$(dirname $(dirname $(readlink -f $(which calibre))))/lib/calibre/calibre/ebooks/metadata/sources/amazon.py; sed -n '455,474p' ${a%/sources/*}/__init__.py; sed -n '499,514p' $a; grep -A7 'class="author notFaded' example-amazon-html-files/ABC*|cut -c1-200|head -18; grep -h '^- ' example-amazon-txt-files/* |cut -d: -f1|sort|uniq -c|sort -rn|head -25; grep -n 'original' config.toml; ls example-amazon-html-files|wc -l; cat $(dirname $(readlink -f $(which calibre)))/.calibre-debug-wrapped|head -22`
>
> </details>
>
> The installed Calibre version lacks the `cache_path` option used by `parse_amazon.py`. I’ll pass downloaded and saved HTML through the same parser and run it with Calibre’s bundled Python environment so its dependencies stay separate from the scanner’s.
>
> <details><summary>Ran 9 commands</summary>
>
> - Ran `sed -n '280,300p' config.toml; grep -h '^- Auflage' example-amazon-txt-files/*|sort|uniq -c|head -25; grep -h -A2 'class="author notFaded' example-amazon-html-files/*|grep -oE '\([^()<>]{2,30}\)</?|(\([^()<>]{2,30}\)), ' |sort|uniq -c|sort -rn|head -22; echo 'import sys; print(sys.argv, __name__); from calibre.utils.html2text import html2text' >/tmp/epub-test-cal.py; calibre-debug -e /tmp/epub-test-cal.py -- foo; grep -nE 'def parse_html|def parse_comments' $(dirname $(dirname $(readlink -f $(which calibre))))/lib/calibre/calibre/ebooks/metadata/sources/amazon.py; grep -n 'extent_field' -A12 bin/update-readme.py`
> - Ran `echo 'import sys; print(sys.argv, __name__); from calibre.utils.html2text import html2text' >/tmp/epub-test2-cal.py; calibre-debug -e /tmp/epub-test2-cal.py -- foo; grep -nE 'def parse_html|def parse_comments' $(dirname $(dirname $(readlink -f $(which calibre))))/lib/calibre/calibre/ebooks/metadata/sources/amazon.py; grep -A10 'def extent_field' bin/update-readme.py; grep -oE '.{0,30}Broschiert.{0,50}' example-amazon-html-files/Blink*|head -4`
> - Ran `sed -n '89,115p' $(dirname $(dirname $(readlink -f $(which calibre))))/lib/calibre/calibre/ebooks/metadata/sources/amazon.py; grep -n 'class Amazon' calibre/src/calibre/ebooks/metadata/sources/amazon.py; grep -nE 'config.toml|init-book' readme.md|head; grep -n 'def parse_details' -A12 calibre/src/calibre/ebooks/metadata/sources/amazon.py|tail -13`
> - Ran `sed -i '/^mkShell {/a\  CALIBRE_PYTHONPATH = "${calibre}/lib/calibre";\n' shell.nix
> cat >src/epub_fxl_scanner/amazon.py <<'PY'
> """Read Amazon book pages inside calibre-debug's Python environment."""
>
> import json
> import re
> import sys
> from pathlib import Path
> from queue import Queue
> from urllib.parse import urlsplit
>
> from calibre.ebooks.metadata import check_digit_for_isbn10, check_isbn, normalize_isbn
> from calibre.ebooks.metadata.sources import amazon
> from calibre.utils.browser import Browser
> from calibre.utils.html2text import html2text
> from calibre.utils.localization import lang_as_iso639_1
> from calibre.utils.logging import ANSIStream, Log
> from css_selectors import Select
>
>
> def product_url(source, domain):
>     if re.fullmatch(r"[0-9Xx\s-]+", source):
>         isbn = check_isbn(re.sub(r"[\s-]", "", source).upper())
>         if not isbn:
>             raise ValueError("Invalid ISBN checksum or length")
>         if len(isbn) == 13:
>             if not isbn.startswith("978"):
>                 raise ValueError("This ISBN has no ISBN-10 equivalent. Supply a product URL or HTML file.")
>             isbn = isbn[3:12] + check_digit_for_isbn10(isbn[3:12])
>         return f"https://www.amazon.{domain}/dp/{isbn}"
>     url = urlsplit(source)
>     if url.scheme in ("http", "https") and re.fullmatch(r"(?:www\.)?amazon\.(de|com)", url.hostname or ""):
>         return source
>     raise ValueError("Expected an existing HTML file, an amazon.de or amazon.com URL, or an ISBN")
>
>
> class BookWorker(amazon.Worker):
>     """Keep the printed edition details that Calibre normally discards."""
>
>     def parse_detail_cells(self, mi, c1, c2):
>         key = self.totext(c1, only_printable=True).strip().rstrip(":").strip()
>         self.details[key] = self.totext(c2, only_printable=True).strip()
>         super().parse_detail_cells(mi, c1, c2)
>
>
> def contributors(worker, mi):
>     roles = {
>         "autor": "author", "author": "author",
>         "herausgeber": "editor", "editor": "editor",
>         "übersetzer": "translator", "translator": "translator",
>         "einleitung": "introducer", "introduction": "introducer",
>         "compiler": "compiler",
>     }
>     people = {}
>     for entry in worker.selector("#bylineInfo .author, #byline .author"):
>         name = next(worker.selector(".contributorNameID, a.a-link-normal", root=entry), None)
>         if name is None:
>             continue
>         name = worker.totext(name).strip()
>         if not name or re.search(r"\d+ (more|mehr)$", name):
>             continue
>         role = entry.xpath('string(.//*[contains(@class,"contribution")])').strip(" (),\n\t").lower()
>         field = roles.get(role, "contributor" if role else "author")
>         if name not in people.setdefault(field, []):
>             people[field].append(name)
>     if not people:
>         people["author"] = mi.authors
>     return {key: names[0] if len(names) == 1 else names for key, names in people.items()}
>
>
> def parse_book(raw, url):
>     root = amazon.parse_html(raw)
>     canonical = root.xpath('string(//link[@rel="canonical"]/@href)') or url
>     domain = "com" if urlsplit(canonical).hostname in ("amazon.com", "www.amazon.com") else "de"
>     log = Log()
>     log.outputs = [ANSIStream(sys.stderr)]
>     results = Queue()
>     worker = BookWorker(canonical, results, None, log, 0, domain, amazon.Amazon())
>     worker.selector = Select(root)
>     worker.details = {}
>     title = root.xpath('string(//*[@id="productTitle"])')
>     binding = root.xpath('string(//*[@id="productSubtitle"])') + root.xpath('string(//*[@id="bylineInfo"])')
>     worker.parse_details(raw, root)
>     if results.empty():
>         raise ValueError("No book metadata found. Check the page for a CAPTCHA or a missing product.")
>     mi = results.get_nowait()
>     details = worker.details
>     title, _, subtitle = " ".join((title or mi.title).split()).partition(":")
>     asin = worker.amazon_id
>     data = dict(title=title.strip(), subtitle=subtitle.strip(), asin=asin,
>                 store_url=f"https://www.amazon.{domain}/dp/{asin}", **contributors(worker, mi))
>     isbn = check_isbn(details.get("ISBN-13") or mi.isbn or "") or check_isbn(asin)
>     if isbn:
>         data["isbn"] = normalize_isbn(isbn)
>     if mi.publisher:
>         data["publisher"] = mi.publisher
>     if mi.language:
>         data["language"] = lang_as_iso639_1(mi.language) or mi.language
>     if mi.comments:
>         data["description"] = html2text(mi.comments).strip()
>     date = details.get("Erscheinungstermin") or details.get("Publication date", "")
>     if year := re.search(r"\b\d{4}\b", date):
>         data["date"] = int(year[0])
>     elif mi.pubdate:
>         data["date"] = mi.pubdate.year
>     edition = details.get("Auflage") or details.get("Edition", "")
>     if edition.lower() in ("erstauflage", "first"):
>         data["edition"] = 1
>     elif number := re.match(r"\d+", edition):
>         data["edition"] = int(number[0])
>     for key in ("Seitenzahl der Print-Ausgabe", "Print length", "Paperback", "Hardcover", "Taschenbuch", "Gebundene Ausgabe"):
>         if pages := re.match(r"[\d.,]+", details.get(key, "")):
>             data["extent"] = re.sub(r"[.,]", "", pages[0]) + " pages"
>             break
>     if re.search(r"Gebundene Ausgabe|Hardcover", binding, re.I):
>         data["cover_type"] = "hardcover"
>     elif re.search(r"Taschenbuch|Broschiert|Paperback", binding, re.I):
>         data["cover_type"] = "paperback"
>     if original := details.get("Originaltitel") or details.get("Original title"):
>         data["original"] = {"title": original}
>     return data
>
>
> def read_book(source, domain):
>     if not source.startswith(("https://", "http://")) and Path(source).is_file():
>         return parse_book(Path(source).read_bytes(), "")
>     url = product_url(source, domain)
>     return parse_book(Browser().open(url, timeout=30).read(), url)
>
>
> if __name__ == "__main__":
>     try:
>         print(json.dumps(read_book(*sys.argv[1:])))
>     except Exception as error:
>         sys.exit(f"Amazon import failed: {error}")
> PY
> calibre-debug -e src/epub_fxl_scanner/amazon.py -- example-amazon-html-files/Blink* de |cut -c1-400`
> - Ran `sed -i 's/amazon.Amazon()/amazon.Amazon(None)/' src/epub*/amazon.py
> export CALIBRE_CONFIG_DIRECTORY=/tmp/epub-cal-test
> calibre-debug -e src/epub_fxl_scanner/amazon.py -- example-amazon-html-files/Blink* de |cut -c1-350,1450-; grep -nE 'def (parse_details|__init__)|self.plugin' calibre/src/calibre/ebooks/metadata/sources/amazon.py |head -15; head -25 readme.md`
> - Ran `cat >/tmp/check-books.py <<'PY'
> import runpy,glob,json
> m=runpy.run_path("src/epub_fxl_scanner/amazon.py")
> for f in glob.glob('example-amazon-html-files/*'):
>  try:
>   d=m['read_book'](f,'de')
>   d.pop('description',None)
>   print(json.dumps(d,ensure_ascii=False),flush=True)
>  except Exception as e: print('ERROR',f,str(e),flush=True)
> PY
> CALIBRE_CONFIG_DIRECTORY=/tmp/epub-cal-test calibre-debug -e /tmp/check-books.py >/tmp/book-results 2>/tmp/book-errors`
> - Ran `echo 'export CALIBRE_PYTHONPATH=$(dirname $(dirname $(readlink -f $(which calibre))))/lib/calibre
> export PYTHONPATH=$(echo /nix/store/zbna*tomlkit*/lib/python*/site-packages)
> export CALIBRE_CONFIG_DIRECTORY=/tmp/epub-cal-test' >/tmp/epub-env
> source /tmp/epub-env; python3 -c 'import tomlkit;print(dir(tomlkit.document()))'; head -4 /tmp/book-results; head -5 /tmp/book-errors; wc -l /tmp/book-results; grep -n 'tomlkit' bin/*.py|head`
> - Ran `grep '^ERROR' /tmp/book-results|cut -c1-155; grep -A8 'id="bylineInfo"' example-amazon-html-files/Schule* |cut -c1-300|head -14; grep -A6 'id="bylineInfo"' example-amazon-html-files/Abschied*|cut -c1-280; grep 'amazon.com/' /tmp/book-results|head -2; grep -v '"author"' /tmp/book-results|grep -v ERROR|cut -c1-240|head; wc -l /tmp/book-results`
> - Ran `grep -v '"isbn"' /tmp/book-results|cut -c1-245|head -13; grep -v '"extent"' /tmp/book-results|cut -c1-135|head -15; grep -n 'def parse_authors' -A37 calibre/src/calibre/ebooks/metadata/sources/amazon.py; grep -A8 'def check_isbn(' calibre/src/calibre/ebooks/metadata/__init__.py; git status --short -- shell.nix src`
>
> </details>
>
> Calibre parsed 94 of the 97 saved pages on the first pass. The other three have no author byline, so I’ll let those imports keep the available metadata and leave the author unset. I’ll also keep Amazon’s printed page count in `extent` so it won’t overwrite the scan count in `num_pages`.
>
> <details><summary>Ran 6 commands</summary>
>
> - Ran `sed -i '/    def parse_detail_cells/i\    def parse_authors(self, root):\n        # Worker rejects the entire page without a byline. Never export the placeholder.\n        self.byline = super().parse_authors(root)\n        return self.byline or ["Unknown"]\n' src/epub_fxl_scanner/amazon.py
> sed -i 's/if not people:/if not people and worker.byline:/' src/epub_fxl_scanner/amazon.py
> cat >src/epub_fxl_scanner/metadata.py <<'PY'
> """Reusable book metadata import and config updates."""
>
> import json
> import os
> import subprocess
> import tomllib
> from pathlib import Path
>
> import tomlkit
>
>
> def amazon_metadata(source, domain="de"):
>     """Read an HTML path, product URL or ISBN without changing the project."""
>     # Use Calibre's own interpreter, compiled plugins and dependencies.
>     path = Path(os.environ["CALIBRE_PYTHONPATH"])
>     debug = path.parent.parent / "bin" / "calibre-debug"
>     helper = Path(__file__).with_name("amazon.py")
>     result = subprocess.run(
>         [debug, "-e", helper, "--", source, domain],
>         env=dict(os.environ, CALIBRE_PYTHON_PATH=str(path)),
>         stdout=subprocess.PIPE, text=True, check=True,
>     )
>     # calibre-debug can print startup warnings before running the helper.
>     return json.loads(result.stdout.splitlines()[-1])
>
>
> def update_config(metadata, path="config.toml"):
>     """Merge imported fields, preserving other settings and template comments."""
>     path = Path(path)
>     config = tomlkit.parse(path.read_text()) if path.exists() else tomlkit.document()
>     new_fields = tomlkit.document()
>     for key, value in metadata.items():
>         if key == "original":
>             config.setdefault(key, tomlkit.table()).update(value)
>             continue
>         if key == "description":
>             value = tomlkit.string("\n" + value + "\n", multiline=True)
>         target = config if key in config else new_fields
>         target[key] = value
>     # Keep new top-level fields together above the scanner settings.
>     output = tomlkit.dumps(config)
>     if new_fields:
>         output = tomlkit.dumps(new_fields) + "\n" + output
>     tomllib.loads(output)
>     path.write_text(output)
> PY
> cat >bin/import-metadata.py <<'PY'
> #!/usr/bin/env python3
> """Import Amazon book metadata into the current project's config.toml."""
>
> import argparse
> import subprocess
> import sys
> from pathlib import Path
>
> sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
>
> from epub_fxl_scanner.metadata import amazon_metadata, update_config
>
>
> def main():
>     parser = argparse.ArgumentParser(description=__doc__)
>     parser.add_argument("source", help="saved HTML file, Amazon product URL, ISBN-10 or ISBN-13")
>     parser.add_argument("--domain", choices=("de", "com"), default="de",
>                         help="Amazon store for ISBN lookups (default: de)")
>     args = parser.parse_args()
>     try:
>         metadata = amazon_metadata(args.source, args.domain)
>         update_config(metadata)
>     except subprocess.CalledProcessError:
>         sys.exit(1)  # Calibre already printed the error.
>     except KeyError as error:
>         parser.error(f"Missing {error}. Run this command inside nix-shell.")
>     except (OSError, ValueError) as error:
>         parser.error(str(error))
>     print(f"Imported {metadata['title']} into config.toml")
>
>
> if __name__ == "__main__":
>     main()
> PY
> chmod +x bin/import-metadata.py
> source /tmp/epub-env; root=$PWD; tmp=$(mktemp -d); echo $tmp >/tmp/epub-test-dir; cp config.toml "$tmp"; cd "$tmp"; "$root/bin/import-metadata.py" "$root"/example-amazon-html-files/Blink*; head -15 config.toml; tail -6 config.toml; "$root/bin/import-metadata.py" "$root"/example-amazon-html-files/Blink*; "$root/bin/import-metadata.py" 9783959727274`
> - Ran `source /tmp/epub-env; calibre-debug -e /tmp/check-books.py >/tmp/book-results2 2>/tmp/book-errors2`
> - Ran `source /tmp/epub-env; calibre-debug -c 'import runpy; m=runpy.run_path("src/epub_fxl_scanner/amazon.py"); print(m["product_url"]("978-3-95972-727-3","de"),m["product_url"]("0-8044-2957-x","com")); print(m["Browser"]())'; grep -nE 'def parse_details|self.selector' calibre/src/calibre/ebooks/metadata/sources/amazon.py|head; wc -l /tmp/book-results2; cat /tmp/book-errors2|head; git diff shell.nix; grep -nE 'title|isbn|date|edition' bin/100-hocr2epub.py |head -15; ls doc |grep -E 'metadata|amazon'`
> - Ran `wc -l /tmp/book-results2; grep ERROR /tmp/book-results2; python3 - <<'PY'
> import json,collections
> ds=[json.loads(l) for l in open('/tmp/book-results2') if l.startswith('{')]
> print(collections.Counter(k for d in ds for k in d))
> for d in ds:
>  if 'contributor' in d or 'author' not in d: print(d['title'][:28],d.get('contributor'))
> PY
> source /tmp/epub-env; PYTHONPATH=$PYTHONPATH:src python3 - <<'PY'
> import tempfile,pathlib
> from epub_fxl_scanner.metadata import update_config
> p=pathlib.Path(tempfile.mkdtemp())/'test'
> update_config(dict(description='Hello """ test',author=['a','b'],original=dict(title='test')),p)
> print(p.read_text())
> PY
> nix-instantiate --parse shell.nix >/dev/null`
> - Ran `grep -A2 'class="author notFaded' example-amazon-html-files/Der\ unterird*|cut -c1-160|head -14; grep -v '"publisher"' /tmp/book-results2|cut -c1-290; grep -n -A6 'def parse_asin' calibre/src/calibre/ebooks/metadata/sources/amazon.py; grep -nE 'def (parse_comments|parse_details)' "$CALIBRE_PYTHONPATH"/calibre/ebooks/metadata/sources/amazon.py 2>/dev/null || true; git status --short -- bin/import-metadata.py src shell.nix`
> - Ran `head -25 example-amazon-txt-files/Schule*; grep -oE '.{0,55}(Herausgeber|ISBN-13|Seitenzahl der Print-Ausgabe|Erscheinungstermin).{0,90}' example-amazon-html-files/Schule*|head -10; grep -n -A24 'def parse_detail_cells' calibre/src/calibre/ebooks/metadata/sources/amazon.py; grep -n 'description =' $(cat /tmp/epub-test-dir)/config.toml -A3|cut -c1-100`
>
> </details>
>
> All 97 saved pages now parse, and 95 yielded an ISBN-13. I’ll add offline tests for URL and ISBN lookups, config preservation, and failed imports. The saved pages are from Amazon.de, so I’ll use a synthetic Amazon.com page for the English fields.
>
> <details><summary>Ran 5 commands</summary>
>
> - Ran `sed -i 's/if mi.language:/if mi.language and mi.language != "und":/;s/name = worker.totext(name).strip()/name = " ".join(worker.totext(name).split())/;s/"einleitung": "introducer", "introduction": "introducer",/"einleitung": "introducer", "introduction": "introducer",\n        "vorwort": "introducer", "foreword": "introducer",/' src/epub_fxl_scanner/amazon.py
> sed -i 's/tomlkit.string("\\n" + value + "\\n"/tomlkit.string(value + "\\n"/' src/epub_fxl_scanner/metadata.py
> mkdir -p tests
> cat >tests/test_import_metadata.py <<'PY'
> """Run with python3 -m unittest discover -s tests inside nix-shell."""
>
> import subprocess
> import tempfile
> import tomllib
> import unittest
> from pathlib import Path
>
> ROOT = Path(__file__).resolve().parents[1]
> SCRIPT = ROOT / "bin/import-metadata.py"
> PAGE = """
> <html><head><link rel="canonical" href="https://www.amazon.com/dp/080442957X"></head>
> <body><h1 id="title"><span id="productTitle">Main: Sub: Detail</span>
> <span id="productSubtitle" class="a-color-secondary">Hardcover</span></h1>
> <div id="bylineInfo">
> <span class="author"><a class="a-link-normal">Jane Doe</a><span class="contribution">(Author)</span></span>
> <span class="author"><a class="a-link-normal">Max Mustermann</a><span class="contribution">(Translator)</span></span>
> </div>
> <div data-feature-name="detailBullets"><ul class="detail-bullet-list">
> <li><span class="a-list-item"><span>Print length:</span><span>123 pages</span></span></li>
> <li><span class="a-list-item"><span>Publication date:</span><span>March 4, 2020</span></span></li>
> <li><span class="a-list-item"><span>Language:</span><span>English</span></span></li>
> </ul></div></body></html>
> """
>
>
> class ImportTest(unittest.TestCase):
>     def setUp(self):
>         directory = tempfile.TemporaryDirectory()
>         self.addCleanup(directory.cleanup)
>         self.project = Path(directory.name)
>         self.config = self.project / "config.toml"
>         self.config.write_text('title = "Old" # keep\nnum_pages = 130\n[scanner]\ndpi = 600\n')
>
>     def test_book(self):
>         (self.project / "book.html").write_text(PAGE)
>         subprocess.run([SCRIPT, "book.html"], cwd=self.project, check=True)
>         self.assertIn("# keep", self.config.read_text())
>         data = tomllib.loads(self.config.read_text())
>         self.assertEqual(data, dict(
>             title="Main", subtitle="Sub: Detail", author="Jane Doe", translator="Max Mustermann",
>             asin="080442957X", isbn="9780804429573", store_url="https://www.amazon.com/dp/080442957X",
>             date=2020, language="en", extent="123 pages", cover_type="hardcover",
>             scanner={"dpi": 600}, num_pages=130,
>         ))
>
>     def test_failure_preserves_config(self):
>         (self.project / "blocked.html").write_text("<html>Robot check</html>")
>         before = self.config.read_bytes()
>         for source in ("blocked.html", "9783959727274"):
>             result = subprocess.run([SCRIPT, source], cwd=self.project, capture_output=True)
>             self.assertNotEqual(result.returncode, 0)
>             self.assertEqual(self.config.read_bytes(), before)
> PY
> source /tmp/epub-env; python3 -m unittest discover -s tests`
> - Ran `cat >>tests/test_import_metadata.py <<'PY'
>
>     def test_remote_sources(self):
>         # Run in Calibre's environment and replace only the HTTP transport.
>         import os
>         debug = Path(os.environ["CALIBRE_PYTHONPATH"]).parents[1] / "bin/calibre-debug"
>         helper = ROOT / "src/epub_fxl_scanner/amazon.py"
>         code = """
> import io, runpy, sys
> from unittest.mock import patch
> read_book = runpy.run_path(sys.argv[1])["read_book"]
> url = "https://www.amazon.com/dp/080442957X"
> for source, domain, expected in [
>     ("978-0-8044-2957-3", "de", "https://www.amazon.de/dp/080442957X"),
>     ("080442957x", "com", url),
>     (url, "de", url),
> ]:
>     with patch.dict(read_book.__globals__, Browser=__import__("unittest.mock").mock.Mock()):
>         browser = read_book.__globals__["Browser"]()
>         browser.open.return_value = io.BytesIO(sys.argv[2].encode())
>         assert read_book(source, domain)["title"] == "Main"
>         browser.open.assert_called_once_with(expected, timeout=30)
> """
>         subprocess.run([debug, "-c", code, "--", helper, PAGE], check=True)
> PY
> sed -i 's/from unittest.mock import patch/from unittest.mock import Mock, patch/; s/Browser=__import__("unittest.mock").mock.Mock()/Browser=Mock()/' tests/test_import_metadata.py
> source /tmp/epub-env; python3 -m unittest discover -s tests; git status --short -- tests; grep 'def check_digit_for_isbn10' -A4 calibre/src/calibre/ebooks/metadata/__init__.py`
> - Ran `source /tmp/epub-env; sed "s/d.pop('description',None)/pass/" /tmp/check-books.py >/tmp/check-full-books.py; calibre-debug -e /tmp/check-full-books.py >/tmp/book-full 2>/tmp/book-full-errors && PYTHONPATH=$PYTHONPATH:src python3 - <<'PY'
> import json,tempfile,pathlib,tomllib
> from epub_fxl_scanner.metadata import update_config
> template=pathlib.Path('config.toml').read_text()
> with tempfile.TemporaryDirectory() as t:
>  p=pathlib.Path(t)/'config.toml'
>  for n,line in enumerate(open('/tmp/book-full'),1):
>   d=json.loads(line)
>   p.write_text(template)
>   update_config(d,p)
>   data=tomllib.loads(p.read_text())
>   assert data['title']==d['title'] and data['num_pages']==0
>   assert data['description'].strip()==d.get('description','').strip()
>  print(n,'roundtrips')
> PY`
> - Ran `cat src/epub*/metadata.py; grep -n 'language\|edition' /tmp/book-results2|grep '"und"'|cut -c1-90|head; git diff --check; ls -la tests; wc -l /tmp/book-full; grep -n 'def parse_html' -A11 calibre/src/calibre/ebooks/metadata/sources/amazon.py`
> - Ran `grep -h '^- Sprache' example-amazon-txt-files/Angriff* example-amazon-txt-files/Handbuch* example-amazon-txt-files/Der\ Baum*; grep -v '"language"' /tmp/book-full|cut -c1-160|head; wc -l /tmp/book-full; cat /tmp/book-full-errors|head`
>
> </details>
</details>

Added `bin/import-metadata.py` and configured `CALIBRE_PYTHONPATH` in `shell.nix`. Calibre stays an external Nix dependency.

```bash
nix-shell

bin/import-metadata.py book.html
bin/import-metadata.py https://www.amazon.de/dp/3959727275
bin/import-metadata.py 9783959727273
bin/import-metadata.py --domain com 080442957X
```

The importer updates available book metadata in `config.toml`, preserves comments and scanner settings, and separates contributor roles. Printed page counts go into `extent`, leaving `num_pages` unchanged.

Reusable functions are in `src/epub_fxl_scanner/metadata.py` for the future `init-book-repo.py`.

**Validation:** All 97 example HTML files successfully imported into temporary copies of `config.toml`. All three automated tests passed. URL fetching was tested with mocked HTTP responses, so live Amazon access remains unverified.

> i like your `amazon_metadata` function in `src/epub_fxl_scanner/metadata.py` where you call "calibre-debug" with a python helper script, so we can simplify all this because we dont need to set/get CALIBRE_PYTHONPATH at all, we can simply assume that calibre (and calibre-debug) has been installed via shell.nix
>
> nitpick: the helper script should not have the path src/epub_fxl_scanner/amazon.py, the path should be more verbose, something with metadata... maybe something like src/epub_fxl_scanner/metadata/amazon.py (assuming we will add more metadata sources in the future)
>
> nitpick: if config.isbn is an integer (without zero-padding), then it should be stored as an integer in config.toml
>
> nitpick: config.description should start with a newline and end with a newline
>
> nitpick: config.date should be the full date, for example the HTML file `"example-amazon-html-files/Wer`\
> ` zweifelt, hat schon gewonnen _ Reuther, Gerd, Reuther, Renate_ Amazon.de_ Bücher.html"` should produce `config.date = "2026-03-02"`. the corresponding markdown file `"example-amazon-txt-files/Wer zweifelt, hat schon gewonnen.3690951178.txt"` has the line `- Erscheinungstermin: 2. März 2026`
>
> nitpick: an empty subtitle should not be set like `subtitle = ""`, it should just not appear at all in config.toml (only in comments)

<details><summary>4 previous messages</summary>

> I’ll move the helper into a metadata package, use `calibre-debug` from `PATH`, and verify the TOML changes against the Reuther book and the other examples.
>
> <details><summary>Ran 8 commands</summary>
>
> - Ran `cat src/epub*/metadata.py src/epub*/amazon.py; cat tests/test_import_metadata.py; head -14 shell.nix; cat bin/import-metadata.py; git status --short -- src tests shell.nix bin/import-metadata.py; grep -hE '^- (Publication date|Erscheinungstermin)' example-amazon-txt-files/*|sort -u|head -25`
> - Ran `grep -A21 'def delocalize_datestr' calibre/src/calibre/ebooks/metadata/sources/amazon.py; grep -hE '^- (Publication date|Erscheinungstermin)' example-amazon-txt-files/*|grep -vE ': [0-9]+\. [^ ]+ [0-9]{4}$'|head -20; grep -nE 'config\.(isbn|date)' bin/*.py |head -28; which calibre-debug; cat /tmp/epub-env`
> - Ran `calibre-debug -c 'from calibre.utils.date import parse_only_date; from calibre.ebooks.metadata.sources.amazon import Worker; w=Worker("",None,None,None,0,"de",None)
> for s in ["2. März 2026","1. Oktober 2001","1. Dezember 2013","1. Januar 1949","28 Sept. 2024"]:
>  t=w.delocalize_datestr(s); print(t,parse_only_date(t,assume_utc=True))'; grep -A13 'def isbn_fields' bin/update-readme.py; grep -n 'isbn' src/epub*/shared.py|head`
> - Ran `calibre-debug -c 'from dateutil.parser import parse;print(parse("1. October 2001"))'; grep -n -A23 'def parse_only_date' calibre/src/calibre/utils/date.py; grep -n 'tomlkit' /tmp/epub-env`
> - Ran `mkdir -p src/epub_fxl_scanner/metadata
> mv src/epub_fxl_scanner/metadata.py src/epub_fxl_scanner/metadata/__init__.py
> mv src/epub_fxl_scanner/amazon.py src/epub_fxl_scanner/metadata/
> sed -i '/CALIBRE_PYTHONPATH/,+1d; /buildInputs = \[/a\    calibre # calibre-debug for import-metadata.py' shell.nix
> sed -i '/except KeyError as error:/,+1d' bin/import-metadata.py
> sed -i '/^import os$/d; /    path = Path(os.environ/d; /    debug = path.parent/d; /        env=dict(os.environ/d; s/\[debug, /["calibre-debug", /' src/epub_fxl_scanner/metadata/__init__.py
> sed -i '/        import os/d; /        debug = Path/d; s@epub_fxl_scanner/amazon.py@epub_fxl_scanner/metadata/amazon.py@; s/\[debug, /["calibre-debug", /; s/isbn="9780804429573"/isbn=9780804429573/; s/date=2020/date="2020-03-04"/' tests/test_import_metadata.py
> python3 - <<'PY'
> from pathlib import Path
> p=Path('src/epub_fxl_scanner/metadata/__init__.py')
> s=p.read_text().replace('    new_fields =', '''    if "title" in metadata and not metadata.get("subtitle"):
>         config.pop("subtitle", None)
>     new_fields =''').replace('        if key == "original":','''        if key == "subtitle" and not value:
>             continue
>         if key == "isbn" and isinstance(value, str) and value.isdecimal() and not value.startswith("0"):
>             value = int(value)
>         if key == "original":''').replace('tomlkit.string(value + "\\n", multiline=True)', '''tomlkit.string("\\n" + value.strip("\\n") + "\\n", multiline=True)''')
> p.write_text(s)
> p=p.with_name('amazon.py')
> s=p.read_text().replace('from calibre.utils.html2text', 'from calibre.utils.date import parse_date\nfrom calibre.utils.html2text').replace('title=title.strip(), subtitle=subtitle.strip(), asin=asin','title=title.strip(), asin=asin').replace('    isbn = check_isbn(details', '''    if subtitle.strip():
>         data["subtitle"] = subtitle.strip()
>     isbn = check_isbn(details''')
> a=s.index('    if year :=')
> b=s.index('    edition =',a)
> s=s[:a]+'''    # Calibre's parse_only_date shifts first/last days away from month boundaries.
>     if not date:
>         publisher = details.get("Herausgeber") or details.get("Publisher", "")
>         date = publisher.rpartition("(")[2].rstrip(")") if "(" in publisher else ""
>     if year := re.search(r"\\b\\d{4}\\b", date):
>         data["date"] = int(year[0])
>         if re.search(r"\\b\\d{1,2}\\b", date):
>             try:
>                 published = parse_date(worker.delocalize_datestr(date), assume_utc=True)
>                 data["date"] = published.date().isoformat()
>             except ValueError:
>                 pass  # Keep the known year for unrecognized date formats.
>     elif mi.pubdate:
>         data["date"] = mi.pubdate.date().isoformat()
> '''+s[b:]
> p.write_text(s)
> PY
> source /tmp/epub-env; unset CALIBRE_PYTHONPATH; python3 -m unittest discover -s tests; root=$PWD; cd $(mktemp -d); cp "$root/config.toml" .; "$root/bin/import-metadata.py" "$root"/example-amazon-html-files/Wer\ zweifelt*; head -15 config.toml; grep '^description' -A2 config.toml|cut -c1-90`
> - Ran `source /tmp/epub-env; unset CALIBRE_PYTHONPATH; sed 's@scanner/amazon.py@scanner/metadata/amazon.py@' /tmp/check-full-books.py >/tmp/check-new-books.py; calibre-debug -e /tmp/check-new-books.py >/tmp/new-books 2>/tmp/new-books-errors; wc -l /tmp/new-books; grep ERROR /tmp/new-books | head; head /tmp/new-books-errors`
> - Ran `python3 - <<'PY'
> from pathlib import Path
> p=Path('tests/test_import_metadata.py')
> s=p.read_text().replace('import tempfile','import sys\nimport tempfile').replace('SCRIPT = ROOT', '''sys.path.insert(0, str(ROOT / "src"))
> from epub_fxl_scanner.metadata import update_config
>
> SCRIPT = ROOT''').replace('    def test_failure_preserves_config(self):', '''    def test_german_date_without_subtitle(self):
>         page = (PAGE.replace("amazon.com", "amazon.de")
>                 .replace("Main: Sub: Detail", "Main")
>                 .replace("Publication date", "Erscheinungstermin")
>                 .replace("March 4, 2020", "1. März 2026"))
>         (self.project / "book.html").write_text(page)
>         self.config.write_text('# subtitle = ""\\nsubtitle = "Old"\\n')
>         subprocess.run([SCRIPT, "book.html"], cwd=self.project, check=True)
>         data = tomllib.loads(self.config.read_text())
>         self.assertEqual(data["date"], "2026-03-01")
>         self.assertNotIn("subtitle", data)
>         self.assertIn('# subtitle = ""', self.config.read_text())
>
>     def test_config_formatting(self):
>         update_config(dict(isbn="080442957X", description="Text"), self.config)
>         data = tomllib.loads(self.config.read_text())
>         self.assertEqual(data["description"], "\\nText\\n")
>         self.assertEqual(data["isbn"], "080442957X")
>         update_config(dict(isbn="0140328726"), self.config)
>         self.assertEqual(tomllib.loads(self.config.read_text())["isbn"], "0140328726")
>
>     def test_failure_preserves_config(self):''')
> p.write_text(s)
> PY
> source /tmp/epub-env; unset CALIBRE_PYTHONPATH; python3 -m unittest discover -s tests; nix-instantiate --parse shell.nix >/dev/null; wc -l /tmp/new-books; grep ERROR /tmp/new-books|head; git diff --check`
> - Ran `sed -i 's/<html><head><link/<html><head><meta charset="utf-8"><link/' tests/test_import_metadata.py
> source /tmp/epub-env; unset CALIBRE_PYTHONPATH; python3 -m unittest discover -s tests; python3 - <<'PY'
> import json,collections
> ds=[json.loads(l) for l in open('/tmp/new-books')]
> print(collections.Counter(type(d.get('date')) for d in ds))
> for d in ds:
>  if isinstance(d.get('date'),int): print(d['title'][:45],d['date'])
> PY
> cat src/epub_fxl_scanner/metadata/__init__.py; git status --short -- src tests shell.nix bin/import-metadata.py`
>
> </details>
>
> The Reuther import now writes `date = "2026-03-02"` and `isbn = 9783690951173`, with no active subtitle. I also found that Calibre shifts dates near month boundaries, so I used its exact date parser and added a regression test for March 1.
>
> <details><summary>Ran a command</summary>
>
> - Ran `source /tmp/epub-env; unset CALIBRE_PYTHONPATH; PYTHONPATH=$PYTHONPATH:src python3 - <<'PY'
> import json,tempfile,pathlib,tomllib
> from epub_fxl_scanner.metadata import update_config
> template=pathlib.Path('config.toml').read_text()
> with tempfile.TemporaryDirectory() as t:
>  p=pathlib.Path(t)/'config.toml'
>  for n,line in enumerate(open('/tmp/new-books'),1):
>   d=json.loads(line)
>   p.write_text(template)
>   update_config(d,p)
>   data=tomllib.loads(p.read_text())
>   assert data.get('subtitle')==d.get('subtitle') and data.get('subtitle')!=''
>   assert data.get('date')==d.get('date')
>   if d.get('isbn'): assert data['isbn']==int(d['isbn'])
>   if d.get('description'): assert data['description']=='\n'+d['description']+'\n'
>  print(n,'roundtrips')
> PY
> git diff shell.nix; grep -R -n 'CALIBRE_PYTHONPATH\|CALIBRE_PYTHON_PATH' src/epub_fxl_scanner/metadata tests/*.py bin/import-metadata.py shell.nix || true`
>
> </details>
</details>

Implemented all six changes.

- Added `calibre` to `shell.nix` and removed `CALIBRE_PYTHONPATH` handling.
- Moved the helper to `src/epub_fxl_scanner/metadata/amazon.py`.
- Store numeric ISBNs as integers, preserving leading zeros when necessary.
- Start and end descriptions with a newline.
- Store full publication dates as ISO strings.
- Omit empty subtitles.

Verified the Reuther example produces `date = "2026-03-02"`.

All five automated tests passed, and all 97 example HTML files successfully round-tripped through `config.toml`.

> also `config.asin` should be stored as an integer when possible (when conversion to integer is lossless)
>
> Response annotation
>
> > Store numeric ISBNs as integers, preserving leading zeros when necessary.

<details><summary>2 previous messages</summary>

> I’ll apply the ISBN rule to ASINs and test numeric, zero-prefixed, and alphanumeric values.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `grep -n 'isbn\|asin' src/epub_fxl_scanner/metadata/__init__.py tests/test_import_metadata.py; grep -n 'config.asin' bin/*.py; which calibre-debug; python3 -c 'import tomlkit'`
> - Ran `python3 - <<'PY'
> from pathlib import Path
> p=Path('src/epub_fxl_scanner/metadata/__init__.py')
> s=p.read_text().replace('if key == "isbn" and isinstance(value, str) and value.isdecimal() and not value.startswith("0"):\n            value = int(value)', '''if key in ("isbn", "asin") and isinstance(value, str) and value.isdecimal():
>             number = int(value)
>             if str(number) == value:
>                 value = number''')
> p.write_text(s)
> p=Path('tests/test_import_metadata.py')
> s=p.read_text().replace('    def test_failure_preserves_config(self):','''    def test_asin_integer_only_when_lossless(self):
>         for asin, expected in [("3690951178", 3690951178), ("0140328726", "0140328726"),
>                                ("B0000BU99C", "B0000BU99C")]:
>             with self.subTest(asin=asin):
>                 update_config({"asin": asin}, self.config)
>                 self.assertEqual(tomllib.loads(self.config.read_text())["asin"], expected)
>
>     def test_failure_preserves_config(self):''')
> p.write_text(s)
> PY
> PYTHONPATH=$(echo /nix/store/zbna*tomlkit*/lib/python*/site-packages) CALIBRE_CONFIG_DIRECTORY=/tmp/epub-cal-test python3 -m unittest discover -s tests`
>
> </details>
</details>

:codex-annotation{index="1" id="4c4272d0-b6c7-4c06-a37d-edd4d9eacd66"}

ASINs now follow the same lossless integer conversion rule as ISBNs.

```toml
asin = 3690951178
asin = "0140328726"
asin = "B0000BU99C"
```

All six tests passed.

> the importer should also try to split `config.description` into lines up to 80 chars.
> it should try to detect commas in sentences and dots at the ends of sentences. a simple rule for "dot at the end of a sentence" is "dot followed by a space", which breaks for abbreviations like "Dr." or "Prof." or "Dr. phil." or "Dr. med." or "Univ.-Doz." or "A." or "B." or "C." or "D." or ...., so ideally, the script should not break lines at these "abbreviation dots".... maybe there is a python library for this task, then the script should delegate this complexity to that library

<details><summary>4 previous messages</summary>

> I’ll check the saved descriptions and available Python libraries, then test the wrapping against your abbreviation examples and the 80-character limit.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `cat src/epub_fxl_scanner/metadata/__init__.py; ls -d /nix/store/*{pysbd,nltk,blingfire,syntok,segmenter,icu4c}* 2>/dev/null |head; ls /tmp/new-books; grep -nE 'break|sentence' calibre/src/calibre/spell/break_iterator.py |head -40; cat tests/test_import_metadata.py|head -85`
> - Ran `calibre-debug -c 'from calibre.spell.break_iterator import sentence_positions
> s="Prof. Dr. med. A. B. Müller kommt. Univ.-Doz. Schmidt ist da. Dr. phil. Paul liest."
> for lang in ["de","de@ss=standard","en@ss=standard"]:print(lang,[s[i:i+n] for i,n in sentence_positions(s,lang)])'
> python3 - <<'PY'
> import json,re,collections
> ds=[json.loads(l).get('description','') for l in open('/tmp/new-books')]
> print(max(map(len,' '.join(ds).split())))
> print(collections.Counter(re.findall(r'\b[\w-]{1,5}\. (?=[A-Z])',' '.join(ds))).most_common(25))
> print(repr(ds[0][:600]))
> PY`
>
> </details>
>
> Calibre’s sentence splitter breaks after `Prof.`, `Dr. med.`, and initials in the German sample. I’ll add an abbreviation check that also applies when wrapping at ordinary spaces, so names stay together near column 80.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `cat >src/epub_fxl_scanner/metadata/description.py <<'PY'
> """Wrap book descriptions while keeping existing paragraphs and list items."""
>
> import re
>
>
> # Protect the space after titles, initials, dotted acronyms and ordinal numbers.
> ABBREVIATION = re.compile(
>     r"\b(?:[A-Za-zÄÖÜäöü]|\d+|(?:[A-Za-z]\.)+[A-Za-z]|"
>     r"Dr|Prof|Univ|Doz|Dipl|Ing|phil|med|jur|rer|nat|theol|kath|"
>     r"bzw|ca|vgl|Nr|Bd|Abb|Aufl|Jh|Mr|Mrs|Ms|Rev|St|Jr|Sr|vs)\.$",
>     re.IGNORECASE,
> )
> SENTENCE_END = re.compile(r'''[.!?…]["'”’»«“)]*$''')
>
>
> def wrap_description(text, width=80):
>     """Prefer sentence boundaries, then commas, then ordinary word breaks."""
>     lines = []
>     for line in text.split("\n"):
>         while len(line) > width:
>             sentences, commas, spaces = [], [], []
>             for match in re.finditer(r" +", line):
>                 pos = match.start()
>                 if pos > width:
>                     break
>                 if not pos or ABBREVIATION.search(line, 0, pos):
>                     continue
>                 if SENTENCE_END.search(line, 0, pos):
>                     sentences.append(match)
>                 elif line[pos - 1] == ",":
>                     commas.append(match)
>                 else:
>                     spaces.append(match)
>             breaks = sentences or commas or spaces
>             if breaks:
>                 split = breaks[-1]
>             else:
>                 # Leave an indivisible word or name intact even if it exceeds width.
>                 split = next((m for m in re.finditer(r" +", line)
>                               if m.start() and not ABBREVIATION.search(line, 0, m.start())), None)
>                 if split is None:
>                     break
>             lines.append(line[:split.start()])
>             line = line[split.end():]
>         lines.append(line)
>     return "\n".join(lines)
> PY
> sed -i '/^import tomlkit$/a\ from .description import wrap_description' src/epub_fxl_scanner/metadata/__init__.py
> sed -i 's/^ from .description/\nfrom .description/;s/+ value.strip("\\n") +/+ wrap_description(value.strip("\\n")) +/' src/epub_fxl_scanner/metadata/__init__.py
> PYTHONPATH=$(echo /nix/store/zbna*tomlkit*/lib/python*/site-packages):src python3 - <<'PY'
> import json
> from epub_fxl_scanner.metadata import wrap_description
> ds=[wrap_description(json.loads(l).get('description','')) for l in open('/tmp/new-books')]
> print(ds[0][:650]);print([l for d in ds for l in d.splitlines() if len(l)>80][:4])
> PY`
> - Ran `python3 - <<'PY'
> from pathlib import Path
> p=Path('src/epub_fxl_scanner/metadata/description.py')
> s=p.read_text()
> a=s.index('            sentences,')
> b=s.index('            lines.append',a)
> s=s[:a]+'''            split = None
>             best = 0
>             for match in re.finditer(r" +", line):
>                 pos = match.start()
>                 if not pos or ABBREVIATION.search(line, 0, pos):
>                     continue
>                 if pos > width:
>                     # An indivisible word or name may exceed the target width.
>                     split = split or match
>                     break
>                 priority = 1
>                 if SENTENCE_END.search(line, 0, pos):
>                     priority = 3
>                 elif line[pos - 1] == ",":
>                     priority = 2
>                 if priority >= best:
>                     split, best = match, priority
>             if split is None:
>                 break
> '''+s[b:]
> p.write_text(s)
> p=Path('tests/test_import_metadata.py')
> s=p.read_text().replace('import update_config','import update_config, wrap_description')
> a=s.index('    def test_asin_integer')
> s=s[:a]+'''    def test_description_wrapping(self):
>         text = "Ein Satz. " + "Wort " * 10 + "Ende, " + "Text " * 8 + "Schluss."
>         update_config({"description": text + "\\n\\nAbsatz zwei."}, self.config)
>         description = tomllib.loads(self.config.read_text())["description"]
>         self.assertEqual(description, "\\nEin Satz.\\n" + "Wort " * 10 + "Ende,\\n"
>                          + "Text " * 8 + "Schluss.\\n\\nAbsatz zwei.\\n")
>         self.assertLessEqual(max(map(len, description.splitlines())), 80)
>
>     def test_keep_abbreviations_together(self):
>         for title in ("Dr.", "Prof.", "Dr. phil.", "Dr. med.", "Univ.-Doz.", "A. B. C. D."):
>             with self.subTest(title=title):
>                 name = title + " Müller"
>                 prefix = "x" * (79 - len(title))
>                 self.assertEqual(wrap_description(prefix + " " + name), prefix + "\\n" + name)
>         self.assertEqual(wrap_description("eins zwei drei vier", width=10), "eins zwei\\ndrei vier")
>
> '''+s[a:]
> p.write_text(s)
> PY
> export PYTHONPATH=$(echo /nix/store/zbna*tomlkit*/lib/python*/site-packages):src CALIBRE_CONFIG_DIRECTORY=/tmp/epub-cal-test
> python3 -m unittest discover -s tests
> python3 - <<'PY'
> import json,tempfile,pathlib,tomllib
> from epub_fxl_scanner.metadata import update_config
> with tempfile.TemporaryDirectory() as t:
>  p=pathlib.Path(t)/'config.toml'
>  widths=[]
>  for line in open('/tmp/new-books'):
>   d=json.loads(line)
>   if not d.get('description'):continue
>   p.write_text('description = ""\n')
>   update_config(d,p)
>   result=tomllib.loads(p.read_text())['description']
>   assert result.split()==d['description'].split()
>   widths.append(max(map(len,result.splitlines())))
>  print(len(widths),max(widths))
> PY
> git diff --check`
>
> </details>
</details>

Implemented automatic description wrapping at 80 characters.

The importer prefers line breaks after sentence-ending punctuation, then commas, then ordinary spaces. It preserves paragraphs and avoids splitting after common abbreviations such as `Dr.`, `Prof.`, `Dr. med.`, `Univ.-Doz.` and initials.

I used custom abbreviation handling because Calibre’s sentence splitter incorrectly separated several of your examples.

**Validation:** All eight tests passed. All 88 nonempty example descriptions wrapped within 80 characters without losing any words.
