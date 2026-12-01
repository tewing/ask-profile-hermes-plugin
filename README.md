# ask-profile-hermes-plugin

A [Hermes Agent](https://hermes-agent.nousresearch.com) plugin with one tool, `ask_profile`, that hands a task to another profile on the same multiplexed gateway and waits for its answer.

It posts the task to the gateway's API server at `/p/<profile>/v1/chat/completions`, so the target runs a full turn with its own plugins, secrets and `SOUL.md`. That is what `delegate_task` profile routes can't do: a routed child keeps the caller's tools, and plugin tools keep the caller's secrets.

Use it to keep an account in one profile (for example a `media` profile that alone holds a streaming account) while other profiles can still ask it for things.

## Configuration

Set these in the calling profile's secrets:

| Variable | Default | Purpose |
| --- | --- | --- |
| `ASK_PROFILE_KEY_<PROFILE>` | none | The target profile's `API_SERVER_KEY`. Takes precedence when set. |
| `ASK_PROFILE_KEY` | none | Shared fallback key used when no per-profile key is set. A profile with neither can't be asked. |
| `ASK_PROFILE_URL` | `http://127.0.0.1:8642` | The gateway's API server |
| `ASK_PROFILE_TIMEOUT` | `240` | Seconds to wait for the answer |

The target profile needs its own `API_SERVER_KEY` and the API server enabled.

## Install

```bash
hermes plugins install tewing/ask-profile-hermes-plugin --enable
```

## Development

```bash
python3 -m unittest discover -s tests
```

## License

MIT
