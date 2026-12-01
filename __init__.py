"""ask_profile: hand a task to another Hermes profile on the same gateway and return its answer.

Posts the task to the gateway's API server at /p/<profile>/v1/chat/completions, so the
target runs a full turn with its own plugins, secrets and SOUL.md. delegate_task profile
routes can't do that: a routed child keeps the caller's tools, and plugin tools keep the
caller's secrets. The caller holds only the target's API key (ASK_PROFILE_KEY_<PROFILE>).
"""

import json
import os
import re
import urllib.error
import urllib.request
import uuid

DEFAULT_URL = "http://127.0.0.1:8642"


def _env(name, default=None):
    # Under a multiplexed gateway os.environ is pod-wide; the profile's keys come from its scope.
    try:
        from agent.secret_scope import get_secret
    except ImportError:  # outside Hermes (tests)
        return os.environ.get(name, default)
    return get_secret(name, default)


def _post(url, headers, body, timeout):
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def _err(msg):
    return json.dumps({"success": False, "error": msg})


def ask_profile(p, env=_env, post=_post):
    # voice transcripts split names ("Home Lab"), so drop all whitespace
    profile = re.sub(r"\s+", "", str(p.get("profile") or "")).lower()
    task = str(p.get("task") or "").strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", profile):
        return _err("profile must be a Hermes profile name, e.g. media")
    if not task:
        return _err("task is required")
    key = env("ASK_PROFILE_KEY_" + profile.upper().replace("-", "_")) or env("ASK_PROFILE_KEY")
    if not key:
        return _err("profile %r is not reachable from here (no ASK_PROFILE_KEY_%s or ASK_PROFILE_KEY)"
                    % (profile, profile.upper().replace("-", "_")))
    base = (env("ASK_PROFILE_URL") or DEFAULT_URL).rstrip("/")
    timeout = float(env("ASK_PROFILE_TIMEOUT") or 240)
    body = json.dumps({"model": "hermes", "messages": [{"role": "user", "content": task}]}).encode()
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json",
               "X-Hermes-Session-Id": "ask-%s-%s" % (profile, uuid.uuid4().hex[:12])}
    try:
        status, raw = post("%s/p/%s/v1/chat/completions" % (base, profile), headers, body, timeout)
    except OSError as e:  # connection refused, timeout
        return _err("could not reach profile %s: %s" % (profile, e))
    if status != 200:
        return _err("profile %s answered HTTP %s: %s" % (profile, status, raw[:300].decode(errors="replace")))
    try:
        answer = json.loads(raw)["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError):
        return _err("profile %s returned an unexpected response" % profile)
    return json.dumps({"success": True, "profile": profile, "answer": answer})


SCHEMA = {
    "name": "ask_profile",
    "description": "Hand a task to another Hermes profile (for example media, which owns movies, TV, "
                   "music and the Nuvio account) and wait for its answer. The profile runs it with its "
                   "own tools and accounts. Write the task as a complete request; it can't see this chat.",
    "parameters": {"type": "object", "properties": {
        "profile": {"type": "string", "description": "Target profile name, e.g. media"},
        "task": {"type": "string", "description": "The full request, with any context it needs"},
    }, "required": ["profile", "task"]},
}


def _handler(params, **kwargs):
    del kwargs
    try:
        return ask_profile(params or {})
    except Exception as e:  # noqa: BLE001 - tools must return, never raise
        return _err(str(e))


def register(ctx):
    ctx.register_tool(name="ask_profile", toolset="ask_profile", schema=SCHEMA,
                      handler=_handler, description=SCHEMA["description"])
