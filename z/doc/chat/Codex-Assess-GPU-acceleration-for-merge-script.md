# Assess GPU acceleration for merge script

> can we make the script "bin/055-merge-scans.py" run faster by using GPU acceleration?

<details><summary>2 previous messages</summary>

> I’ll inspect the merge script and its dependencies to see which operations could benefit from GPU acceleration.
>
> <details><summary>Ran 7 commands</summary>
>
> - Ran `git status --short; rg --files -g 'AGENTS.md' -g '*merge*' -g '*requirements*' -g 'pyproject.toml'; cat bin/055-merge-scans.py`
> - Ran `ls -a; ls /dev/dri /dev/nvidia* 2>/dev/null; python3 -c 'import cv2; print(cv2.__version__, cv2.ocl.haveOpenCL(), cv2.cuda.getCudaEnabledDeviceCount())'; rg -n '^def (scan_coordinates|shifted|render)|cv2.remap' bin/055-merge-scans.py; rg --files | rg '055|flake.nix' | head -40; for p in AGENTS.md bin/AGENTS.md ../AGENTS.md; do if test -f "$p"; then cat "$p"; fi; done`
> - Ran `rg -ni 'profil|seconds|slow|benchmark|gpu|worker|seconds' doc/chat/*merge* shell.nix doc/chat/*055* | cut -c1-240 | head -55; sed -n '510,550p' bin/055-merge-scans.py; ls /usr/bin/python*; command -v nix-shell; rg -n 'opencv|cupy|cuda' shell.nix; find . -path '*/040-scan-pages/*' -type f | head`
> - Ran `command -v python3; ls /nix/store | rg 'opencv|cupy|python3-3\.' | head -35; rg -n '^def (register|interpolate|plan_replacements)|worker|for start' bin/055-merge-scans.py; ls /dev | rg 'dri|nvidia|kfd'`
> - Ran `ls -d /nix/store/*opencv4-python* | rg -v '\.drv$' | head -15; rg -n 'resolution|page_width_mm|page_height_mm' config.toml | head; ls -a /dev/dri /run/opengl-driver 2>/dev/null`
> - Ran `rg -n 'nix-shell|/nix/store/.+python' doc/chat/*055* | cut -c1-220 | tail -15; ls -d /nix/store/*-opencv4-python-4.14.0/; ls -l /run/opengl-driver/lib | head; find /tmp -maxdepth 2 -iname '*scan*' | head -20`
> - Ran `/nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python -B - <<'PY'
> import cProfile, runpy, pathlib, cv2, numpy as np
> m = runpy.run_path('bin/055-merge-scans.py')
> print('OpenCL available:', cv2.ocl.haveOpenCL(), 'CUDA device count:', cv2.cuda.getCudaEnabledDeviceCount())
> cv2.setNumThreads(1)
> w,h=2800,4700
> wp,hp=1072,1800
> scan=m['Scan'](pathlib.Path('synthetic'), np.full((h,w,3),200,np.uint16), 0, 0,
>     np.zeros(h,np.uint8), np.zeros((hp,wp),np.uint8), np.full((hp,wp),255,np.uint8),
>     np.diag([(w-1)/(wp-1),(h-1)/(hp-1),1.]), np.empty(0),
>     {'left':np.zeros(h,int),'right':np.full(h,w-1),'top':np.zeros(w,int),'bottom':np.full(w,h-1)})
> p=cProfile.Profile()
> p.runcall(m['render'], [scan], {0:(None,None)}, (w,h), .2)
> import pstats
> pstats.Stats(p).sort_stats('tottime').print_stats(12)
> PY`
>
> </details>
</details>

Yes, GPU acceleration could help [055-merge-scans.py](./bin/055-merge-scans.py:775), but the best candidate is the full-resolution render loop. Moving only OpenCV’s `remap` calls to the GPU would save little.

In a single-worker profile of one synthetic 2,800 × 4,700 16-bit color scan, rendering took **9.38 s**. Paper-boundary checks accounted for **5.02 s**, coordinate transforms for **1.02 s**, and all `remap` calls combined for **0.34 s**. That measures one rendering workload. Whole-book throughput also depends on registration, image encoding, and the script’s existing parallel page workers.

I’d first profile a representative batch. If rendering dominates there too, I’d prototype an optional GPU path that keeps each scan on the device while it computes coordinates, applies paper and streak masks, and samples pixels. Then I’d compare end-to-end throughput and verify that it chooses the same source pixels as the CPU path.

The OpenCV runtime here reported zero CUDA devices and no OpenCL support, so I couldn’t measure a GPU speedup. I left the script unchanged.
