# PDF cover thumbnails

**User:** Anonymous  
**Created:** 2026/12/23 17:54:39  
**Updated:** 2026/12/23 18:03:58  
**Exported:** 2026/12/23 18:04:23  
**Link:** [<https://chatgpt.com/c/6b2bfcce-fd58-83eb-be4d-14de8824fea4>](https://chatgpt.com/c/6b2bfcce-fd58-83eb-be4d-14de8824fea4)

## Prompt:

12/23/2026, 5:58:20 PM

in the PDF file format, can i specify the cover image (or "thumbnail image") of a PDF file, which is then used by apps (mostly file browsers) to show a preview/thumbnail image of that PDF file? currently, most apps show the first page of the PDF document as the preview/thumbnail image, but in my book-scanning pipeline ([<https://github.com/milahu/epub-fxl-scanner>](https://github.com/milahu/epub-fxl-scanner)) i want to preserve the page numbers of the main part, so the main part's page 1 should always be the page 1 of the output document, and so other pages like cover pages (or even intro pages) have to be moved to the back of the document... but then the default "page 1 preview image" is rather boring, because most books have a rather boring/empty page 1... so, is there a way to specify a "cover image" of a PDF file?

## Response:

12/23/2026, 5:58:23 PM

> **⁨Searched⁩ ⁨⁨10⁩ websites⁩**
>
> Worked for a few seconds

**Yes, you can embed a custom thumbnail image in a PDF, but unfortunately, you cannot reliably force file browsers to use it.** There are actually two standardized mechanisms for embedding thumbnails, and a third mechanism that addresses your page-numbering problem from a different angle.

For your `epub-fxl-scanner` project, I would distinguish between the following possibilities:

| Mechanism | Scope | Preserves physical page numbers | File browser compatibility |
|----|----|----|----|
| `/Thumb` | Individual page | Yes | Limited |
| `xmp:Thumbnails` | Entire document | Yes | Limited |
| `/PageLabels` | Logical page numbering | No | Good for cover previews |
| `/OpenAction` | Initial viewing position | Yes | Generally irrelevant to thumbnails |
| Custom thumbnailer | Operating system | Yes | Requires local installation |

## 1. `/Thumb` - embedded page thumbnails

PDF has supported embedded page thumbnails since PDF 1.0, back in 1993.

See:

- [PDF Reference 1.0, §6.5 — Thumbnails](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/pdfreference1.0.pdf?utm_source=chatgpt.com#page=69)
- [PDF Reference 1.6, §8.2.3 — Thumbnail Images](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/pdfreference1.6.pdf?utm_source=chatgpt.com#page=579)
- ISO 32000-1:2008 (PDF 1.7), §12.3.4 - Thumbnail Images

Every page object can have an optional `/Thumb` entry pointing to an image XObject. The thumbnail is stored independently of the actual page contents. ([opensource.adobe.com](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/pdfreference1.6.pdf?utm_source=chatgpt.com#page=579))

So technically, you could assign the cover image as the thumbnail of your first page without changing its actual contents.

For example, at the PDF object level:

``` pdf
3 0 obj
<<
  /Type /Page
  /Parent 2 0 R
  /MediaBox [0 0 595 842]
  /Contents 4 0 R
  /Thumb 100 0 R
>>
endobj

100 0 obj
<<
  /Type /XObject
  /Subtype /Image
  /Width 256
  /Height 384
  /ColorSpace /DeviceRGB
  /BitsPerComponent 8
  /Filter /DCTDecode
  /Length 12345
>>
stream
... JPEG binary data ...
endstream
endobj
```

The `/Contents` and `/Thumb` entries are independent.

Your document would look like this:

``` text
PDF
├── Page 1
│   ├── Contents -> actual page 1
│   └── Thumb    -> front cover image
├── Page 2
├── Page 3
│   ...
├── Page 300
├── Introduction
├── Front cover
└── Back cover
```

This is probably the simplest hack to implement, although semantically the thumbnail is supposed to represent the page itself.

### Example implementation with Python and pikepdf

``` python
import io
import pikepdf
from PIL import Image

with pikepdf.open("input.pdf") as pdf:
    image = Image.open("cover.jpg").convert("RGB")
    image.thumbnail((512, 512), Image.Resampling.LANCZOS)

    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=85)

    thumb = pdf.make_stream(buf.getvalue())
    thumb.Type = pikepdf.Name.XObject
    thumb.Subtype = pikepdf.Name.Image
    thumb.Width = image.width
    thumb.Height = image.height
    thumb.ColorSpace = pikepdf.Name.DeviceRGB
    thumb.BitsPerComponent = 8
    thumb.Filter = pikepdf.Name.DCTDecode

    pdf.pages[0].obj.Thumb = thumb

    pdf.save("output.pdf")
```

If your scanned cover is already stored as a compatible image XObject inside the PDF, you could even reference that existing object, avoiding duplication, although decoding a full-resolution scan defeats some of the performance benefits of thumbnails.

**The problem is that applications are not required to use embedded thumbnails.** Many simply render the page themselves. Even Adobe Acrobat reportedly ignores embedded page thumbnails and generates its own. ([kb.datalogics.com](https://kb.datalogics.com/article/is-there-a-way-to-render-intrinsic-pdf-thumbnails-similar-to-the-way-pdpagedrawcontentstomemory-renders-pages-123.html?utm_source=chatgpt.com))

## 2. `xmp:Thumbnails` - embedded document thumbnails

This is arguably the **semantically correct solution** for your use case.

PDF supports XMP (Extensible Metadata Platform) metadata, and the standard XMP Basic namespace defines a property specifically for file-level thumbnails.

See:

- [Adobe XMP Basic namespace — xmp:Thumbnails](https://developer.adobe.com/xmp/docs/xmp-namespaces/xmp/?utm_source=chatgpt.com)
- [Adobe XMP Thumbnail data type](https://github.com/adobe/xmp-docs/blob/master/XMPNamespaces/XMPDataTypes/Thumbnails.md?utm_source=chatgpt.com)

Unlike `/Thumb`, this property belongs to the entire file rather than an individual page. It also supports multiple alternative thumbnail images at different resolutions. ([developer.adobe.com](https://developer.adobe.com/xmp/docs/xmp-namespaces/xmp/?utm_source=chatgpt.com))

Example XMP metadata:

``` xml
<x:xmpmeta xmlns:x="adobe:ns:meta/">
  <rdf:RDF
    xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">

    <rdf:Description
      rdf:about=""
      xmlns:xmp="http://ns.adobe.com/xap/1.0/"
      xmlns:xmpGImg="http://ns.adobe.com/xap/1.0/g/img/">

      <xmp:Thumbnails>
        <rdf:Alt>
          <rdf:li rdf:parseType="Resource">
            <xmpGImg:width>256</xmpGImg:width>
            <xmpGImg:height>384</xmpGImg:height>
            <xmpGImg:format>JPEG</xmpGImg:format>
            <xmpGImg:image>
              ... base64 encoded JPEG data ...
            </xmpGImg:image>
          </rdf:li>
        </rdf:Alt>
      </xmp:Thumbnails>

    </rdf:Description>
  </rdf:RDF>
</x:xmpmeta>
```

The defined image encoding is JPEG, stored as base64. ([GitHub](https://github.com/adobe/xmp-docs/blob/master/XMPNamespaces/XMPDataTypes/Thumbnails.md?utm_source=chatgpt.com))

Conceptually, this is quite close to what EPUB provides with:

``` xml
<item
  id="cover-image"
  href="images/cover.jpg"
  media-type="image/jpeg"
  properties="cover-image"
/>
```

Except that the XMP property describes a generic file thumbnail rather than explicitly identifying a book cover.

Unfortunately, I wouldn't expect widespread support among PDF thumbnail generators.

## 3. `/PageLabels` - preserve logical page numbers instead

There is another solution that might be interesting for your scanning pipeline, although it doesn't satisfy your strict requirement of preserving **physical** page numbers.

Since PDF 1.3, PDF supports custom page numbering through the `/PageLabels` entry in the document catalog.

For example:

``` pdf
/PageLabels <<
  /Nums [
    0 << /P (Cover) >>
    1 << /S /r >>
    9 << /S /D /St 1 >>
  ]
>>
```

This would produce:

| Physical page | Logical page label | Contents     |
|--------------:|--------------------|--------------|
|             1 | Cover              | Front cover  |
|             2 | i                  | Introduction |
|             3 | ii                 | Introduction |
|             4 | iii                | Introduction |
|             … | …                  | …            |
|             9 | viii               | Introduction |
|            10 | 1                  | Main page 1  |
|            11 | 2                  | Main page 2  |
|            12 | 3                  | Main page 3  |

This is how PDF is intended to handle books with front matter.

You could additionally specify an `/OpenAction` pointing to the first page of the main content, so that supporting PDF viewers open there by default, while file browsers still generate their thumbnail from the cover.

However, I understand why you might prefer not to depend on this mechanism:

- Not all PDF viewers support page labels.
- Command-line tools frequently operate on physical page numbers.
- Page extraction and rendering scripts frequently operate on physical page numbers.
- Linking to `book.pdf#page=123` generally refers to the physical page number.
- Users may see confusing numbering such as `123 (132 of 350)`.

For an automated book-scanning pipeline, having physical page numbers correspond exactly to printed page numbers is a perfectly reasonable design requirement.

## 4. Linux: implement a custom PDF thumbnailer

If your primary target is Linux desktop file browsers, another interesting solution would be to implement a custom thumbnailer that understands embedded document thumbnails.

Many Linux desktop environments support external thumbnail generators registered through `.thumbnailer` files, typically located in:

``` text
/usr/share/thumbnailers/
~/.local/share/thumbnailers/
```

For example:

``` ini
[Thumbnailer Entry]
TryExec=pdf-cover-thumbnailer
Exec=pdf-cover-thumbnailer -s %s %i %o
MimeType=application/pdf;
```

Your thumbnailer could implement the following fallback logic:

``` python
def get_pdf_thumbnail(pdf):
    return (
        get_xmp_thumbnail(pdf)
        or get_first_page_embedded_thumbnail(pdf)
        or render_first_page(pdf)
    )
```

Or, for your particular scanning pipeline, you could introduce a custom metadata property identifying the physical page containing the cover:

``` xml
<scanner:CoverPage>301</scanner:CoverPage>
```

Then render that page directly, without embedding a redundant image.

This would also be an interesting feature to propose upstream to existing open-source PDF thumbnail generators. Supporting `xmp:Thumbnails` would be useful beyond your particular project.

The downside is that this solution only works on systems with a compatible thumbnailer installed, and thumbnailer registration and precedence vary between desktop environments.

## 5. What I would implement in `epub-fxl-scanner`

Given your requirements, I would support **both standardized thumbnail mechanisms simultaneously**, preferably as an optional feature.

``` text
book.pdf
│
├── Document catalog
│   ├── Metadata
│   │   └── xmp:Thumbnails → cover.jpg
│   └── Outlines
│       ├── Main content → page 1
│       ├── Introduction → page 301
│       └── Front cover  → page 309
│
└── Pages
    ├── Page 1
    │   ├── Contents → printed page 1
    │   └── Thumb    → cover.jpg
    ├── Page 2
    ├── ...
    ├── Page 300
    ├── Introduction
    ├── Front cover
    └── Back cover
```

I would use a JPEG thumbnail with a maximum dimension of 512 pixels, preserving the aspect ratio, at approximately 85% JPEG quality. The additional storage overhead should be relatively insignificant compared to a scanned book.

I would also consider making the `/Thumb` override independently configurable, because it misrepresents the actual first page in viewers that use embedded thumbnails for their navigation sidebar.

I haven't tested the example code or verified individual file browsers against these mechanisms, nor inspected your repository's implementation, so the compatibility assessment is conservative.

**The fundamental limitation is not that PDF cannot store a document thumbnail. It can. The limitation is that PDF rendering applications and operating-system thumbnail generators are free to ignore it.**

Unlike EPUB, PDF has no widely interoperable book-cover designation that file browsers can be expected to respect. If you need both exact physical page numbering and reliable cover previews, implementing or improving the thumbnailer itself is probably the most promising solution.

------------------------------------------------------------------------

**Sources:**

- [PDF Reference, version 1.6](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/pdfreference1.6.pdf?utm_source=chatgpt.com#page=579)
- [Is there a way to render intrinsic PDF thumbnails similar to the way PDPageDrawContentsToMemory renders pages?](https://kb.datalogics.com/article/is-there-a-way-to-render-intrinsic-pdf-thumbnails-similar-to-the-way-pdpagedrawcontentstomemory-renders-pages-123.html?utm_source=chatgpt.com)
- [Adobe XMP Basic namespace](https://developer.adobe.com/xmp/docs/xmp-namespaces/xmp/?utm_source=chatgpt.com)
- [xmp-docs/XMPNamespaces/XMPDataTypes/Thumbnails.md at master · adobe/xmp-docs · GitHub](https://github.com/adobe/xmp-docs/blob/master/XMPNamespaces/XMPDataTypes/Thumbnails.md?utm_source=chatgpt.com)

## Prompt:

12/23/2026, 6:03:36 PM

# Response annotations:

<response-annotations>
[{"id":"183db455-d3f4-4bf0-85f3-e9c754c01ebf","text":"2. xmp:Thumbnails — embedded document thumbnails","source":{"contentOffsets":{"startOffset":3142,"endOffset":3190},"bodyOffsets":{"startOffset":3123,"endOffset":3171},"messageId":"1d806c84-ec4d-4955-a5e1-b25ef838351f","startOffset":3145,"endOffset":3193}}]
</response-annotations>

## My request:

> 2\. xmp:Thumbnails — embedded document thumbnails

yes, that is what i was looking for. the workaround "1. /Thumb — embedded page thumbnails" is obviously wrong.

> unfortunately, you cannot reliably force file browsers to use it

yeah, not my problem, i absolutely do not care about broken downstream apps, i just want to implement "the one correct way" and everyone else should follow

## Response:

12/23/2026, 6:03:38 PM

Then yes, **`xmp:Thumbnails` is the correct standardized mechanism for your use case.** I would implement that exclusively and leave `/Thumb` untouched.

The distinction is important:

- **`/Thumb`** describes the visual representation of an individual page.
- **`xmp:Thumbnails`** describes the visual representation of the entire document.

Using the book cover as the document thumbnail is exactly consistent with the semantics of the latter, regardless of where the cover page is physically located.

## Relevant specifications

| Property | Value |
|----|----|
| Standard | ISO 16684-1 (XMP) |
| Namespace | `http://ns.adobe.com/xap/1.0/` |
| Property | `xmp:Thumbnails` |
| Value type | Alternative array of Thumbnail |
| Structure namespace | `http://ns.adobe.com/xap/1.0/g/img/` |
| Image format | JPEG |
| Image encoding | Base64 |
| PDF storage location | `/Root/Metadata` |
| Minimum PDF version for XMP metadata streams | PDF 1.4 |

Adobe's official documentation: [XMP Basic namespace](https://developer.adobe.com/xmp/docs/xmp/?utm_source=chatgpt.com).

## Recommended implementation

I would generate a single thumbnail, preserve the original aspect ratio, and embed it in the document-level XMP metadata.

``` xml
<x:xmpmeta xmlns:x="adobe:ns:meta/">
  <rdf:RDF
    xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
    <rdf:Description
      rdf:about=""
      xmlns:xmp="http://ns.adobe.com/xap/1.0/"
      xmlns:xmpGImg="http://ns.adobe.com/xap/1.0/g/img/">
      <xmp:Thumbnails>
        <rdf:Alt>
          <rdf:li rdf:parseType="Resource">
            <xmpGImg:width>400</xmpGImg:width>
            <xmpGImg:height>600</xmpGImg:height>
            <xmpGImg:format>JPEG</xmpGImg:format>
            <xmpGImg:image>BASE64_JPEG_DATA</xmpGImg:image>
          </rdf:li>
        </rdf:Alt>
      </xmp:Thumbnails>
    </rdf:Description>
  </rdf:RDF>
</x:xmpmeta>
```

At the PDF object level, this belongs here:

``` pdf
1 0 obj
<<
  /Type /Catalog
  /Pages 2 0 R
  /Metadata 100 0 R
>>
endobj

100 0 obj
<<
  /Type /Metadata
  /Subtype /XML
  /Length ...
>>
stream
... XMP metadata ...
endstream
endobj
```

If the document already contains XMP metadata, merge the property into the existing metadata rather than replacing it.

## Verification

You can inspect the resulting metadata with ExifTool:

``` bash
exiftool -XMP-xmp:ThumbnailsImage -b book.pdf > thumbnail.jpg
```

Or inspect the complete XMP packet:

``` bash
exiftool -b -XMP book.pdf | xmllint --format -
```

And list the available XMP properties:

``` bash
exiftool -G1 -a -s -XMP:All book.pdf
```

I haven't tested these commands against a generated sample here.

## One additional distinction

Strictly speaking, XMP defines a **document thumbnail**, not a **book cover designation**. It does not establish a relationship between the thumbnail and a particular physical page in the PDF.

But for your stated purpose - specifying the image that represents the document in file browsers - that is precisely the abstraction you want.

I would therefore treat the output formats of `epub-fxl-scanner` symmetrically:

| Output format | Cover representation       |
|---------------|----------------------------|
| EPUB 3        | `properties="cover-image"` |
| PDF           | `xmp:Thumbnails`           |

No fake first-page thumbnail, no artificial cover page at the beginning, no page-number offsets, no application-specific workarounds.

Downstream applications can independently implement support for the standardized metadata.

------------------------------------------------------------------------

Powered by [ChatGPT Exporter](https://www.chatgptexporter.com)
