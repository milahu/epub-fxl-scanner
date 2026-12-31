import importlib.util
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

scripts = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(scripts))
spec = importlib.util.spec_from_file_location("push", scripts / "git-push.py")
push = importlib.util.module_from_spec(spec)
spec.loader.exec_module(push)


class PublishTest(unittest.TestCase):
    def setUp(self):
        self.url = "https://github.com/me/book.git"
        self.probe = SimpleNamespace(returncode=128, stderr="remote: Repository not found.")
        self.git = self.enterContext(patch.object(push, "git", side_effect=self.run_git))
        self.enterContext(patch.object(push, "api_token", return_value="secret"))
        config = SimpleNamespace(title="Book", subtitle="Part", editor=None, author="A",
                                 date="2020-01", language="de", git_repo_tags=["extra"])
        self.enterContext(patch("epub_fxl_scanner.shared.load_config", return_value=config))
        requests = Mock()
        self.enterContext(patch.dict(sys.modules, requests=requests))
        self.session = requests.Session.return_value
        self.session.request.side_effect = self.response

    @staticmethod
    def response(method, url, **kwargs):
        status = 404 if method == "GET" and "/repos/" in url else 201 if method == "POST" else 200
        return Mock(status_code=status, **{"json.return_value": {
            "login": "me", "html_url": "https://me.github.io/book/",
        }})

    def run_git(self, *args, **kwargs):
        if "ls-remote" in args:
            self.assertEqual(args[-1], "HEAD")
            return self.probe
        stdout = self.url if "get-url" in args else ""
        return SimpleNamespace(returncode=0, stdout=stdout, stderr="")

    def run_script(self, *args):
        with patch.object(sys, "argv", ["git-push.py", *args, "origin"]):
            return push.main()

    def test_existing_empty_repo_and_network_failure(self):
        for rc in (0, 128):
            self.probe.returncode = rc
            self.probe.stderr = "fatal: connection refused"
            self.assertEqual(self.run_script("--force"), 0)
            self.assertEqual(self.git.call_args.args, ("push", "--force", "--", "origin"))
        self.session.request.assert_not_called()

    def test_dry_run_and_hidden_repo(self):
        self.assertEqual(self.run_script("--dry-run"), 0)
        self.assertFalse(any("push" in c.args for c in self.git.call_args_list))
        self.session.request.side_effect = None
        self.session.request.return_value.status_code = 200
        self.assertEqual(self.run_script(), 0)
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list], ["GET", "GET"])
        self.assertEqual(self.git.call_args.args, ("push", "--", "origin"))

    def test_private(self):
        self.assertEqual(self.run_script("--private"), 0)
        calls = self.session.request.call_args_list
        self.assertTrue(calls[2].kwargs["json"]["private"])
        self.assertEqual(len(calls), 5)

    def test_github(self):
        self.assertEqual(self.run_script(), 0)
        calls = self.session.request.call_args_list
        self.assertEqual(calls[2].kwargs["json"]["description"], "A - Book: Part (2020)")
        self.assertFalse(calls[2].kwargs["json"]["private"])
        self.assertTrue(calls[3].args[1].endswith("/user/starred/me/book"))
        self.assertEqual(calls[4].kwargs["json"]["names"], ["epub-fxl-files", "german-book", "extra"])
        self.assertEqual(calls[5].kwargs["json"]["source"], {"branch": "main", "path": "/"})
        self.assertEqual(calls[6].kwargs["json"]["homepage"], "https://me.github.io/book/")
        self.assertEqual(self.git.call_args.args[-1], "refs/heads/main:refs/heads/main")

    def test_onion_org(self):
        self.url = "http://forge.onion/git/org/book"
        self.assertEqual(self.run_script(), 0)
        proxy = push.TOR_PROXY
        self.session.proxies.update.assert_called_once_with(http=proxy, https=proxy)
        self.assertIn(f"http.{self.url}.proxy={proxy}", self.git.call_args_list[2].args)
        self.assertIn("remote.origin.proxy=" + proxy, self.git.call_args.args)
        calls = self.session.request.call_args_list
        self.assertEqual(calls[2].args[1], "http://forge.onion/git/api/v1/orgs/org/repos")
        self.assertEqual(len(calls), 5)
