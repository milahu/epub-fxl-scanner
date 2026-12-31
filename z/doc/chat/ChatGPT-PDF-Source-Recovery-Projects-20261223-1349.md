# PDF Source Recovery Projects

**User:** Anonymous  
**Created:** 2026/12/23 12:26:12  
**Updated:** 2026/12/23 12:32:36  
**Exported:** 2026/12/23 13:49:29  
**Link:** [<https://chatgpt.com/c/6b2bafd3-cb48-83eb-9f62-0986b2901284>](https://chatgpt.com/c/6b2bafd3-cb48-83eb-9f62-0986b2901284)

## Prompt:

12/23/2026, 12:30:56 PM

do you know projects that implement a workflow with PDF files, where the source document (HTML, ODT, DOCX, RTF, MD, ...) of the generated PDF files can be losslessly "decomiled" from the PDF files? so the PDF files work kind-of like a file container (like ZIP or TAR)

rationale: i want to scan books, and the digital output files should be editable and they should be multiple "source" files which can be tracked in a git repo with minimal diffs. but PDF files dont support "minimal diffs" directly, because a small change at the start of a PDF file propagates through the whole rest of the PDF file by shifting object offsets etc...

## Response:

12/23/2026, 12:31:00 PM

> **⁨Searched⁩ ⁨⁨8⁩ websites⁩**
>
> Worked for 4s

Yes. What you're describing actually exists in several forms, and **PDF explicitly supports being used as a container for arbitrary files**. There are even standardized mechanisms for expressing that an embedded file is the original source of the rendered document.

I would distinguish between three approaches:

- **Source-embedded PDF:** The original source files are embedded verbatim in the generated PDF.
- **Reversible PDF serialization:** The PDF itself is decomposed into a more Git-friendly representation and reconstructed when needed.
- **Source-first document publishing:** The editable source tree is authoritative, and the PDF is merely a build artifact that optionally contains its own source tree.

For your book-digitization project, I would particularly investigate a combination of the first and third approaches.

## 1. Existing projects implementing something similar

| Project | Source format | Lossless source recovery | Multiple source files |
|----|----|----|----|
| LibreOffice Hybrid PDF | ODF | Editable ODF embedded¹ | Indirectly |
| LaTeX `embedall` | TeX, images, CSV, etc. | Yes, for embedded files | Yes |
| LaTeX `bundledoc` + `embedfile` | Entire LaTeX project | Yes | Yes |
| qpdf | Arbitrary | Yes | Yes |
| WeasyPrint | HTML, CSS, arbitrary attachments | Yes, if explicitly attached | Yes |
| Typst `pdf.attach` | Typst, arbitrary attachments | Yes, if explicitly attached | Yes |
| PDF/A-3 | Arbitrary | Yes, for embedded files | Yes |
| MuPDF `mutool clean` / qpdf QDF | PDF objects | Not generally byte-identical | Not directly |

¹ Editable document recovery is not necessarily byte-for-byte recovery of the original input file.

### LibreOffice Hybrid PDF

Probably the most established end-user implementation of your idea.

[LibreOffice – Hybrid PDF documentation](https://help.libreoffice.org/latest/en-US/text/shared/01/ref_pdf_export_general.html?utm_source=chatgpt.com)

When exporting a PDF, enable:

**File → Export As → Export as PDF → Hybrid PDF (embed ODF file)**

The resulting file behaves differently depending on which application opens it:

- A PDF viewer displays the rendered document.
- LibreOffice opens the embedded editable document.

This is an officially supported feature, not a hack. ([help.libreoffice.org](https://help.libreoffice.org/latest/en-US/text/shared/01/ref_pdf_export_general.html?utm_source=chatgpt.com))

The disadvantage for your use case is that ODT itself is a ZIP container containing XML and other resources. You would probably want to use Flat ODF (`.fodt`) or an unpacked ODT representation in Git.

### LaTeX `embedall`

[CTAN – embedall](https://ctan.org/pkg/embedall?utm_source=chatgpt.com)

This is perhaps the closest existing implementation of your conceptual model.

``` latex
\documentclass{book}
\usepackage{embedall}

\begin{document}

\input{chapters/introduction.tex}
\input{chapters/chapter01.tex}
\input{chapters/chapter02.tex}

\end{document}
```

The package hooks into supported LaTeX import mechanisms and automatically embeds the source files used to generate the document, including the main TeX file, external TeX files, images, code listings and CSV files. ([ctan.math.utah.edu](https://ctan.math.utah.edu/pub/ctan/tex-archive/macros/latex/contrib/embedall/embedall.pdf?utm_source=chatgpt.com#page=1))

Conceptually:

``` text
book.tex ──────────┐
chapter01.tex ─────┤
chapter02.tex ─────┤
illustration.png ──┤
                   ▼
                pdflatex
                   │
                   ▼
                book.pdf
                ├── Rendered PDF
                ├── book.tex
                ├── chapter01.tex
                ├── chapter02.tex
                └── illustration.png
```

The limitation is that dependency discovery relies on supported import mechanisms. I wouldn't assume it captures every possible build dependency.

Also worth investigating:

- [bundledoc](https://ctan.org/pkg/bundledoc?utm_source=chatgpt.com) - collects the dependencies required to build a LaTeX document into an archive.
- [embedfile](https://www.ctan.org/pkg/embedfile?utm_source=chatgpt.com) - embeds arbitrary files into PDFs.

Combining these could give you a fairly self-contained publishing workflow.

## 2. PDF/A-3 - the standardized version of your idea

This is particularly interesting if you're thinking about long-term digital preservation.

PDF has supported arbitrary file attachments since PDF 1.3. PDF/A-3 additionally provides a standardized archival framework for embedding arbitrary file formats. ([CTAN](https://ctan.org/pkg/attachfile?lang=en&utm_source=chatgpt.com))

There is a concept called **Associated Files**, with an `/AFRelationship` entry that describes how an embedded file relates to the PDF.

Some possible values are:

| Relationship   | Meaning                                               |
|----------------|-------------------------------------------------------|
| `/Source`      | Original source from which the document was generated |
| `/Data`        | Data used to produce the document                     |
| `/Alternative` | Alternative representation of the document            |
| `/Supplement`  | Additional supporting information                     |
| `/Unspecified` | Unspecified relationship                              |

So you could actually express your intention at the PDF object level:

``` text
book.pdf
├── Rendered document
└── Associated files
    ├── source.tar.gz       /Source
    ├── metadata.json       /Data
    ├── transcript.txt      /Alternative
    └── provenance.json     /Supplement
```

A real-world example of this general architecture is **ZUGFeRD / Factur-X**, the electronic invoicing format used in Germany and France. It combines a human-readable PDF with a machine-readable XML invoice inside the same file.

Your use case would essentially apply the same architectural principle to books instead of invoices.

PDF/A-4f is also worth investigating as a newer archival alternative supporting embedded files.

Note that simply attaching files to an existing PDF does not automatically make it PDF/A-3 compliant. You would need appropriate metadata, associated-file declarations and validation, for example using veraPDF.

## 3. qpdf - a universal, format-independent implementation

[qpdf – Embedded Files and Attachments](https://qpdf.readthedocs.io/en/latest/cli.html?utm_source=chatgpt.com)

You can implement the basic workflow today using existing command-line tools, without modifying your PDF generator at all.

qpdf supports adding, listing, extracting, copying and removing arbitrary embedded files. ([qpdf.readthedocs.io](https://qpdf.readthedocs.io/en/latest/cli.html?utm_source=chatgpt.com))

### Compile

Suppose your project looks like this:

``` text
my-book/
├── Makefile
├── metadata.yaml
├── chapters/
│   ├── 001.md
│   ├── 002.md
│   └── 003.md
├── images/
│   ├── cover.png
│   └── illustration.png
└── styles/
    └── book.css
```

Generate the PDF using whichever tool you prefer:

``` bash
pandoc chapters/*.md -o rendered.pdf
```

Create a source archive directly from Git:

``` bash
git archive \
    --format=tar \
    --prefix=source/ \
    HEAD > source.tar
```

Embed it:

``` bash
qpdf rendered.pdf \
    --add-attachment source.tar \
    --mimetype=application/x-tar \
    --description="Original document sources" \
    -- \
    book.pdf
```

### Decompile

List the embedded files:

``` bash
qpdf --list-attachments book.pdf
```

Extract the source archive:

``` bash
qpdf --show-attachment=source.tar book.pdf > source.tar
```

Restore the project:

``` bash
tar -xf source.tar
```

You now have the source tree again.

You can also verify byte-for-byte recovery:

``` bash
qpdf --show-attachment=source.tar book.pdf \
    | cmp source.tar -
```

This is not reverse engineering or conversion. The original archive is recovered directly.

One particularly nice property of `git archive` is that it naturally excludes `.git/` and untracked build artifacts. However, it only archives the specified committed revision, not uncommitted changes, and requires special consideration for submodules, Git LFS and export attributes.

## 4. For scanned books specifically: OCR-D and PAGE XML

I think this is where your project becomes particularly interesting.

Rather than starting with Markdown, HTML or ODT, I would investigate the formats used by professional digitization projects.

### OCR-D

[OCR-D – Coordinated research initiative for OCR development](https://ocr-d.de/?utm_source=chatgpt.com)

OCR-D is a German open-source digitization initiative used by several German libraries. Its workflow is based around METS for organizing document resources and PAGE XML for representing recognized text and page layout. It also supports conversion involving ALTO, hOCR and other OCR formats. ([ocr-d.de](https://ocr-d.de/en/faq.html?utm_source=chatgpt.com))

Relevant formats:

| Format | Purpose | Git friendliness |
|----|----|----|
| PAGE XML | OCR text, regions, coordinates, reading order | Good with stable serialization |
| ALTO XML | OCR text and physical layout | Good |
| hOCR | OCR text and coordinates represented in HTML | Good |
| TEI XML | Scholarly transcription and semantic structure | Very good |
| Markdown | Clean, readable transcription | Excellent |
| METS | Document structure and resource relationships | Good |
| TIFF / PNG | Original page scans | Binary, ideally immutable |

For example, hOCR can represent recognized text like this:

``` html
<div class="ocr_page" id="page_0042">
  <span class="ocr_line"
        title="bbox 120 400 1800 460">
    <span class="ocrx_word"
          title="bbox 120 400 230 460">
      The
    </span>
    <span class="ocrx_word"
          title="bbox 245 400 450 460">
      quick
    </span>
  </span>
</div>
```

Correcting an OCR error could produce a Git diff as small as:

``` diff
-      quiek
+      quick
```

The original scan remains untouched. The word coordinates remain untouched. Every other page remains untouched.

That is exactly the property you are looking for.

### Other projects worth investigating

| Project | Relevance |
|----|----|
| [OCR-D](https://github.com/OCR-D?utm_source=chatgpt.com) | Modular book digitization workflows |
| [eScriptorium](https://gitlab.com/scripta/escriptorium?utm_source=chatgpt.com) | Web-based transcription, segmentation and OCR correction |
| [Kraken](https://github.com/mittagessen/kraken?utm_source=chatgpt.com) | OCR, particularly historical documents |
| [OCRmyPDF](https://github.com/ocrmypdf/OCRmyPDF?utm_source=chatgpt.com) | Searchable PDF generation |
| [hocr-tools](https://github.com/ocropus/hocr-tools?utm_source=chatgpt.com) | Processing hOCR and generating PDFs |
| [ScanTailor Advanced](https://github.com/4lex4/scantailor-advanced?utm_source=chatgpt.com) | Scan preprocessing, cropping, deskewing |
| [Standard Ebooks](https://github.com/standardebooks?utm_source=chatgpt.com) | Git-based production of carefully edited digital books |
| [Project Gutenberg Distributed Proofreaders](https://www.pgdp.net/?utm_source=chatgpt.com) | Collaborative page-by-page transcription and proofreading |

Standard Ebooks in particular is worth studying for its approach to source organization and version control, even though its primary output is EPUB rather than PDF.

These are complementary projects; I haven't verified an existing single project that integrates all of them into the exact round-trip workflow you're describing.

## 5. The architecture I would use for your project

I would treat a digitized book much like a software project, with source files, a build system, intermediate representations and release artifacts.

``` text
book/
├── Makefile
├── README.md
├── metadata.yaml
├── manifest.yaml
│
├── scans/
│   ├── p0001.tif
│   ├── p0002.tif
│   └── p0003.tif
│
├── layout/
│   ├── p0001.xml
│   ├── p0002.xml
│   └── p0003.xml
│
├── transcript/
│   ├── p0001.md
│   ├── p0002.md
│   └── p0003.md
│
├── corrections/
│   └── dictionary.txt
│
├── assets/
│   ├── illustrations/
│   └── fonts/
│
├── styles/
│   └── book.css
│
├── scripts/
│   ├── render.py
│   ├── package.py
│   └── extract.py
│
└── build/                   # gitignored
    ├── facsimile.pdf
    ├── typeset.pdf
    ├── book.epub
    ├── source.tar
    └── book.pdf
```

The workflow would look like this:

``` text
                Original page scans
                         │
                         ▼
                  OCR + segmentation
                         │
                         ▼
               Editable source tree
                  (tracked in Git)
                         │
          ┌──────────────┼──────────────┐
          ▼              ▼              ▼
      Facsimile       Typeset         Source
      renderer        renderer        packager
          │              │              │
          ▼              ▼              ▼
    Searchable PDF   PDF / EPUB    source.tar
          │                             │
          └──────────────┬──────────────┘
                         ▼
                  Self-contained
                     book.pdf
                         │
                         ▼
                  Source extractor
                         │
                         ▼
               Editable source tree
```

From the user's perspective, the interface could be as simple as:

``` bash
bookpdf build ./my-book -o book.pdf
```

``` bash
bookpdf extract book.pdf -o ./my-book
```

``` bash
bookpdf verify book.pdf
```

``` bash
bookpdf rebuild book.pdf -o updated.pdf
```

These are hypothetical commands for the proposed wrapper, not commands from an existing `bookpdf` project.

I would also choose one authoritative representation for corrected text, rather than independently editing both PAGE XML and Markdown and having to synchronize them.

## 6. An important optimization: avoid storing scanned images twice

This is probably the biggest practical issue with the straightforward attachment approach.

Suppose you have:

| Component                  |       Size |
|----------------------------|-----------:|
| Original scanned images    |     500 MB |
| OCR and layout information |       8 MB |
| Metadata and scripts       |       1 MB |
| Rendered PDF               |     480 MB |
| **Combined hybrid PDF**    | **989 MB** |

Most of the information is duplicated.

There are three possible solutions.

### A. Accept the duplication

The simplest and most robust solution.

Store the original scans in the embedded archive and allow the renderer to optimize the visible PDF independently.

This also allows you to retain lossless TIFF originals while distributing a comparatively lightweight rendered representation within the same archival file.

### B. Embed only the editable source files

Store the original scans externally and include their hashes in a manifest:

``` yaml
pages:
  - id: p0001
    image: scans/p0001.tif
    sha256: "..."
    layout: layout/p0001.xml
    transcript: transcript/p0001.md
```

This is efficient, but the PDF is no longer completely self-contained.

### C. Reuse the PDF image streams as source assets

This is the most technically interesting approach.

PDF internally stores images as image XObjects. In principle, you could define a source manifest that references the actual image streams already used to display the pages.

``` text
book.pdf
├── PDF page tree
│   ├── Page 1 ────────┐
│   └── Page 2 ──────┐ │
│                    │ │
├── Image streams    │ │
│   ├── Image 1 ◄────┼─┘
│   └── Image 2 ◄────┘
│
└── Embedded sources
    ├── manifest.json
    ├── layout/
    ├── transcript/
    └── Makefile
```

For example, a JPEG can be stored in a PDF using `/DCTDecode` without re-encoding its compressed image data.

An extractor could recover that stream and reconstruct the corresponding source image, provided the original JPEG bytes were preserved.

Tools worth investigating here are:

- [img2pdf](https://gitlab.mister-muffin.de/josch/img2pdf?utm_source=chatgpt.com)
- [pikepdf](https://pikepdf.readthedocs.io/?utm_source=chatgpt.com)
- [PyMuPDF](https://pymupdf.readthedocs.io/?utm_source=chatgpt.com)
- [Poppler's pdfimages](https://manpages.debian.org/bookworm/poppler-utils/pdfimages.1.en.html?utm_source=chatgpt.com)

However, **lossless image recovery and byte-identical file recovery are different requirements**. A PNG or TIFF contains additional container structures and metadata that are not necessarily retained in a PDF image stream.

I would also use content hashes rather than PDF object numbers as persistent asset identifiers, since PDF rewriting can renumber objects.

I'm not aware of a mature general-purpose project implementing this particular deduplicated source-tree architecture. It could be an interesting open-source project in its own right.

## 7. Alternatively: make PDF itself more Git-friendly

There is another family of approaches that might interest you independently of source embedding.

### qpdf QDF mode

``` bash
qpdf --qdf \
     --object-streams=disable \
     input.pdf output.qdf
```

QDF is a representation designed to make PDF internals more human-readable and editable.

After editing:

``` bash
fix-qdf edited.qdf > fixed.pdf
qpdf fixed.pdf output.pdf
```

It makes investigating PDF objects much easier, but it doesn't fully solve the cross-reference offset problem, and it does not recover the original high-level document semantics.

### qpdf JSON

qpdf also supports JSON representations of PDF objects, including external stream data:

``` bash
qpdf --json-output \
     --json-stream-data=file \
     input.pdf document.json
```

This is potentially a starting point for a Git-friendly exploded PDF format:

``` text
document/
├── document.json
├── stream-1
├── stream-2
├── stream-3
└── ...
```

You could go further by implementing a content-addressed serialization with stable object identifiers.

However, this would still be editing the compiled representation rather than the original source.

One minor qualification regarding Git: its packfile delta compression can often recognize unchanged byte ranges even when they have shifted within a binary file. Therefore, a small PDF edit does not necessarily consume another entire PDF's worth of repository storage. Nevertheless, meaningful diffs, merging, reproducibility and conflict resolution remain serious problems.

## 8. Losslessness versus reproducibility

I would explicitly distinguish three guarantees in the design:

| Guarantee | Definition | Difficulty |
|----|----|----|
| Source losslessness | `extract(build(src)) == src` | Relatively easy |
| Rendering reproducibility | Rebuilding produces visually identical pages | Moderate |
| Binary reproducibility | Rebuilding produces a byte-identical PDF | Harder |

For the third guarantee, you would need to control timestamps, PDF document IDs, font versions, compression settings, object ordering, OCR engine versions, locale and potentially the entire build environment.

I would investigate `SOURCE_DATE_EPOCH`, Nix or pinned container environments if that becomes a requirement.

For scanning books, I would also avoid rerunning OCR during an ordinary build. **OCR should be an import operation, not a compilation operation.** Once OCR results have been manually corrected, those results become authoritative source material.

## My recommendation for your particular use case

I would start with the following stack:

| Responsibility         | Technology                                     |
|------------------------|------------------------------------------------|
| Original scans         | TIFF or PNG, immutable                         |
| Scan preprocessing     | ScanTailor Advanced                            |
| OCR                    | OCR-D / Tesseract / Kraken                     |
| Editable layout        | PAGE XML or hOCR                               |
| Semantic transcription | TEI XML or Markdown, if needed                 |
| Version control        | Git, optionally Git LFS or git-annex for scans |
| Facsimile generation   | img2pdf + positioned OCR text layer            |
| Re-typesetting         | Pandoc, Typst or WeasyPrint                    |
| Source packaging       | `git archive`                                  |
| PDF embedding          | qpdf or pikepdf                                |
| Archival standard      | PDF/A-3 or PDF/A-4f                            |
| Validation             | veraPDF                                        |
| Build system           | GNU Make                                       |

I would initially accept image duplication and implement the entire workflow using standard PDF attachments. Only after establishing reliable source round-tripping would I investigate deduplicating the image streams.

The particularly appealing aspect of this architecture is that **the PDF becomes both the published book and its own source distribution**, much like distributing a compiled executable together with its complete source tarball - except that both are contained in a single, universally readable document.

And you don't need to invent a new file format to achieve most of it.

------------------------------------------------------------------------

**Sources:**

- [PDF Export General](https://help.libreoffice.org/latest/en-US/text/shared/01/ref_pdf_export_general.html?utm_source=chatgpt.com)
- [\# The embedall package\*](https://ctan.math.utah.edu/pub/ctan/tex-archive/macros/latex/contrib/embedall/embedall.pdf?utm_source=chatgpt.com#page=1)
- [CTAN: Package attachfile](https://ctan.org/pkg/attachfile?lang=en&utm_source=chatgpt.com)
- [Running qpdf — qpdf 12.4.4 documentation](https://qpdf.readthedocs.io/en/latest/cli.html?utm_source=chatgpt.com)
- [FAQ - OCR-D](https://ocr-d.de/en/faq.html?utm_source=chatgpt.com)

------------------------------------------------------------------------

Powered by [ChatGPT Exporter](https://www.chatgptexporter.com)
