#!/usr/bin/env python3

import argparse
import base64
from contextlib import ExitStack
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib
from urllib.parse import quote, unquote, urlsplit, urlunsplit


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

TOR_PROXY = "socks5h://127.0.0.1:9050"
PROJECT_CONFIG = Path(__file__).resolve().parents[1] / "config.toml"
MISSING = re.compile(
    r"repository .*not found|repository does not exist|returned error: 404"
    r"|push to create is not enabled",
    re.IGNORECASE,
)
AUTH_REQUIRED = re.compile(
    r"could not read (?:username|password)|returned error: 401", re.IGNORECASE,
)


def git(*args, timeout=None, anonymous=False, headers=()):
    env = dict(os.environ, LC_ALL="C", GIT_TERMINAL_PROMPT="0")
    if headers:
        count = int(env.get("GIT_CONFIG_COUNT", "0"))
        for url, header in headers:
            env[f"GIT_CONFIG_KEY_{count}"] = f"http.{url}.extraHeader"
            env[f"GIT_CONFIG_VALUE_{count}"] = header
            count += 1
        env["GIT_CONFIG_COUNT"] = str(count)
    if anonymous:
        env["GIT_ASKPASS"] = "/bin/false"
    return subprocess.run(
        ["git", *args], env=env, capture_output=True, text=True,
        errors="replace", timeout=timeout,
    )


def redact(message):
    return re.sub(r"(https?://)[^/\s'\"]+@", r"\1", message)


def git_error(result):
    lines = result.stderr.strip().splitlines()
    for prefix in ("remote:", "fatal:", "error:"):
        for line in lines:
            if line.startswith(prefix):
                return redact(line)[:240]
    return redact(lines[-1])[:240] if lines else f"Git exited with status {result.returncode}"


def read_config(path):
    try:
        with path.open("rb") as file:
            return tomllib.load(file)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        raise RuntimeError(f"Cannot read {path}") from None


def api_token(url):
    host = url.netloc.rsplit("@", 1)[-1].lower()
    app_name = read_config(PROJECT_CONFIG).get("app_name")
    if isinstance(app_name, str) and app_name:
        config_path = Path.home() / ".config" / app_name / "config.toml"
        tokens = read_config(config_path).get("git_tokens", {})
        if not isinstance(tokens, dict):
            raise RuntimeError(f"Expected a [git_tokens] table in {config_path}")
        token = tokens.get(host)
        if isinstance(token, str) and token:
            return token

    credentials_path = Path.home() / ".git-credentials"
    try:
        entries = credentials_path.read_text().splitlines()
    except FileNotFoundError:
        return None

    path = unquote(url.path).strip("/").removesuffix(".git")
    matches = []
    for entry in entries:
        try:
            stored = urlsplit(entry)
        except ValueError:
            continue
        if stored.scheme != url.scheme or stored.netloc.rsplit("@", 1)[-1].lower() != host:
            continue
        if not stored.password or (url.username and url.username != stored.username):
            continue
        scope = unquote(stored.path).strip("/").removesuffix(".git")
        if not scope or path == scope or path.startswith(scope + "/"):
            matches.append((len(scope), unquote(stored.password)))
    return max(matches, key=lambda match: match[0])[1] if matches else None


def is_onion(url):
    return bool(url.hostname and url.hostname.endswith(".onion"))


class Forge:
    """Common GitHub and Gitea/Forgejo REST operations."""

    def __init__(self, url, proxy):
        parts = url.path.strip("/").split("/")
        self.owner, self.name = (unquote(part) for part in parts[-2:])
        self.name = self.name.removesuffix(".git")
        if any(not part or part in {".", ".."} or "/" in part
               for part in (self.owner, self.name)):
            raise RuntimeError("Invalid repository owner or name")
        self.token = api_token(url)
        if not self.token:
            raise RuntimeError("No API token in the user config or ~/.git-credentials")
        try:
            import requests
        except ImportError:
            raise RuntimeError("Repository creation requires requests[socks]") from None

        self.github = url.hostname == "github.com"
        host = url.netloc.rsplit("@", 1)[-1]
        prefix = "/".join(parts[:-2])
        self.api = "https://api.github.com" if self.github else (
            f"{url.scheme}://{host}{'/' + prefix if prefix else ''}/api/v1"
        )
        self.slug = f"{quote(self.owner, safe='')}/{quote(self.name, safe='')}"
        self.repo = f"/repos/{self.slug}"
        self.session = requests.Session()
        self.session.trust_env = False
        auth = "Bearer" if self.github else "token"
        self.session.headers.update(Authorization=f"{auth} {self.token}", Accept="application/json")
        if proxy:
            self.session.proxies.update(http=proxy, https=proxy)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.session.close()

    def request(self, method, path, expected=(200, 201, 204), **kwargs):
        import requests

        try:
            response = self.session.request(
                method, self.api + path, timeout=30, allow_redirects=False, **kwargs,
            )
        except requests.RequestException as exc:
            raise RuntimeError(f"{method} {path} failed ({type(exc).__name__})") from None
        if response.status_code not in expected:
            raise RuntimeError(f"{method} {path} returned HTTP {response.status_code}")
        return response

    def create(self, private, **settings):
        login = self.request("GET", "/user").json().get("login")
        if not isinstance(login, str) or not login:
            raise RuntimeError("Invalid API account response")
        endpoint = "/user/repos" if login.casefold() == self.owner.casefold() else (
            f"/orgs/{quote(self.owner, safe='')}/repos"
        )
        self.request("POST", endpoint, (201,), json={
            "name": self.name, "private": private, "auto_init": False, **settings,
        })
        return login


def topics(config):
    names = ["epub-fxl-files"]
    language = {"de": "german-book", "en": "english-book"}.get(config.language)
    if language:
        names.append(language)
    extra = getattr(config, "git_repo_tags", [])
    if not isinstance(extra, list) or not all(isinstance(t, str) and t for t in extra):
        raise ValueError("git_repo_tags must be an array of nonempty strings")
    return list(dict.fromkeys(names + extra))


def configure(forge, tags, public):
    errors = []
    actions = [
        ("PUT", "/user/starred/" + forge.slug, {}),
        ("PUT", forge.repo + "/topics", {"json": {"names": tags}}),
    ]
    if forge.github and public:
        actions.append(("POST", forge.repo + "/pages", {
            "json": {"source": {"branch": "main", "path": "/"}},
        }))
    for method, path, kwargs in actions:
        try:
            response = forge.request(method, path, **kwargs)
            if path.endswith("/pages") and method == "POST":
                website = response.json().get("html_url")
                if not website:
                    raise RuntimeError("Missing Pages URL in GitHub response")
                forge.request("PATCH", forge.repo, json={"homepage": website})
        except (RuntimeError, ValueError) as exc:
            errors.append(str(exc))
    if errors:
        raise RuntimeError(", ".join(errors))


def probe(url, proxy):
    clean_url = urlunsplit((url.scheme, url.netloc.rsplit("@", 1)[-1], url.path, "", ""))
    options = [
        "-c", "credential.helper=", "-c", "http.extraHeader=",
        "-c", f"http.{clean_url}.extraHeader=", "-c", "http.followRedirects=false",
    ]
    if proxy:
        options += ["-c", f"http.{clean_url}.proxy={proxy}"]
    try:
        result = git(*options, "ls-remote", "--", clean_url, "HEAD", timeout=30, anonymous=True)
    except subprocess.TimeoutExpired:
        return False
    return result.returncode != 0 and bool(
        MISSING.search(result.stderr) or AUTH_REQUIRED.search(result.stderr)
    )


def push(remote, proxy, force, headers=()):
    push_args = ["push"]
    if force:
        push_args.append("--force")
    push_args.extend(("--", remote))
    if headers:
        push_args.append("refs/heads/main:refs/heads/main")
    print(f"> git {' '.join(push_args)}", flush=True)
    options = ["-c", f"remote.{remote}.proxy={proxy}"] if proxy else []
    result = git(*options, *push_args, headers=headers)
    if result.stdout:
        print(redact(result.stdout), end="", flush=True)
    if result.stderr:
        print(redact(result.stderr), end="", file=sys.stderr, flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description="Push to Git remotes and create missing book repositories (public by default).")
    parser.add_argument(
        "remote", nargs="?", help="remote to push to (default: all except upstream)",
    )
    parser.add_argument("-f", "--force", action="store_true", help="force the push")
    parser.add_argument("--dry-run", action="store_true", help="check remotes without writing")
    parser.add_argument("--private", action="store_true", help="create private repositories and skip GitHub Pages")
    args = parser.parse_args()

    errors = []
    remotes = []
    pushed = created = skipped = failed = 0
    if args.remote is None:
        result = git("remote")
        if result.returncode:
            errors.append(git_error(result))
            failed += 1
        remote_names = result.stdout.splitlines()
    else:
        remote_names = [args.remote]

    for remote in remote_names:
        if args.remote is None and remote == "upstream":
            skipped += 1
            continue
        result = git("remote", "get-url", "--push", "--all", "--", remote)
        if result.returncode:
            errors.append(f"{remote}: {git_error(result)}")
            failed += 1
            continue
        try:
            urls = [urlsplit(line) for line in result.stdout.splitlines()]
        except ValueError:
            errors.append(f"{remote}: Invalid push URL")
            failed += 1
            continue
        remotes.append((remote, urls))

    for remote, urls in sorted(remotes, key=lambda item: any(map(is_onion, item[1]))):
        proxy = None
        if any(map(is_onion, urls)):
            configured = git("config", "--get", f"remote.{remote}.proxy").stdout.strip()
            proxy = configured if configured.startswith("socks5h://") else TOR_PROXY

        candidates = [
            url for url in dict.fromkeys(urls)
            if url.scheme in {"http", "https"} and url.hostname
            and len(url.path.strip("/").split("/")) >= 2
            and probe(url, proxy)
        ]
        with ExitStack() as stack:
            new = []
            headers = []
            problems = []
            confirmed_missing = False
            for url in candidates:
                try:
                    if url.scheme == "http" and not is_onion(url):
                        raise RuntimeError("Use HTTPS for token authentication outside Tor")
                    forge = stack.enter_context(Forge(url, proxy))
                    # An anonymous probe can miss an existing private repository.
                    if forge.request("GET", forge.repo, (200, 404)).status_code == 200:
                        continue
                    confirmed_missing = True
                    if args.dry_run:
                        print(f"{remote}: would create {forge.slug}")
                        continue
                    from epub_fxl_scanner.book_name import book_titles
                    from epub_fxl_scanner.shared import load_config

                    config = load_config()
                    description, _ = book_titles(config)
                    tags = topics(config)
                    branch = git("rev-parse", "--verify", "refs/heads/main^{commit}")
                    if branch.returncode:
                        raise RuntimeError(git_error(branch))
                    login = forge.create(private=args.private, description=description)
                    created += 1
                    print(f"Created {url.hostname}/{forge.slug}", flush=True)
                    new.append((forge, tags))
                    basic = base64.b64encode(f"{login}:{forge.token}".encode()).decode()
                    headers.append((url.geturl(), f"Authorization: Basic {basic}"))
                except (RuntimeError, OSError, ValueError) as exc:
                    problems.append(f"{remote} ({url.hostname}): {exc}")

            if args.dry_run:
                print(f"{remote}: would push")
            elif not confirmed_missing or new:
                result = push(remote, proxy, args.force, headers)
                if result.returncode:
                    problems.append(f"{remote}: {git_error(result)}")
                else:
                    pushed += 1
                    # A normal authenticated push can resolve an ambiguous probe.
                    if not new:
                        problems.clear()
                    for forge, tags in new:
                        try:
                            configure(forge, tags, not args.private)
                        except (RuntimeError, ValueError) as exc:
                            problems.append(f"{remote}: {exc}")
            if problems:
                failed += 1
                errors.extend(problems)

    print(f"\nSummary — {pushed} pushed, {created} created, {skipped} skipped, {failed} failed")
    if errors:
        print("Errors")
        for error in errors:
            print(f"  - {error}")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
