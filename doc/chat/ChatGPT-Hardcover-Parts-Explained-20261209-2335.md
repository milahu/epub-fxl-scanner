# Hardcover Parts Explained

**User:** Anonymous  
**Created:** 2026/12/9 23:17:59  
**Updated:** 2026/12/9 23:34:15  
**Exported:** 2026/12/9 23:35:06  
**Link:** [<https://chatgpt.com/c/6b19d396-af20-83eb-8238-39993c97304c>](https://chatgpt.com/c/6b19d396-af20-83eb-8238-39993c97304c)

## Prompt:

12/9/2026, 11:20:35 PM

some hardcover books have an extra "protective cover" made from paper. what are the official names of these different parts of a hardcover? what about "outter cover" and "inner cover"? usually the "inner cover" is covered with some textile fabric in a plain color, and only its spine has the book author and title. in contrast, the "outter cover" usually is rather colorful, with more colors and shapes

## Response:

12/9/2026, 11:20:39 PM

The official terms in publishing and bookbinding are **dust jacket** and **case** (or **binding**). What you describe is a traditional clothbound hardcover with a dust jacket.

## 1. Dust jacket (the removable outer cover)

<row align=start>
  <AsyncImage query="hardcover book colorful paper dust jacket removed showing cloth binding and folded flaps" aspectRatio="4:3" maxWidth="44%"/>
  <box gap=1>
    The removable, usually colorful paper covering wrapped around a hardcover book.

    Alternative names:
    - Dust wrapper
    - Book jacket
    - Dust cover
    - Dust sleeve

  </box>
</row>

The dust jacket serves both a protective and a decorative or promotional purpose.

## 2. Case (the actual hardcover)

<row align=start>
  <AsyncImage query="plain navy blue clothbound hardcover book without dust jacket gold lettering spine blank front board" aspectRatio="4:3" maxWidth="44%"/>
  <box gap=1>
    The permanent, rigid cover underneath the dust jacket, typically made of boards covered with cloth, paper or leather.

    Alternative terms:
    - Hardcover binding
    - Book case
    - Cloth binding (when covered with textile fabric)
    - Clothbound cover

  </box>
</row>

The minimalist design you describe, with a plain-colored fabric and lettering only on the spine, is characteristic of traditional clothbound books.

## Anatomy of a hardcover book

<AsyncImage query="hardcover book anatomy bookbinding labeled diagram front board back board spine endpapers pastedown dust jacket" aspectRatio="16:9" fit="contain"/>

| Official term | Description |
|----|----|
| Dust jacket | Removable decorative paper cover |
| Front board | Rigid front cover |
| Back board | Rigid back cover |
| Spine | Part connecting the front and back covers |
| Bookcloth | Textile material covering the boards and spine |
| Jacket flaps | Folded-in ends of the dust jacket |
| Endpapers | Sheets connecting the pages to the hardcover |
| Pastedown | Endpaper glued to the inside of a board |
| Text block | The assembled pages of the book |
| Spine lettering | Title, author and publisher printed or stamped on the spine |

## Are “outer cover” and “inner cover” correct?

Both are understandable in everyday conversation, but neither is particularly precise in professional bookbinding terminology.

- **Outer cover** - use *dust jacket* instead.
- **Inner cover** - use *case*, *binding* or *clothbound cover* instead. “Inside cover” generally refers to the inward-facing surface of the rigid cover.

Also, the correct spelling is *outer*, not *outter*.

If you want to describe this particular style of book professionally, you could say:

> A clothbound hardcover with a full-color dust jacket, plain cloth-covered boards and gilt spine lettering.

“Gilt” refers to gold-colored lettering or decoration, which is particularly common on traditional hardcover bindings.

## Prompt:

12/9/2026, 11:26:10 PM

ok, so when i scan such a book, i get 6 or 8 parts of the cover. how should i name these parts? how about:

- jacket-front
- jacket-front-flap
- jacket-spine
- jacket-back
- jacket-back-flap
- case-front
- case-spine
- case-back

or do you have better names?

or are there even some established technical abbreviations of these parts like "JF" = "jacket front"?

## Response:

12/9/2026, 11:26:12 PM

> **Searched 13 websites**
>
> Worked for a few seconds

Your proposed naming convention is already very good. It's unambiguous, consistent, machine-readable and closely follows professional bookbinding terminology.

For a digital book-scanning archive, I would retain the distinction between **`jacket`** (the removable dust jacket) and **`case`** (the permanent hardcover binding).

## 1. Recommended naming convention

| Physical part      | Filename            | Short code |
|--------------------|---------------------|------------|
| Jacket front panel | `jacket-front`      | JF         |
| Jacket front flap  | `jacket-front-flap` | JFF        |
| Jacket spine       | `jacket-spine`      | JS         |
| Jacket back panel  | `jacket-back`       | JB         |
| Jacket back flap   | `jacket-back-flap`  | JBF        |
| Case front board   | `case-front`        | CF         |
| Case spine         | `case-spine`        | CS         |
| Case back board    | `case-back`         | CB         |

Technically, the front and back sections of a jacket are called **panels**, whereas those of a hardcover case are called **boards**. \<Cite refs={\["turn567139search1","turn567139search2"\]}/\> However, I would omit those additional words from filenames for brevity and consistency.

## 2. Visual overview

<box border radius="lg" padding={3} gap={3}>
  **Dust jacket - 5 parts**
  <svg viewBox="0 0 340 166" width="100%">
    {#each [{x:5,w:49,c:"#a7c3d9",s:"JBF",t:"Back flap"},{x:54,w:100,c:"#6388ab",s:"JB",t:"Back"},{x:154,w:32,c:"#385775",s:"JS",t:"Spine"},{x:186,w:100,c:"#6388ab",s:"JF",t:"Front"},{x:286,w:49,c:"#a7c3d9",s:"JFF",t:"Front flap"}] as p}
      <rect x={p.x} y="8" width={p.w} height="128" fill={p.c} stroke="#385775" strokeWidth=".7"/>
      <text x={p.x+p.w/2} y="77" textAnchor="middle" fontSize="12" fontWeight="bold" fill={p.w===49?"#213b50":"#ffffff"}>{p.s}</text>
      <text x={p.x+p.w/2} y="151" textAnchor="middle" fontSize="9" fill="currentColor">{p.t}</text>
    {/each}
  </svg>
  <divider/>
  **Hardcover case - 3 parts**
  <svg viewBox="0 0 340 166" width="100%">
    {#each [{x:54,w:100,s:"CB",t:"Back",c:"#80604e"},{x:154,w:32,s:"CS",t:"Spine",c:"#614536"},{x:186,w:100,s:"CF",t:"Front",c:"#80604e"}] as p}
      <rect x={p.x} y="8" width={p.w} height="128" rx="1" fill={p.c} stroke="#513c30"/>
      <rect x={p.x+4} y="12" width={p.w-8} height="120" rx="1" fill="none" stroke="#ffffff" opacity=".17"/>
      <text x={p.x+p.w/2} y="77" textAnchor="middle" fontSize="12" fontWeight="bold" fill="#efdbac">{p.s}</text>
      <text x={p.x+p.w/2} y="151" textAnchor="middle" fontSize="10" fill="currentColor">{p.t}</text>
    {/each}
  </svg>
  <caption>Both assemblies viewed from the exterior, unfolded.</caption>
</box>

## 3. Established technical abbreviations

There are established abbreviations in bibliography and antiquarian bookselling, including:

| Abbreviation | Meaning       |
|--------------|---------------|
| DJ / D.J.    | Dust jacket   |
| DW / D/W     | Dust wrapper  |
| Bd.          | Bound         |
| Bdg.         | Binding       |
| Bds.         | Boards        |
| Cl.          | Cloth         |
| EP           | Endpaper      |
| BEP          | Back endpaper |

\<Cite refs={\["turn567139search13","turn567139search4"\]}/\>

However, I could not find a universally established abbreviation system for the eight individual cover sections in book digitization.

Your proposed `JF`, `JFF`, `JS`, etc. would therefore be a **custom naming convention**, but a perfectly logical one.

## 4. Additional names for a comprehensive scanning archive

If you want your naming convention to be extensible, you could also reserve the following names:

| Filename            | Code | Description                     |
|---------------------|------|---------------------------------|
| `jacket-full`       | JA   | Entire unfolded dust jacket     |
| `jacket-reverse`    | JR   | Reverse side of the dust jacket |
| `case-full`         | CA   | Entire exterior of the case     |
| `case-front-inside` | CFI  | Inside front cover              |
| `case-back-inside`  | CBI  | Inside back cover               |
| `pastedown-front`   | PF   | Front pastedown                 |
| `pastedown-back`    | PB   | Back pastedown                  |
| `edge-head`         | EH   | Top edge of the page block      |
| `edge-tail`         | ET   | Bottom edge of the page block   |
| `edge-fore`         | EF   | Edge opposite the spine         |

## 5. My preferred filename scheme

I would add numerical prefixes so that the files automatically sort into a meaningful sequence rather than alphabetically.

<box border radius="lg" padding={3} gap={2}>
  <row align="center">
    <icon name="folder" color="secondary" size="lg"/>
    **Book directory**
    <spacer/>
    <button size="sm" variant="ghost" onClick={()=>GenUI.copy("01-jacket-front.tif\n02-jacket-front-flap.tif\n03-jacket-spine.tif\n04-jacket-back.tif\n05-jacket-back-flap.tif\n06-case-front.tif\n07-case-spine.tif\n08-case-back.tif")}><icon name="copy" size="sm"/> Copy</button>
  </row>
  {#each ["01-jacket-front.tif","02-jacket-front-flap.tif","03-jacket-spine.tif","04-jacket-back.tif","05-jacket-back-flap.tif","06-case-front.tif","07-case-spine.tif","08-case-back.tif"] as f}
    <row gap={2} align="center">
      <icon name="file-image" color="secondary"/>
      <text size="sm" preserveWhitespace={true}>{f}</text>
    </row>
  {/each}
</box>

Or, if you prefer compact filenames:

Personally, I would favor the full lowercase names with hyphens. They are self-documenting, platform-independent, easy to process programmatically and understandable even decades later without consulting an abbreviation table.

**Your original eight names are exactly the ones I would use.**

## Prompt:

12/9/2026, 11:30:46 PM

# Selected text:

## Selection 1

pastedown-front PF Front pastedown  
pastedown-back PB Back pastedown

## My request:

what is the "pastedown" of a book?

## Response:

12/9/2026, 11:30:47 PM

A **pastedown** is the sheet of paper permanently glued to the inside surface of a hardcover book's front or back board.

It is usually part of the **endpaper** (also called an *endsheet*), which connects the book's binding to its pages.

\<AsyncImageGroup query={\["open hardcover book front pastedown and free endpaper bookbinding labeled diagram","antique hardcover book marbled pastedown and free endpaper open"\]} aspectRatio="4:3" layout="bento"/\>

## Pastedown vs. free endpaper

<svg viewBox="0 0 340 226" width="100%">
  <rect x="10" y="12" width="320" height="170" rx="3" fill="#6b5544"/>
  <rect x="17" y="19" width="151" height="156" fill="#d8cbb1"/>
  <path d="M170 23 Q230 8 321 21 L321 174 Q240 160 170 175 Z" fill="#f3eddf" stroke="#b6a992"/>
  <path d="M170 23 L170 175" stroke="#8c7c65" strokeWidth="2"/>
  <text x="92" y="82" fontSize="13" fontWeight="bold" textAnchor="middle" fill="#514637">Front pastedown</text>
  <text x="92" y="99" fontSize="10" textAnchor="middle" fill="#514637">Glued to the board</text>
  <text x="248" y="82" fontSize="13" fontWeight="bold" textAnchor="middle" fill="#514637">Free endpaper</text>
  <text x="248" y="99" fontSize="10" textAnchor="middle" fill="#514637">Can be turned like a page</text>
  <path d="M92 178 L92 193 M248 178 L248 193" stroke="currentColor" opacity=".6"/>
  <text x="92" y="208" fontSize="11" textAnchor="middle" fill="currentColor">Fixed</text>
  <text x="248" y="208" fontSize="11" textAnchor="middle" fill="currentColor">Movable</text>
</svg>

The pastedown is often plain white, cream-colored or a solid color, but it can also feature decorative patterns, marbled paper, illustrations or maps.

## Naming your scans

For your book-scanning archive, you could use the following names:

| Filename          | Abbreviation | Description                           |
|-------------------|--------------|---------------------------------------|
| `pastedown-front` | PF           | Paper glued to the inside front board |
| `pastedown-back`  | PB           | Paper glued to the inside back board  |
| `endpaper-front`  | EPF          | Free endpaper at the beginning        |
| `endpaper-back`   | EPB          | Free endpaper at the end              |

The abbreviations here are proposed custom codes, not universal standards.

**`case-front-inside` and `pastedown-front` would normally depict the same surface**, so you would not need both in your scanning archive. The same applies to the back.

I would prefer `pastedown-front` and `pastedown-back`, as these are more precise bookbinding terms.

## Prompt:

12/9/2026, 11:34:04 PM

# Selected text:

## Selection 1

case-front-inside and pastedown-front would normally depict the same surface

## My request:

> `case-front-inside`** and **`pastedown-front`** would normally depict the same surface**

no, "pastedown-front" is a cropped version of "case-front-inside": pastedown-front has the same size as the text block, and case-front-inside has the same size as case-front and case-back. so it does make sense to have different names

## Response:

12/9/2026, 11:34:06 PM

You're right. I conflated two overlapping but geometrically distinct surfaces. For a scanning archive, the distinction is meaningful and worth preserving.

<box border radius="lg" padding={3} gap={3}>
  <svg viewBox="0 0 340 226" width="100%">
    {#each [16,186] as x,i}
      <rect x={x} y="8" width="138" height="186" rx="1" fill="#80604e"/>
      <rect x={x+9} y="17" width="120" height="168" fill="#e9dfc9" stroke="#b6a992" strokeWidth=".7"/>
      <rect x={i===0?x:x+9} y={i===0?8:17} width={i===0?138:120} height={i===0?186:168} fill="none" stroke="#16a34a" strokeWidth="2" strokeDasharray="5 3"/>
      <text x={x+69} y="97" fontSize="12" textAnchor="middle" fill="#514637">Pastedown</text>
      <text x={x+69} y="211" fontSize="11" fontWeight="bold" textAnchor="middle" fill="currentColor">{i===0?"case-front-inside":"pastedown-front"}</text>
    {/each}
  </svg>
  <row align="center" justify="center">
    <svg viewBox="0 0 24 12" width="24px" height="12px"><path d="M0 6 H24" stroke="#16a34a" strokeWidth="2" strokeDasharray="5 3"/></svg>
    <caption>Scan cropping boundary</caption>
  </row>
</box>

| Filename            | Code | Scan dimensions                           |
|---------------------|------|-------------------------------------------|
| `case-front`        | CF   | Front board                               |
| `case-front-inside` | CFI  | Front board                               |
| `pastedown-front`   | PF   | Pastedown (approximately text block size) |
| `case-back`         | CB   | Back board                                |
| `case-back-inside`  | CBI  | Back board                                |
| `pastedown-back`    | PB   | Pastedown (approximately text block size) |

There are also two relevant technical bookbinding terms here:

- **Turn-ins:** The portions of the bookcloth, leather or other covering material folded around the edges of the boards onto their inside surfaces. They are usually partially covered by the pastedown.
- **Squares:** The portions of the cover boards that project beyond the edges of the text block.

Your `case-front-inside` scan therefore captures the pastedown **plus the surrounding exposed binding material**, whereas `pastedown-front` isolates the paper itself.

Keeping both names also allows you to distinguish between two digitization objectives:

- **Physical-object digitization:** Documenting the complete book as a manufactured object, including its binding.
- **Page-oriented digitization:** Producing uniformly sized images suitable for a digital reading edition, such as a PDF.

I would retain all six filenames above in your naming specification.

------------------------------------------------------------------------

Powered by [ChatGPT Exporter](https://www.chatgptexporter.com)
