"""Run: python3 -m unittest discover -s tests"""

import importlib.util
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("ask_profile_plugin", ROOT / "__init__.py")
plugin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plugin)


def env(values):
    return lambda name, default=None: values.get(name, default)


class AskProfileTest(unittest.TestCase):
    def test_posts_to_profile_and_returns_answer(self):
        seen = {}

        def post(url, headers, body, timeout):
            seen.update(url=url, auth=headers["Authorization"], body=json.loads(body), timeout=timeout)
            return 200, json.dumps({"choices": [{"message": {"content": "4 titles"}}]}).encode()

        r = json.loads(plugin.ask_profile({"profile": "Media", "task": "list my library"},
                                          env=env({"ASK_PROFILE_KEY_MEDIA": "k"}), post=post))
        self.assertEqual(r, {"success": True, "profile": "media", "answer": "4 titles"})
        self.assertEqual(seen["url"], "http://127.0.0.1:8642/p/media/v1/chat/completions")
        self.assertEqual(seen["auth"], "Bearer k")
        self.assertEqual(seen["body"]["messages"][0]["content"], "list my library")

    def test_shared_key_fallback(self):
        seen = {}

        def post(url, headers, body, timeout):
            seen["auth"] = headers["Authorization"]
            return 200, json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode()

        # shared key used when only it is set
        r = json.loads(plugin.ask_profile({"profile": "media", "task": "t"},
                                          env=env({"ASK_PROFILE_KEY": "shared"}), post=post))
        self.assertEqual(r, {"success": True, "profile": "media", "answer": "ok"})
        self.assertEqual(seen["auth"], "Bearer shared")
        # per-profile key wins when both set
        r = json.loads(plugin.ask_profile({"profile": "media", "task": "t"},
                                          env=env({"ASK_PROFILE_KEY": "shared",
                                                   "ASK_PROFILE_KEY_MEDIA": "per"}), post=post))
        self.assertEqual(seen["auth"], "Bearer per")

    def test_no_key_means_unreachable(self):
        r = json.loads(plugin.ask_profile({"profile": "media", "task": "x"}, env=env({}),
                                          post=lambda *a: self.fail("must not post")))
        self.assertFalse(r["success"])
        self.assertIn("ASK_PROFILE_KEY_MEDIA", r["error"])

    def test_rejects_bad_profile_name(self):
        r = json.loads(plugin.ask_profile({"profile": "../x", "task": "x"}, env=env({}), post=None))
        self.assertFalse(r["success"])

    def test_spoken_name_with_spaces_is_joined(self):
        calls = []
        plugin.ask_profile({"profile": " Home Lab ", "task": "x"},
                           env=env({"ASK_PROFILE_KEY_HOMELAB": "k"}),
                           post=lambda url, *a: calls.append(url) or (200, b"{}"))
        self.assertIn("/p/homelab/", calls[0])

    def test_http_error_is_reported(self):
        r = json.loads(plugin.ask_profile({"profile": "media", "task": "x"},
                                          env=env({"ASK_PROFILE_KEY_MEDIA": "k"}),
                                          post=lambda *a: (401, b"unauthorized")))
        self.assertFalse(r["success"])
        self.assertIn("401", r["error"])


if __name__ == "__main__":
    unittest.main()
