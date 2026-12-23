"""Read Amazon book pages inside calibre-debug's Python environment."""

import json
import re
import sys
import time
from pathlib import Path
from queue import Queue
from urllib.error import HTTPError
from urllib.parse import urlsplit

from calibre.ebooks.metadata import check_digit_for_isbn10, check_isbn, normalize_isbn
from calibre.ebooks.metadata.sources import amazon
from calibre.utils.browser import Browser
from calibre.utils.date import parse_date
from calibre.utils.html2text import html2text
from calibre.utils.localization import lang_as_iso639_1
from calibre.utils.logging import ANSIStream, Log
from css_selectors import Select


def product_url(source, domain):
    if re.fullmatch(r"[0-9Xx\s-]+", source):
        isbn = check_isbn(re.sub(r"[\s-]", "", source).upper())
        if not isbn:
            raise ValueError("Invalid ISBN checksum or length")
        if len(isbn) == 13:
            if not isbn.startswith("978"):
                raise ValueError("This ISBN has no ISBN-10 equivalent. Supply a product URL or HTML file.")
            isbn = isbn[3:12] + check_digit_for_isbn10(isbn[3:12])
        return f"https://www.amazon.{domain}/dp/{isbn}"
    url = urlsplit(source)
    if url.scheme in ("http", "https") and re.fullmatch(r"(?:www\.)?amazon\.(de|com)", url.hostname or ""):
        return source
    raise ValueError("Expected an existing HTML file, an amazon.de or amazon.com URL, or an ISBN")


class BookWorker(amazon.Worker):
    """Keep the printed edition details that Calibre normally discards."""

    def parse_authors(self, root):
        # Worker rejects the entire page without a byline. Never export the placeholder.
        self.byline = super().parse_authors(root)
        return self.byline or ["Unknown"]

    def parse_detail_cells(self, mi, c1, c2):
        key = self.totext(c1, only_printable=True).strip().rstrip(":").strip()
        self.details[key] = self.totext(c2, only_printable=True).strip()
        super().parse_detail_cells(mi, c1, c2)


def contributors(worker, mi):
    roles = {
        "autor": "author", "author": "author",
        "herausgeber": "editor", "editor": "editor",
        "übersetzer": "translator", "translator": "translator",
        "einleitung": "introducer", "introduction": "introducer",
        "vorwort": "introducer", "foreword": "introducer",
        "compiler": "compiler",
    }
    people = {}
    for entry in worker.selector("#bylineInfo .author, #byline .author"):
        name = next(worker.selector(".contributorNameID, a.a-link-normal", root=entry), None)
        if name is None:
            continue
        name = " ".join(worker.totext(name).split())
        if not name or re.search(r"\d+ (more|mehr)$", name):
            continue
        role = entry.xpath('string(.//*[contains(@class,"contribution")])').strip(" (),\n\t").lower()
        field = roles.get(role, "contributor" if role else "author")
        if name not in people.setdefault(field, []):
            people[field].append(name)
    if not people and worker.byline:
        people["author"] = mi.authors
    return {key: names[0] if len(names) == 1 else names for key, names in people.items()}


def parse_book(raw, url):
    root = amazon.parse_html(raw)
    canonical = root.xpath('string(//link[@rel="canonical"]/@href)') or url
    domain = "com" if urlsplit(canonical).hostname in ("amazon.com", "www.amazon.com") else "de"
    log = Log()
    log.outputs = [ANSIStream(sys.stderr)]
    results = Queue()
    worker = BookWorker(canonical, results, None, log, 0, domain, amazon.Amazon(None))
    worker.selector = Select(root)
    worker.details = {}
    title = root.xpath('string(//*[@id="productTitle"])')
    binding = root.xpath('string(//*[@id="productSubtitle"])') + root.xpath('string(//*[@id="bylineInfo"])')
    worker.parse_details(raw, root)
    if results.empty():
        raise ValueError("No book metadata found. Check the page for a CAPTCHA or a missing product.")
    mi = results.get_nowait()
    details = worker.details
    title, _, subtitle = " ".join((title or mi.title).split()).partition(":")
    asin = worker.amazon_id
    data = dict(title=title.strip(), asin=asin,
                store_url=f"https://www.amazon.{domain}/dp/{asin}", **contributors(worker, mi))
    if subtitle.strip():
        data["subtitle"] = subtitle.strip()
    isbn = check_isbn(details.get("ISBN-13") or mi.isbn or "") or check_isbn(asin)
    if isbn:
        data["isbn"] = normalize_isbn(isbn)
    if mi.publisher:
        data["publisher"] = mi.publisher
    if mi.language and mi.language != "und":
        data["language"] = lang_as_iso639_1(mi.language) or mi.language
    if mi.comments:
        data["description"] = html2text(mi.comments).strip()
    date = details.get("Erscheinungstermin") or details.get("Publication date", "")
    # Calibre's parse_only_date shifts first/last days away from month boundaries.
    if not date:
        publisher = details.get("Herausgeber") or details.get("Publisher", "")
        date = publisher.rpartition("(")[2].rstrip(")") if "(" in publisher else ""
    if year := re.search(r"\b\d{4}\b", date):
        data["date"] = int(year[0])
        if re.search(r"\b\d{1,2}\b", date):
            try:
                published = parse_date(worker.delocalize_datestr(date), assume_utc=True)
                data["date"] = published.date().isoformat()
            except ValueError:
                pass  # Keep the known year for unrecognized date formats.
    elif mi.pubdate:
        data["date"] = mi.pubdate.date().isoformat()
    edition = details.get("Auflage") or details.get("Edition", "")
    if edition.lower() in ("erstauflage", "first"):
        data["edition"] = 1
    elif number := re.match(r"\d+", edition):
        data["edition"] = int(number[0])
    for key in ("Seitenzahl der Print-Ausgabe", "Print length", "Paperback", "Hardcover", "Taschenbuch", "Gebundene Ausgabe"):
        if pages := re.match(r"[\d.,]+", details.get(key, "")):
            data["extent"] = re.sub(r"[.,]", "", pages[0]) + " pages"
            break
    if re.search(r"Gebundene Ausgabe|Hardcover", binding, re.I):
        data["cover_type"] = "hardcover"
    elif re.search(r"Taschenbuch|Broschiert|Paperback", binding, re.I):
        data["cover_type"] = "paperback"
    if original := details.get("Originaltitel") or details.get("Original title"):
        data["original"] = {"title": original}
    return data


def read_book(source, domain):
    if not source.startswith(("https://", "http://")) and Path(source).is_file():
        return parse_book(Path(source).read_bytes(), "")
    url = product_url(source, domain)
    browser = Browser()
    retries = 3
    for attempt in range(retries + 1):
        try:
            raw = browser.open(url, timeout=30).read()
            break
        except HTTPError as error:
            if attempt == retries or error.code not in (408, 429, 500, 502, 503, 504):
                raise
            error.close()
            delay = 2 ** attempt
            print(f"Amazon returned HTTP {error.code}, retrying in {delay}s "
                  f"({attempt + 1}/{retries})", file=sys.stderr)
            time.sleep(delay)
    return parse_book(raw, url)


if __name__ == "__main__":
    try:
        print(json.dumps(read_book(*sys.argv[1:])))
    except Exception as error:
        sys.exit(f"Amazon import failed: {error}")
