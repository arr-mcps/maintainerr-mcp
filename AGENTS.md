# AGENTS.md - maintainerr-mcp

MCP server exposing Maintainerr's REST API as 14 resource-scoped portmanteau
tools (226 operations). Uses FastMCP, `uv` for deps. Tested against Maintainerr
3.33.0 (the version running in CT 118 on the new box).

## Tool design

Exactly 14 tools are registered, one per entry in `_GROUPS` in
`maintainerr_mcp.py`: `maintainerr_system`, `maintainerr_settings`,
`maintainerr_servarr`, `maintainerr_media_server`, `maintainerr_rules`,
`maintainerr_collections`, `maintainerr_notifications`, `maintainerr_overlays`,
`maintainerr_metadata`, `maintainerr_logs`, `maintainerr_storage`,
`maintainerr_tasks`, `maintainerr_api_proxy`, `maintainerr_integrations`.
Each tool takes an `operation` (a `Literal` of its functions' names) plus an
`arguments` dict and dispatches to a plain async endpoint function. Do not
register individual endpoint functions as tools. See the arr-mcps masterlist
`AGENTS.md` for the rationale (a 226-tool server blows the MCP context budget).

`_register_group` marks a group `readOnlyHint=True` only when every operation
in it is a GET. Currently `maintainerr_system`, `maintainerr_metadata`,
`maintainerr_storage` and `maintainerr_tasks` are read-only; all other groups
are mixed.

`dispatch` returns `ReturnVal = JSONObj | list[Any] | str | int | float | bool | None`
because several Maintainerr endpoints return a bare text scalar (for example
`/api/settings/version` returns `3.33.0` and `/api/rules/count` returns an
integer). FastMCP validates the declared return type, so do not narrow it.

The endpoint list and canonical paths came from the live OpenAPI document at
`http://10.10.10.22:6246/api/swagger-json`; aliases (Seerr/Overseerr/Jellyseerr,
settings Seerr aliases) are collapsed to their first form. Parameter names and
body presence came from the TypeScript controllers in CT 118
(`/opt/maintainerr/apps/server/src/modules/**/*.controller.ts`), because the
Swagger document omits several Zod-validated bodies and query parameters. If
Maintainerr is upgraded, re-check both sources before adding endpoints.

`return` types of endpoint helpers are plain JSON pass-through dictionaries.
Sensitive update fields should use Maintainerr's own placeholder values where
supported. Do not place real API keys, passwords, or tokens in tool descriptions
or commit messages.

## Testing

- Offline suite: `make test` (or `uv run pytest`)
- Live integration (needs `MAINTAINERR_URL`): `make test-integration`
- `tests/test_tools.py` has exact request-shape assertions for a subset, a
  generic smoke test that executes every endpoint function through its group
  with type-appropriate dummy arguments, and `test_all_maintainerr_grouped`,
  which asserts every endpoint function appears in exactly one `_GROUPS` entry.

## Release workflow

Use `make bump-*` (`uv version --bump patch|minor|major`), which updates
`pyproject.toml` and `uv.lock` together. Never hand-edit the version. Commit
message is just the version, tag `v<version>`, then push main and the tag.
Each server is its own git repo with remote `https://github.com/arr-mcps/maintainerr-mcp.git`.
