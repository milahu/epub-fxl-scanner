# Add reverse image preloading

> modify the python script bin/view-pages.py
>
> currently the script only preloads images in forward direction, but it should also preload images in reverse direction, so when i navigate from page 1 to the last page, then the last page should already be preloaded

<details><summary>2 previous messages</summary>

> I’ll check how the viewer handles page wrapping and preloading, then test the change from page 1 to the last page.
>
> <details><summary>Explored a search, ran 3 commands</summary>
>
> - Ran `git status --short; grep -nE 'preload|cache|page_idx|page_index' bin/view-pages.py; wc -l bin/view-pages.py`
>
> <details><summary>Explored a search</summary>
>
> - Searched for `def .*spread|% len|spread_count|len\(self.spreads` in `view-pages.py`
>
> </details>
>
> - Ran `sed -n '1253,1306p;1510,1554p;935,952p' bin/view-pages.py`
>
> - Ran `python3 - <<'PY'
> from pathlib import Path
> p=Path('bin/view-pages.py')
> s=p.read_text().replace('            if index in self.images:\n                return','            if index in self.images:\n                self.images.move_to_end(index)\n                return',1)
> a=s.index('        for distance in range(',s.index('    def _preload_around_current'))
> b=s.index('    def _stop_playback',a)
> p.write_text(s[:a]+'''        # Keep the current spread and its nearest neighbors in the cache.
>         remaining = self.cache.max_images - sum(
>             page is not None for page in self.spreads[center]
>         )
>         seen = {center}
>
>         for distance in range(
>             1,
>             min(self.preload_spreads, count // 2) + 1,
>         ):
>             for index in (
>                 (center - distance) % count,
>                 (center + distance) % count,
>             ):
>                 if index in seen:
>                     continue
>                 seen.add(index)
>
>                 pages = [
>                     page for page in self.spreads[index]
>                     if page is not None
>                 ]
>                 if len(pages) > remaining:
>                     return
>
>                 for page in pages:
>                     self.cache.request(page)
>                 remaining -= len(pages)
>
> '''+s[b:])
> PY
> python3 - <<'PY'
> import ast
> from types import SimpleNamespace
> s=open('bin/view-pages.py').read()
> compile(s,'bin/view-pages.py','exec')
> f=next(n for n in ast.walk(ast.parse(s)) if getattr(n,'name',None)=='_preload_around_current')
> exec(ast.unparse(f))
> for count in range(1,101):
>  for center in range(count):
>   for width in (1,2):
>    pages=[]
>    spreads=[(i,None) if width==1 else (2*i,2*i+1) for i in range(count)]
>    _preload_around_current(SimpleNamespace(spreads=spreads,current_spread=center,preload_spreads=20,cache=SimpleNamespace(max_images=60,request=pages.append)))
>    assert len(set(pages))==len(pages)==min((count-1)*width,40*width,60-width)
>    if count>1: assert pages[0]==((center-1)%count)*width
>    if count>2: assert pages[width]==((center+1)%count)*width
> print('Passed')
> PY
> git diff --check -- bin/view-pages.py`
>
> </details>
</details>

Updated `bin/view-pages.py` to preload images in both directions, wrapping around at either end of the book.

When viewing page 1, the last spread is now the first preload request. Preloading also respects the cache capacity to prevent nearby pages from being evicted.

Verified the preload logic for books with 1–100 spreads. The GUI itself was not tested.

> why did you add the line `self.images.move_to_end(index)` at line 180?

I added it to refresh the image’s position in the LRU cache when a preload request finds it already cached.

The cache evicts the oldest entry using `popitem(last=False)`. Without `move_to_end(index)`, nearby images that were loaded earlier could be evicted while more distant images are being loaded.

It's independent of the wraparound fix. The original `get()` method already refreshes cache entries, but `request()` previously didn't.
