# Add printer selection flags

> modify the python script bin/082-print-parallel.py
>
> add the CLI flag "--default-printer" to send the print job only to the default printer (only one printer = no parallel printing)
>
> add the CLI flag "--printers PRINTERS" to override the printers array in \~/.config/printers.json. example use: `082-print-parallel.py --printers "Some_Printer_1 Some_Printer_2"` (so the printers argument is just a space-separated list of CUPS printer names)

<details><summary>2 previous messages</summary>

> I’ll check how the script selects printers and dispatches jobs, then test both flags without sending anything to a physical printer.
>
> <details><summary>Edited a file, ran 4 commands</summary>
>
> - Ran `wc -l bin/082-print-parallel.py; grep -nE 'printer|args|argparse|^def ' bin/082-print-parallel.py; git status --short; ls AGENTS.md bin/AGENTS.md`
> - Ran `sed -n '18,95p;1086,1110p;1665,1710p;2094,2145p' bin/082-print-parallel.py; python3 bin/082-print-parallel.py --help | head`
> - Wrote `./bin/082-print-parallel.py` (+35 -2)
> - Ran `ls -d .venv*; find /nix/store -maxdepth 1 -iname '*pymupdf*' | head; sed -n '1655,1689p' bin/082-print-parallel.py`
> - Ran `git diff --check; python3 - <<'PY'
> import ast,sys,subprocess,tempfile,json
> from unittest.mock import patch
> tree=ast.parse(open('bin/082-print-parallel.py').read())
> tree.body=[x for x in tree.body if not isinstance(x,ast.ImportFrom) and not (isinstance(x,ast.Import) and x.names[0].name=='pymupdf')]
> m=next(x for x in tree.body if getattr(x,'name','')=='main')
> m.body=m.body[:next(i for i,x in enumerate(m.body) if 'original_pdf =' in ast.unparse(x))]+ast.parse('return printers').body
> d={'__name__':'test','__file__':'bin/082-print-parallel.py'}
> exec(compile(ast.fix_missing_locations(tree),'test','exec'),d)
> with tempfile.NamedTemporaryFile(suffix='.pdf') as f, patch('subprocess.run') as run:
>  sys.argv=['test',f.name,'--default-printer']
>  run.return_value=subprocess.CompletedProcess([],0,'system default destination: Desk\n','')
>  assert d['main']()==['Desk']
>  run.return_value.stdout='no system default destination'
>  try: d['main']()
>  except ValueError: pass
>  else: assert False
>  sys.argv=['test',f.name,'--printers',' A  B ']
>  assert d['main']()==['A','B']
>  f.write(b'["C"]'); f.flush()
>  sys.argv=['test',f.name,'--printers-json',f.name]
>  assert d['main']()==['C']
>  print(d['make_duplex_chunks'](11,1))
> PY`
>
> </details>
</details>

Updated `bin/082-print-parallel.py` with both flags.

```bash
082-print-parallel.py --default-printer book.pdf
082-print-parallel.py --printers "Some_Printer_1 Some_Printer_2" book.pdf
```

Both flags bypass `~/.config/printers.json` and are mutually exclusive. Without either flag, existing behavior is unchanged.

Verified printer selection and single-printer chunking with mocked CUPS responses. Full printing tests were unavailable because PyMuPDF is missing.
