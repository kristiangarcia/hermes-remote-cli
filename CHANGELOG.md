# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.2.0] - 2026-12-15

### Added
- Opt-in device bridge (`HERMES_REMOTE_DEVICE=ask|always`): the remote agent can run commands and edit files on this
  computer, with native consent dialogs and an audit log.
- Token-authenticated connections (no Hermes Desktop sign-in needed) and extra connection headers.

### Changed
- `HERMES_REMOTE_HOST` is optional: the host comes from the saved connection URL.

## [0.1.0] - 2026-12-15

### Added
- `hermes` wrapper that routes chat/TUI to a remote Hermes gateway and everything else to the local Hermes.
- Local WebSocket proxy that mints single-use tickets from Hermes Desktop's saved sign-in and selects the agent.
- `hermes-acp-bridge`: `hermes acp` for the remote agent over SSH, for Orca's Chat.
- `hermes-remote` management command (`check`, `heal`, `version`).
- Installer/uninstaller, unit and wrapper tests, ShellCheck and CI.

[0.2.0]: https://github.com/kristiangarcia/hermes-remote-cli/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/kristiangarcia/hermes-remote-cli/releases/tag/v0.1.0
