# Add remote repository creation script

> add a python script scripts/git-remote-create.py to create new git repos on all git remotes (git forges like github or gitea instances) where this repo does not-yet exist.
>
> the script should use `git ls-remote` to check whether the remote repo exists:
>
> ```
> $ git ls-remote https://github.com/no-such-user/no-such-repo-298023591234 HEAD; echo rc=$?
> remote: Repository not found.
> fatal: repository 'https://github.com/no-such-user/no-such-repo-298023591234/' not found
> rc=128
> ```
>
> ```
> $ git ls-remote https://github.com/milahu/epub-fxl-scanner HEAD; echo rc=$?
> 8f84afca5dcecc5507a9a1348297c3c9201e6796        HEAD
> rc=0
> ```
>
> the script should support 2 types of git forges:
>
> 1. github.com
> 2. gitea instances (or "forgejo" instances)
>
> ideally the script should re-use existing client libraries for all git forges. with gitea instances, the situation is a bit more complex, because different gitea instances run different gitea versions... but i would expect that the "login and create repo and set repo settings" API is pretty-much stable across most versions...
>
> on each git forge, the script should
>
> 1. login to the git forge
> 2. create the new repo
> 3. "git push" to the new repo
> 4. set the repo description to `book_name` from bin/update-readme.py
> 5. star the repo
> 6. add repo tags as defined in config.toml, by default add the tag "epub-fxl-files", and "german-book" if language is "de", and "english-book" if language is "en"
> 7. on github, enable github pages, using files from the main branch
> 8. on github, set the repo description URL ("about -> website") to the repo's github pages URL ("**Use your GitHub Pages website")**
>
> note, the script should also support tor-hidden git forges, assuming a tor socks5 proxy is running on localhost (listening on its default TCP port)

<details><summary>6 previous messages</summary>

> I’ll check the existing remote configuration, metadata, and Python setup, then build the script and test it without creating live repositories.
>
> <details><summary>Ran 4 commands, searched the web</summary>
>
> - Ran `ls -a; ls bin scripts; git remote -v | head -40; cat config.toml | head -70; head -100 bin/update-readme.py; git status --short`
>
> - Ran `cat scripts/git-remote-add.py; head -90 scripts/git-push.py; grep -nE 'book_name|load_config|^def ' bin/update-readme.py |tail -25; grep -inE 'requests|socks|github' shell.nix; python3 -c 'import requests,socks'`
>
> - Ran `sed -n '92,250p' scripts/git-push.py; sed -n '118,156p' bin/update-readme.py; grep -nE 'git_|github|app_name' config.toml; ls tests |grep git; which curl`
>
> - Ran `sed -n '149,225p' bin/update-readme.py | grep -E 'year|title|render_authors'; head -45 src/epub_fxl_scanner/shared.py; ls tests|head; grep -n 'git-push\|git-remote-add' readme.md; ls /nix/store/*python*/bin/python3 2>/dev/null|head`
>
> Searched the web for `'html_url' in https://docs.github.com/en/rest/pages/pages`
>
> </details>
>
> I found existing token lookup and Tor support in `git-push.py`. I’ll reuse those and share the README’s book-name formatter. Since `git-push.py` creates private repositories, I’ll make public creation explicit in the new command’s help and include a dry run.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `sed -n '272,286p' config.toml; grep -nE 'Path|tomllib|unquote|quote|re\.' scripts/git-push.py; grep -n 'load_config\|config_dict' src/epub_fxl_scanner/shared.py |head -20; git branch --show-current; head -25 tests/test_import_metadata.py`
> - Ran `python3 - <<'PY'
> from pathlib import Path
> p=Path('bin/update-readme.py')
> s=p.read_text()
> a=s.index('def readme_sections')
> b=s.index('    description = []',a)
> Path('src/epub_fxl_scanner/book_name.py').write_text(s[a:b].replace('readme_sections','book_titles')+'    return book_name, title_subtitle\n')
> p.write_text((s[:a]+'''def readme_sections(config):
>     title = config.title
>     book_name, title_subtitle = book_titles(config)
> '''+s[b:]).replace('from epub_fxl_scanner.shared import (','from epub_fxl_scanner.book_name import book_titles\nfrom epub_fxl_scanner.shared import ('))
> p=Path('scripts/git-push.py')
> s=p.read_text()
> a=s.index('from pathlib')
> b=s.index('def create_repo')
> c=s.index('def probe')
> Path('scripts/git_forge.py').write_text('import os\n'+s[a:b].replace('import sys\n','').replace('urlsplit, urlunsplit','urlsplit')+s[s.index('def is_onion'):c])
> p.write_text(s[:a]+'''import subprocess
> import sys
> from urllib.parse import urlsplit, urlunsplit
>
> from git_forge import (
>     AUTH_REQUIRED, MISSING, TOR_PROXY, Forge, git, git_error, is_onion, redact,
> )
>
>
> def create_repo(url, proxy):
>     with Forge(url, proxy) as forge:
>         forge.create(private=True)
>
>
> '''+s[c:])
> PY
> cat >> scripts/git_forge.py <<'PY'
> class Forge:
>     """Common GitHub and Gitea/Forgejo REST operations."""
>
>     def __init__(self, url, proxy):
>         parts = url.path.strip("/").split("/")
>         self.owner, self.name = (unquote(part) for part in parts[-2:])
>         self.name = self.name.removesuffix(".git")
>         if any(not part or part in {".", ".."} or "/" in part
>                for part in (self.owner, self.name)):
>             raise RuntimeError("Invalid repository owner or name")
>         self.token = [REDACTED_SECRET]
>         if not self.token:
>             raise RuntimeError("No API token in the user config or ~/.git-credentials")
>         try:
>             import requests
>         except ImportError:
>             raise RuntimeError("Repository creation requires requests[socks]") from None
>
>         self.github = url.hostname == "github.com"
>         host = url.netloc.rsplit("@", 1)[-1]
>         prefix = "/".join(parts[:-2])
>         self.api = "https://api.github.com" if self.github else (
>             f"{url.scheme}://{host}{'/' + prefix if prefix else ''}/api/v1"
>         )
>         self.slug = f"{quote(self.owner, safe='')}/{quote(self.name, safe='')}"
>         self.repo = f"/repos/{self.slug}"
>         self.session = requests.Session()
>         self.session.trust_env = False
>         auth = "Bearer" if self.github else "token"
>         self.session.headers.update(Authorization=f"{auth} {self.token}", Accept="application/json")
>         if proxy:
>             self.session.proxies.update(http=proxy, https=proxy)
>
>     def __enter__(self):
>         return self
>
>     def __exit__(self, *args):
>         self.session.close()
>
>     def request(self, method, path, expected=(200, 201, 204), **kwargs):
>         import requests
>
>         try:
>             response = self.session.request(
>                 method, self.api + path, timeout=30, allow_redirects=False, **kwargs,
>             )
>         except requests.RequestException as exc:
>             raise RuntimeError(f"{method} {path} failed ({type(exc).__name__})") from None
>         if response.status_code not in expected:
>             raise RuntimeError(f"{method} {path} returned HTTP {response.status_code}")
>         return response
>
>     def create(self, private, **settings):
>         login = self.request("GET", "/user").json().get("login")
>         if not isinstance(login, str) or not login:
>             raise RuntimeError("Invalid API account response")
>         endpoint = "/user/repos" if login.casefold() == self.owner.casefold() else (
>             f"/orgs/{quote(self.owner, safe='')}/repos"
>         )
>         self.request("POST", endpoint, (201,), json={
>             "name": self.name, "private": private, "auto_init": False, **settings,
>         })
>         return login
> PY
> sed -i 's/# scripts\/git-push.py reads/# scripts\/git-push.py and scripts\/git-remote-create.py read/; /github_repo_name = ""/a\# Extra repository topics in addition to epub-fxl-files and the language topic.\ngit_repo_tags = []' config.toml
> PYTHONPATH=src python3 -c 'from epub_fxl_scanner.shared import load_config; print(load_config().git_repo_tags)'`
> - Ran `grep -nE '\b(date|year)\b' bin/update-readme.py; cat > scripts/git-remote-create.py <<'PY'
> #!/usr/bin/env python3
> """Create missing PUBLIC book repositories and publish local main.
>
> Run from the book directory after git-remote-add.py. Supply personal access
> tokens as documented in config.toml. Tokens need repository creation, push,
> settings and starring access, plus Pages administration on GitHub.
> """
>
> import argparse
> import base64
> import os
> from pathlib import Path
> import subprocess
> import sys
> from urllib.parse import urlsplit
>
> from git_forge import AUTH_REQUIRED, MISSING, TOR_PROXY, Forge, git, git_error, is_onion
>
> sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
> from epub_fxl_scanner.book_name import book_titles
> from epub_fxl_scanner.shared import load_config
>
>
> def topics(config):
>     names = ["epub-fxl-files"]
>     language = {"de": "german-book", "en": "english-book"}.get(config.language)
>     if language:
>         names.append(language)
>     extra = getattr(config, "git_repo_tags", [])
>     if not isinstance(extra, list) or not all(isinstance(t, str) and t for t in extra):
>         raise ValueError("git_repo_tags must be an array of nonempty strings")
>     return list(dict.fromkeys(names + extra))
>
>
> def checked_git(*args):
>     result = git(*args)
>     if result.returncode:
>         raise RuntimeError(git_error(result))
>     return result.stdout.splitlines()
>
>
> def configure(forge, tags):
>     errors = []
>     actions = [
>         ("PUT", "/user/starred/" + forge.slug, {}),
>         ("PUT", forge.repo + "/topics", {"json": {"names": tags}}),
>     ]
>     if forge.github:
>         actions.append(("POST", forge.repo + "/pages", {
>             "json": {"source": {"branch": "main", "path": "/"}},
>         }))
>     for method, path, kwargs in actions:
>         try:
>             response = forge.request(method, path, **kwargs)
>             if path.endswith("/pages") and method == "POST":
>                 website = response.json().get("html_url")
>                 if not website:
>                     raise RuntimeError("Missing Pages URL in GitHub response")
>                 forge.request("PATCH", forge.repo, json={"homepage": website})
>         except (RuntimeError, ValueError) as exc:
>             errors.append(str(exc))
>     if errors:
>         raise RuntimeError(", ".join(errors))
>
>
> def publish(raw, description, tags, dry_run):
>     url = urlsplit(raw)
>     if (not url.hostname or len(url.path.strip("/").split("/")) < 2
>             or url.scheme not in ("http", "https") or url.query or url.fragment):
>         raise RuntimeError("Expected an HTTP(S) forge push URL ending in /owner/repo")
>     proxy = TOR_PROXY if is_onion(url) else None
>     options = ["-c", "http.followRedirects=false"]
>     if proxy:
>         options += ["-c", f"http.proxy={proxy}"]
>     result = git(*options, "ls-remote", "--", raw, "HEAD", timeout=60, anonymous=True)
>     if result.returncode == 0:
>         return "already exists"
>     if not (MISSING.search(result.stderr) or AUTH_REQUIRED.search(result.stderr)):
>         raise RuntimeError(git_error(result))
>     if url.scheme == "http" and not proxy:
>         raise RuntimeError("Use HTTPS for token authentication outside Tor")
>
>     # Some forges challenge anonymous clients even for nonexistent repositories.
>     with Forge(url, proxy) as forge:
>         if forge.request("GET", forge.repo, (200, 404)).status_code == 200:
>             return "already exists"
>         if dry_run:
>             return f"would create public repository {forge.slug}"
>         checked_git("rev-parse", "--verify", "refs/heads/main^{commit}")
>         login = forge.create(private=False, description=description)
>         print(f"Created {url.hostname}/{forge.slug}", flush=True)
>         # Scope the token to this URL and keep it out of process arguments.
>         basic = base64.b64encode(f"{login}:{forge.token}".encode()).decode()
>         env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_CONFIG_COUNT="1",
>                    GIT_CONFIG_KEY_0=f"http.{raw}.extraHeader",
>                    GIT_CONFIG_VALUE_0=f"Authorization: Basic {basic}")
>         push = subprocess.run(
>             ["git", *options, "push", "--", raw, "refs/heads/main:refs/heads/main"],
>             env=env, capture_output=True, text=True, errors="replace",
>         )
>         if push.returncode:
>             raise RuntimeError(git_error(push))
>         configure(forge, tags)
>         return "published main and configured repository"
>
>
> def main():
>     parser = argparse.ArgumentParser(description=__doc__)
>     parser.add_argument("remotes", nargs="*", help="default: all except upstream")
>     parser.add_argument("--dry-run", action="store_true", help="check only, including API lookups")
>     args = parser.parse_args()
>     config = load_config()
>     description, _ = book_titles(config)
>     tags = topics(config)
>     remotes = args.remotes or [r for r in checked_git("remote") if r != "upstream"]
>     failed = False
>     for remote in remotes:
>         try:
>             urls = checked_git("remote", "get-url", "--push", "--all", "--", remote)
>         except RuntimeError as exc:
>             print(f"{remote}: {exc}", file=sys.stderr)
>             failed = True
>             continue
>         for raw in dict.fromkeys(urls):
>             try:
>                 print(f"{remote}: {publish(raw, description, tags, args.dry_run)}")
>             except subprocess.TimeoutExpired:
>                 print(f"{remote}: git ls-remote timed out", file=sys.stderr)
>                 failed = True
>             except (RuntimeError, OSError, ValueError) as exc:
>                 print(f"{remote}: {exc}", file=sys.stderr)
>                 failed = True
>     return int(failed)
>
>
> if __name__ == "__main__":
>     sys.exit(main())
> PY
> chmod +x scripts/git-remote-create.py
> python3 scripts/git-remote-create.py --help; python3 scripts/git-push.py --help; git diff --stat`
>
> </details>
>
> The script now checks `HEAD` with Git and confirms apparent misses through the authenticated API. That second check helps protect private repositories when a forge hides them from Git. I’ll test both forge flows, including Tor routing and failures that should stop creation.
>
> <details><summary>Ran 6 commands</summary>
>
> - Ran `tail -40 scripts/git-push.py; sed -i '/^def readme_sections(config):/a\    date = str(config.date or "")' bin/update-readme.py
> python3 - <<'PY'
> import runpy
> m=runpy.run_path("bin/update-readme.py")
> print(m["readme_sections"](m["load_config"]()).keys())
> PY
> git status --short | grep -E 'git_|git-|book_name|config.toml|update-readme'`
> - Ran `cat > tests/test_git_remote_create.py <<'PY'
> import importlib.util
> from pathlib import Path
> import sys
> import unittest
> from types import SimpleNamespace
> from unittest.mock import Mock, patch
>
> scripts = Path(__file__).resolve().parents[1] / "scripts"
> sys.path.insert(0, str(scripts))
> spec = importlib.util.spec_from_file_location("create", scripts / "git-remote-create.py")
> create = importlib.util.module_from_spec(spec)
> spec.loader.exec_module(create)
>
>
> class PublishTest(unittest.TestCase):
>     def setUp(self):
>         self.git = self.enterContext(patch.object(create, "git"))
>         self.git.return_value = SimpleNamespace(
>             returncode=128, stderr="remote: Repository not found."
>         )
>         self.push = self.enterContext(patch("subprocess.run"))
>         self.push.return_value.returncode = 0
>         self.enterContext(patch("git_forge.api_token", return_value="secret"))
>         requests = Mock()
>         self.enterContext(patch.dict(sys.modules, requests=requests))
>         self.session = requests.Session.return_value
>         self.session.request.side_effect = self.response
>
>     @staticmethod
>     def response(method, url, **kwargs):
>         status = 404 if method == "GET" and "/repos/" in url else 201 if method == "POST" else 200
>         return Mock(status_code=status, **{"json.return_value": {
>             "login": "me", "html_url": "https://me.github.io/book/",
>         }})
>
>     def test_existing_empty_repo_and_network_failure(self):
>         self.git.return_value.returncode = 0
>         self.assertEqual(create.publish("https://github.com/me/book", "", [], False), "already exists")
>         self.git.return_value.returncode = 128
>         self.git.return_value.stderr = "fatal: connection refused"
>         with self.assertRaises(RuntimeError):
>             create.publish("https://github.com/me/book", "", [], False)
>         self.session.request.assert_not_called()
>         self.push.assert_not_called()
>
>     def test_dry_run_and_hidden_repo(self):
>         url = "https://github.com/me/book"
>         self.assertIn("would create", create.publish(url, "", [], True))
>         self.session.request.side_effect = None
>         self.session.request.return_value.status_code = 200
>         self.assertEqual(create.publish(url, "", [], False), "already exists")
>         self.assertEqual([c.args[0] for c in self.session.request.call_args_list], ["GET", "GET"])
>         self.push.assert_not_called()
>
>     def test_github(self):
>         config = SimpleNamespace(title="Book", subtitle="Part", editor=None, author="A",
>                                  date="2020-01", language="de", git_repo_tags=["extra"])
>         name, _ = create.book_titles(config)
>         self.git.side_effect = [self.git.return_value, Mock(returncode=0, stdout="hash")]
>         create.publish("https://github.com/me/book.git", name, create.topics(config), False)
>         calls = self.session.request.call_args_list
>         self.assertEqual(calls[2].kwargs["json"]["description"], "A - Book: Part (2020)")
>         self.assertFalse(calls[2].kwargs["json"]["private"])
>         self.assertTrue(calls[3].args[1].endswith("/user/starred/me/book"))
>         self.assertEqual(calls[4].kwargs["json"]["names"], ["epub-fxl-files", "german-book", "extra"])
>         self.assertEqual(calls[5].kwargs["json"]["source"], {"branch": "main", "path": "/"})
>         self.assertEqual(calls[6].kwargs["json"]["homepage"], "https://me.github.io/book/")
>         self.assertEqual(self.push.call_args.args[0][-1], "refs/heads/main:refs/heads/main")
>
>     def test_onion_org(self):
>         self.git.side_effect = [self.git.return_value, Mock(returncode=0, stdout="hash")]
>         create.publish("http://forge.onion/git/org/book", "Book", ["english-book"], False)
>         proxy = create.TOR_PROXY
>         self.session.proxies.update.assert_called_once_with(http=proxy, https=proxy)
>         self.assertIn("http.proxy=" + proxy, self.git.call_args_list[0].args)
>         self.assertIn("http.proxy=" + proxy, self.push.call_args.args[0])
>         calls = self.session.request.call_args_list
>         self.assertEqual(calls[2].args[1], "http://forge.onion/git/api/v1/orgs/org/repos")
>         self.assertEqual(len(calls), 5)
> PY
> python3 -m unittest discover -s tests -p test_git_remote_create.py; git diff --check; cat src/epub_fxl_scanner/book_name.py`
> - Ran `head -21 scripts/git_forge.py; grep -nE 'date|title|year' bin/update-readme.py|tail -15; git diff -- config.toml; python3 -m unittest discover -s tests 2>&1 |tail -14`
> - Ran `for d in /nix/store/*-python3-*-env; do if test -d "$d"/lib/python*/site-packages/tomlkit && test -d "$d"/lib/python*/site-packages/requests; then echo "$d"; break; fi; done`
> - Ran `/nix/store/7gm4jmk2lpz04sbzccd9k13mk585ajqk-python3-3.14.7-env/bin/python3 -m unittest discover -s tests 2>&1 |tail -15; ls bin/*metadata*`
> - Ran `d=$(mktemp -d); git archive HEAD bin src config.toml tests | tar -x -C "$d"; cd "$d"; /nix/store/7gm4jmk2lpz04sbzccd9k13mk585ajqk-python3-3.14.7-env/bin/python3 -m unittest discover -s tests 2>&1 | grep -E '^ERROR:|^FAIL:|^FAILED'`
>
> </details>
</details>

Added executable `scripts/git-remote-create.py`.

```bash
# Preview missing repositories
scripts/git-remote-create.py --dry-run

# Create and publish all missing repositories
scripts/git-remote-create.py

# Target a specific remote
scripts/git-remote-create.py github.com
```

The script supports GitHub, Gitea, Forgejo, and Tor onion addresses. It skips existing repositories and `upstream`, creates **public** repositories, pushes `main`, sets the book description, stars the repository, and applies topics. On GitHub, it also enables Pages and sets the website URL.

Configure additional topics in `config.toml`:

```toml
git_repo_tags = ["additional-topic"]
```

Authentication reuses the existing `[git_tokens]` configuration and `~/.git-credentials` fallback.

**Verification:** All four new mocked tests pass. The full suite has five pre-existing failures, confirmed against unchanged HEAD. No live repositories were created.

> > I found existing token lookup and Tor support in `git-push.py`
>
> aah yes, that is why i had this "deja vu" feeling.... we have already implemented parts of this in scripts/git-push.py
>
> so let us not create a new  scripts/git-remote-create.py script, but let us add these features to the scripts/git-push.py script
>
> Response annotation
>
> > I found existing token lookup and Tor support in git-push.py

<details><summary>7 previous messages</summary>

> I’ll fold the setup steps into `git-push.py`, preserve normal pushes to existing repositories, and remove the separate command. :codex-annotation{index="1" id="51e2c7e4-d564-4e28-8c2f-5a0aaa9ff277"}
>
> <details><summary>Ran a command</summary>
>
> - Ran `cat scripts/git-push.py; git status --short scripts tests; tail -65 scripts/git_forge.py`
>
> </details>
>
> `git-push.py` previously created private repositories. Which default should the merged command use for new repositories? GitHub Pages from private repositories may require a paid plan.
> - Keep private by default, use --public for public books
> - Create public repositories by default
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `cat scripts/git-remote-create.py | head -105; head -49 scripts/git_forge.py`
> - Ran `python3 - <<'PY'
> from pathlib import Path
> p=Path("scripts/git-push.py")
> s=p.read_text()
> f=Path("scripts/git_forge.py").read_text()
> c=Path("scripts/git-remote-create.py").read_text()
> s=s[:s.index('import os')]+'''import base64
> from contextlib import ExitStack
> '''+f.replace('import tomllib','import sys\nimport tomllib').replace('unquote, urlsplit','unquote, urlsplit, urlunsplit').replace('anonymous=False):','anonymous=False, headers=()):').replace('    if anonymous:', '''    if headers:
>         count = int(env.get("GIT_CONFIG_COUNT", "0"))
>         for url, header in headers:
>             env[f"GIT_CONFIG_KEY_{count}"] = f"http.{url}.extraHeader"
>             env[f"GIT_CONFIG_VALUE_{count}"] = header
>             count += 1
>         env["GIT_CONFIG_COUNT"] = str(count)
>     if anonymous:''')+'\n\n'+c[c.index('def topics'):c.index('def checked_git')]+c[c.index('def configure'):c.index('def publish')]+s[s.index('def probe'):]
> s=s.replace('clean_url, timeout=30','clean_url, "HEAD", timeout=30').replace('def push(remote, proxy, force):','def push(remote, proxy, force, headers=()):').replace('    print(f"> git', '''    if headers:
>         push_args.append("refs/heads/main:refs/heads/main")
>     print(f"> git''').replace('result = git(*options, *push_args)','result = git(*options, *push_args, headers=headers)')
> s=s.replace('    args = parser.parse_args()', '''    parser.add_argument("--dry-run", action="store_true", help="check remotes without writing")
>     parser.add_argument("--public", action="store_true", help="create public repositories and enable GitHub Pages")
>     args = parser.parse_args()''')
> a=s.index('        result = push(remote')
> b=s.index('    print(f"\\nSummary',a)
> s=s[:a]+'''        with ExitStack() as stack:
>             new = []
>             headers = []
>             problems = []
>             for url in candidates:
>                 try:
>                     if url.scheme == "http" and not is_onion(url):
>                         raise RuntimeError("Use HTTPS for token authentication outside Tor")
>                     forge = stack.enter_context(Forge(url, proxy))
>                     # An anonymous probe can miss an existing private repository.
>                     if forge.request("GET", forge.repo, (200, 404)).status_code == 200:
>                         continue
>                     if args.dry_run:
>                         print(f"{remote}: would create {forge.slug}")
>                         continue
>                     from epub_fxl_scanner.book_name import book_titles
>                     from epub_fxl_scanner.shared import load_config
>
>                     config = load_config()
>                     description, _ = book_titles(config)
>                     tags = topics(config)
>                     branch = git("rev-parse", "--verify", "refs/heads/main^{commit}")
>                     if branch.returncode:
>                         raise RuntimeError(git_error(branch))
>                     login = forge.create(private=not args.public, description=description)
>                     created += 1
>                     print(f"Created {url.hostname}/{forge.slug}", flush=True)
>                     new.append((forge, tags))
>                     basic = base64.b64encode(f"{login}:{forge.token}".encode()).decode()
>                     headers.append((url.geturl(), f"Authorization: Basic {basic}"))
>                 except (RuntimeError, OSError, ValueError) as exc:
>                     problems.append(f"{remote} ({url.hostname}): {exc}")
>
>             if args.dry_run:
>                 print(f"{remote}: would push")
>             else:
>                 result = push(remote, proxy, args.force, headers)
>                 if result.returncode:
>                     problems.append(f"{remote}: {git_error(result)}")
>                 else:
>                     pushed += 1
>                     # A normal authenticated push can resolve an ambiguous probe.
>                     if not new:
>                         problems.clear()
>                     for forge, tags in new:
>                         try:
>                             configure(forge, tags, args.public)
>                         except (RuntimeError, ValueError) as exc:
>                             problems.append(f"{remote}: {exc}")
>             if problems:
>                 failed += 1
>                 errors.extend(problems)
>
> '''+s[b:]
> s=s.replace('def configure(forge, tags):','def configure(forge, tags, public):').replace('if forge.github:', 'if forge.github and public:').replace('TOR_PROXY =', 'sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))\n\nTOR_PROXY =')
> p.write_text(s)
> PY
> sed -i 's/scripts\/git-push.py and scripts\/git-remote-create.py read/scripts\/git-push.py reads/' config.toml
> python3 scripts/git-push.py --help`
>
> </details>
>
> **git-push.py previously created private repositories. Which default should the merged command use for new repositories? GitHub Pages from private repositories may require a paid plan.**
>
> Create public repositories by default
>
> I’ll make new repositories public by default and add `--private` to retain the previous option. Existing repositories will keep their visibility and settings.
>
> <details><summary>Deleted 2 files, ran 3 commands</summary>
>
> - Ran `python3 - <<'PY'
> from pathlib import Path
> p=Path('scripts/git-push.py')
> s=p.read_text().replace('description="Push to Git remotes."','description="Push to Git remotes and create missing book repositories (public by default)."').replace('"--public", action="store_true", help="create public repositories and enable GitHub Pages"','"--private", action="store_true", help="create private repositories and skip GitHub Pages"').replace('private=not args.public','private=args.private').replace('configure(forge, tags, args.public)','configure(forge, tags, not args.private)')
> s=s.replace('            for url in candidates:', '            confirmed_missing = False\n            for url in candidates:').replace('                    if args.dry_run:', '                    confirmed_missing = True\n                    if args.dry_run:').replace('            else:\n                result = push', '            elif not confirmed_missing or new:\n                result = push')
> p.write_text(s)
> p=Path('tests/test_git_remote_create.py')
> s=p.read_text().replace('git-remote-create.py','git-push.py').replace('create = importlib','push = importlib').replace('exec_module(create)','exec_module(push)').replace('spec_from_file_location("create"','spec_from_file_location("push"')
> a=s.index('        self.git =')
> b=s.index('        requests =',a)
> s=s[:a]+'''        self.url = "https://github.com/me/book.git"
>         self.probe = SimpleNamespace(returncode=128, stderr="remote: Repository not found.")
>         self.git = self.enterContext(patch.object(push, "git", side_effect=self.run_git))
>         self.enterContext(patch.object(push, "api_token", return_value="secret"))
>         config = SimpleNamespace(title="Book", subtitle="Part", editor=None, author="A",
>                                  date="2020-01", language="de", git_repo_tags=["extra"])
>         self.enterContext(patch("epub_fxl_scanner.shared.load_config", return_value=config))
> '''+s[b:]
> s=s[:s.index('    def test_existing')]+'''    def run_git(self, *args, **kwargs):
>         if "ls-remote" in args:
>             self.assertEqual(args[-1], "HEAD")
>             return self.probe
>         stdout = self.url if "get-url" in args else ""
>         return SimpleNamespace(returncode=0, stdout=stdout, stderr="")
>
>     def run_script(self, *args):
>         with patch.object(sys, "argv", ["git-push.py", *args, "origin"]):
>             return push.main()
>
>     def test_existing_empty_repo_and_network_failure(self):
>         for rc in (0, 128):
>             self.probe.returncode = rc
>             self.probe.stderr = "fatal: connection refused"
>             self.assertEqual(self.run_script("--force"), 0)
>             self.assertEqual(self.git.call_args.args, ("push", "--force", "--", "origin"))
>         self.session.request.assert_not_called()
>
>     def test_dry_run_and_hidden_repo(self):
>         self.assertEqual(self.run_script("--dry-run"), 0)
>         self.assertFalse(any("push" in c.args for c in self.git.call_args_list))
>         self.session.request.side_effect = None
>         self.session.request.return_value.status_code = 200
>         self.assertEqual(self.run_script(), 0)
>         self.assertEqual([c.args[0] for c in self.session.request.call_args_list], ["GET", "GET"])
>         self.assertEqual(self.git.call_args.args, ("push", "--", "origin"))
>
>     def test_private(self):
>         self.assertEqual(self.run_script("--private"), 0)
>         calls = self.session.request.call_args_list
>         self.assertTrue(calls[2].kwargs["json"]["private"])
>         self.assertEqual(len(calls), 5)
>
>     def test_github(self):
>         self.assertEqual(self.run_script(), 0)
> '''+s[s.index('        calls =',s.index('    def test_github')):]
> s=s.replace('self.push.call_args.args[0][-1]', 'self.git.call_args.args[-1]')
> a=s.index('        self.git.side_effect',s.index('    def test_onion'))
> b=s.index('        calls =',a)
> s=s[:a]+'''        self.url = "http://forge.onion/git/org/book"
>         self.assertEqual(self.run_script(), 0)
>         proxy = push.TOR_PROXY
>         self.session.proxies.update.assert_called_once_with(http=proxy, https=proxy)
>         self.assertIn(f"http.{self.url}.proxy={proxy}", self.git.call_args_list[2].args)
>         self.assertIn("remote.origin.proxy=" + proxy, self.git.call_args.args)
> '''+s[b:]
> p.rename('tests/test_git_push.py').write_text(s)
> PY
> python3 -m unittest discover -s tests -p test_git_push.py; git diff --stat`
> - Deleted `./scripts/git-remote-create.py` (+0 -137)
> - Deleted `./scripts/git_forge.py` (+0 -155)
> - Ran `git status --short scripts tests; sed -n '163,241p' scripts/git-push.py; git diff --check`
> - Ran `set -e
> script=$PWD/scripts/git-push.py
> d=$(mktemp -d)
> git init -q --bare -b main "$d/dest"
> git init -q -b main "$d/book"
> cd "$d/book"
> git -c user.email=test@example.org -c user.name=test commit -q --allow-empty -m test
> git remote add origin "$d/dest"
> git remote add upstream "$d/dest"
> python3 "$script" --dry-run
> test -z "$(git ls-remote origin HEAD)"
> python3 "$script"
> test "$(git rev-parse HEAD)" = "$(git --git-dir="$d/dest" rev-parse HEAD)"`
>
> </details>
</details>

Merged the repository creation and configuration features into `scripts/git-push.py` and removed `scripts/git-remote-create.py`. :codex-annotation{index="1" id="51e2c7e4-d564-4e28-8c2f-5a0aaa9ff277"}

```bash
scripts/git-push.py             # Push to all remotes except upstream
scripts/git-push.py github.com  # Push to one remote
scripts/git-push.py --dry-run   # Preview operations
scripts/git-push.py --private   # Create private repositories
```

New repositories are **public by default**, with automatic descriptions, stars, topics, GitHub Pages, and website URLs. Existing repositories retain their settings.

All five mocked tests pass, along with a local Git push integration test. No live forge repositories were created.
