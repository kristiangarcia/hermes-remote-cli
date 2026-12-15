# hermes-remote-cli

Run the [Hermes Agent](https://github.com/NousResearch/hermes-agent) CLI/TUI, and Orca's Chat, against an agent that
lives on a remote gateway: same memory, skills and model as the server, from any terminal.

Hermes does not ship this yet ([#114691](https://github.com/NousResearch/hermes-agent/issues/114691)): its CLI always
creates a local agent, and attaching to a remote one is a Desktop-only feature. This project is an external shim until it
does. Once Hermes implements it, run `make uninstall`.

## How it works

```
hermes chat ──► bin/hermes ──► python -m hermes_remote proxy ──ws+ticket──► remote gateway (agent X)
hermes acp  ──► bin/hermes ──► bin/hermes-acp-bridge ──ssh──► docker exec … hermes -p X acp
hermes <any other command> ──► real local hermes
```

- **Wrapper (`bin/hermes`)** replaces `~/.local/bin/hermes`. Chat/TUI go to the proxy, `acp` to the bridge, everything else
  (`config`, `gateway`, `update`, `doctor`, …) to the real local Hermes. `HERMES_REMOTE_LOCAL=1 hermes …` forces local.
- **Proxy (`src/hermes_remote`)** listens on a loopback port and points the Hermes TUI at it through
  `HERMES_TUI_GATEWAY_URL`. For every connection it authenticates against the gateway using a connection from Hermes'
  registry (OAuth: a single-use WebSocket ticket minted with Hermes Desktop's stored sign-in; token: the saved session
  token, plus any extra headers such as Cloudflare Access), and injects `params.profile=<agent>` into requests; without it the shared gateway
  lands on its root agent. It also hides the "client not attached locally" warning.
- **Bridge (`bin/hermes-acp-bridge`)** runs `hermes acp` for the agent on the server over SSH with a clean stdio channel,
  rewriting the client's working directory (which does not exist on the server). Orca's Chat speaks ACP.
- `-p <agent>` selects a different remote agent for one invocation.

## Requirements

- macOS or Linux with `bash`, `perl` and Hermes installed (the proxy runs on Hermes' own Python).
- A remote connection in Hermes' registry (`~/.hermes/gateway-connections.json`): either saved and signed in with Hermes
  Desktop (OAuth), or a `token` connection, which needs no Desktop (see below).
- For the ACP bridge: SSH access to the server and a `~/.ssh/config` alias.

## Install

```sh
make install                      # first run creates ~/.config/hermes-remote/config.env
$EDITOR ~/.config/hermes-remote/config.env   # see examples/config.env
make install && hermes-remote check
```

In Orca, set **Settings → Agents → Hermes → Command** to `hermes`; it works for both Chat and CLI.

## Configuration

`${XDG_CONFIG_HOME:-~/.config}/hermes-remote/config.env`:

| Variable | Meaning |
| --- | --- |
| `HERMES_REMOTE_CONNECTION_ID` | Id of the connection saved in Hermes Desktop (`~/.hermes/gateway-connections.json`) |
| `HERMES_REMOTE_HOST` | Optional: override the host of the saved connection URL |
| `HERMES_REMOTE_AGENT` | Agent (profile) to enter on the server |
| `HERMES_REMOTE_SSH_HOST` | `~/.ssh/config` alias of the server (bridge only) |
| `HERMES_REMOTE_CONTAINER` | Container running Hermes on the server (bridge only) |
| `HERMES_REMOTE_SERVER_HOME` / `_SERVER_CWD` | Hermes' `HOME` and working directory on the server (bridge only) |
| `HERMES_REMOTE_REAL` | Optional: path of the real local Hermes binary |
| `HERMES_REMOTE_DEBUG` | Optional: log proxy traffic to `$TMPDIR/hermes-remote.log` |

## Letting the remote agent act on this computer (opt-in)

The gateway lets any authenticated client declare "the user's computer"; the agent then gets a `device="user"` option on
its terminal and file tools. Hermes Desktop implements the client side; so does this project, in the proxy
(`src/hermes_remote/device.py`), so it also works from a plain terminal. **This is remote command execution on your
machine, so it is off by default.** Set `HERMES_REMOTE_DEVICE` in the config:

| Mode | Behaviour |
| --- | --- |
| `off` | (default) nothing is declared; the agent cannot touch this computer |
| `ask` | a native dialog (macOS) shows the exact command for every action: Allow once / Allow for this chat / Deny. No dialog tool available means deny |
| `always` | grants without asking; only for agents and servers you fully trust |

`device.exec` only runs under a grant this computer issued itself, and every decision and command is appended to
`~/.local/state/hermes-remote/device.log`. It applies to the CLI/TUI path; Orca's Chat (ACP over SSH) does not use it.

## Using it without Hermes Desktop

The registry is a plain file shared by Hermes' clients. Without Desktop, add a token connection by hand to
`~/.hermes/gateway-connections.json` (`"kind": "remote"`, `"authMode": "token"`, `"url"` and `"token"`, the gateway's
session token; optional `"headers"` for things like Cloudflare Access), then set `HERMES_REMOTE_CONNECTION_ID` to its id. The ACP bridge
(Orca Chat) never needs Desktop or a local Hermes: it only needs `ssh` and `perl`.

## Surviving Hermes updates

- No hard-coded Hermes paths: the real binary and the Python environment are discovered, and the wrapper skips itself.
- The proxy reads the profile-scoped verb list from the installed Hermes source (`gateway/session_controls.py`) and falls
  back to an embedded copy if it moves. It also scopes every request that carries a `session_id`.
- The installer puts `~/.local/share/hermes-remote/bin` first in zsh's `PATH` (`~/.zshenv`), so a `hermes update` that
  rewrites `~/.local/bin/hermes` does not break shells. Elsewhere, `hermes-remote heal` restores the wrapper.
- After updating Hermes run `hermes-remote check`; on failure set `HERMES_REMOTE_DEBUG=1`.

## Limitations

- Tools run on the server, so the agent cannot see the client's files. The CLI starts in `/usr`, a directory that exists on
  both sides.
- Model and reasoning effort come from the server; the client banner shows its own local config's model.
- Depends on Hermes internals (`gateway_connections_reach`, the profile-scoped verb list) that may change between releases.

## Development

```sh
make lint   # bash -n, compileall and ShellCheck (if installed)
make test   # unittest + wrapper routing tests
```

## License

[MIT](LICENSE)
