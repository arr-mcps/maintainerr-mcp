"""Offline contract tests for the Maintainerr MCP tools."""

import base64
import inspect
import json

import httpx
import pytest
import pytest_asyncio
from fastmcp import Client
from fastmcp.exceptions import ToolError

import maintainerr_mcp


class Recorder:
    def __init__(self):
        self.method = None
        self.url = None
        self.headers = None
        self.json = None
        self.raw = None
        self.response = httpx.Response(200, json={"ok": True})

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.method = request.method
        self.url = request.url
        self.headers = request.headers
        self.raw = request.content
        try:
            self.json = json.loads(request.content) if request.content else None
        except ValueError:
            self.json = None
        return self.response


@pytest.fixture
def recorder():
    return Recorder()


@pytest_asyncio.fixture
async def server(recorder, monkeypatch):
    client = maintainerr_mcp.build_client(
        "http://10.10.10.22:6246",
        "test-key",
        transport=httpx.MockTransport(recorder.handler),
    )
    monkeypatch.setattr(maintainerr_mcp, "_client", client)
    yield maintainerr_mcp.mcp
    await client.aclose()


_OP_GROUP = {
    op: group for group, ops in maintainerr_mcp._GROUPS.items() for op in ops
}


async def call(server, op_name, **kwargs):
    """Call `op_name` (an operation name) through its portmanteau tool."""
    async with Client(server) as client:
        return await client.call_tool(
            _OP_GROUP[op_name], {"operation": op_name, "arguments": kwargs}
        )


@pytest.mark.parametrize(
    ("name", "kwargs", "method", "path"),
    [
        ("maintainerr_app_get_app_status", {}, "GET", "/api/app/status"),
        ("maintainerr_health_health", {}, "GET", "/api/health"),
        ("maintainerr_setting_get_settings", {}, "GET", "/api/settings"),
        ("maintainerr_setting_get_version", {}, "GET", "/api/settings/version"),
        ("maintainerr_setting_patch_settings", {"payload": {}}, "PATCH", "/api/settings"),
        ("maintainerr_rule_get_rule_groups", {}, "GET", "/api/rules"),
        ("maintainerr_rule_get_rule_constants", {}, "GET", "/api/rules/constants"),
        (
            "maintainerr_collection_get_collections",
            {"library_id": "1", "type_id": "movie"},
            "GET",
            "/api/collections",
        ),
        ("maintainerr_collection_create_collection", {"payload": {}}, "POST", "/api/collections"),
        (
            "maintainerr_collection_get_collection_logs",
            {"id": 7, "page": 2, "search": "x", "filter": "all"},
            "GET",
            "/api/collections/logs/7/content/2",
        ),
        (
            "maintainerr_collection_delete_collection_poster",
            {"id": 7},
            "DELETE",
            "/api/collections/7/poster",
        ),
        (
            "maintainerr_media_server_get_server_type",
            {},
            "GET",
            "/api/media-server/type",
        ),
        (
            "maintainerr_media_server_get_library_content",
            {"id": "lib/1"},
            "GET",
            "/api/media-server/library/lib%2F1/content",
        ),
        (
            "maintainerr_media_server_update_collection_visibility",
            {"payload": {}},
            "PUT",
            "/api/media-server/collection/visibility",
        ),
        ("maintainerr_setting_get_radarr_settings", {}, "GET", "/api/settings/radarr"),
        ("maintainerr_servarr_get_radarr_diskspace", {"id": 1}, "GET", "/api/servarr/radarr/1/diskspace"),
        ("maintainerr_setting_get_jellyfin_setting", {}, "GET", "/api/settings/jellyfin"),
        ("maintainerr_setting_test_jellyfin", {"payload": {}}, "POST", "/api/settings/jellyfin/test"),
        ("maintainerr_overlay_get_sections", {}, "GET", "/api/overlays/sections"),
        ("maintainerr_overlay_get_status", {}, "GET", "/api/overlays/status"),
        ("maintainerr_notification_get_notification_agents", {}, "GET", "/api/notifications/agents"),
        ("maintainerr_notification_send_test_notification", {"payload": {}}, "POST", "/api/notifications/test"),
        ("maintainerr_log_get_files", {}, "GET", "/api/logs/files"),
        ("maintainerr_log_set_log_settings", {"payload": {}}, "POST", "/api/logs/settings"),
        ("maintainerr_metadata_get_backdrop_image", {"type": "movie"}, "GET", "/api/metadata/backdrop/movie"),
        ("maintainerr_storage_get_metrics", {}, "GET", "/api/storage-metrics"),
        ("maintainerr_task_get_task_status", {"id": "job 1"}, "GET", "/api/tasks/job%201/status"),
        ("maintainerr_seerr_get_movie", {"id": "123"}, "GET", "/api/seerr/movie/123"),
        ("maintainerr_seerr_delete_media", {"media_id": "456"}, "DELETE", "/api/seerr/media/456"),
        ("maintainerr_tautulli_get_item_stats", {"item_id": "x"}, "GET", "/api/tautulli/items/x"),
    ],
)
async def test_endpoint_routes(server, recorder, name, kwargs, method, path):
    await call(server, name, **kwargs)
    assert recorder.method == method
    assert recorder.url.raw_path.split(b"?")[0].decode() == path


@pytest.mark.parametrize(
    ("name", "kwargs", "method", "path", "body"),
    [
        (
            "maintainerr_setting_update_settings",
            {"payload": {"applicationUrl": "http://x"}},
            "POST",
            "/api/settings",
            {"applicationUrl": "http://x"},
        ),
        (
            "maintainerr_setting_add_radarr_setting",
            {"payload": {"url": "http://x"}},
            "POST",
            "/api/settings/radarr",
            {"url": "http://x"},
        ),
        (
            "maintainerr_setting_save_jellyfin_settings",
            {"payload": {"jellyfin_api_key": "k"}},
            "POST",
            "/api/settings/jellyfin",
            {"jellyfin_api_key": "k"},
        ),
        (
            "maintainerr_rule_set_rules",
            {"payload": {"name": "rule"}},
            "POST",
            "/api/rules",
            {"name": "rule"},
        ),
        (
            "maintainerr_collection_create_collection",
            {"payload": {"name": "Leaving soon"}},
            "POST",
            "/api/collections",
            {"name": "Leaving soon"},
        ),
        (
            "maintainerr_overlay_update_settings",
            {"payload": {"enabled": True}},
            "PUT",
            "/api/overlays/settings",
            {"enabled": True},
        ),
        (
            "maintainerr_notification_send_test_notification",
            {"payload": {"agent": "ntfy"}},
            "POST",
            "/api/notifications/test",
            {"agent": "ntfy"},
        ),
    ],
)
async def test_request_bodies(server, recorder, name, kwargs, method, path, body):
    await call(server, name, **kwargs)
    assert recorder.method == method
    assert recorder.url.path == path
    assert recorder.json == body


async def test_query_parameters(server, recorder):
    await call(
        server,
        "maintainerr_rule_get_rule_groups",
        active_only="true",
        library_id="2",
        type_id=1,
    )
    assert recorder.url.params["activeOnly"] == "true"
    assert recorder.url.params["libraryId"] == "2"
    assert recorder.url.params["typeId"] == "1"


async def test_free_form_query_record(server, recorder):
    await call(
        server,
        "maintainerr_metadata_get_image",
        type="show",
        query={"tmdbId": "123", "season": "1"},
    )
    assert recorder.url.params["tmdbId"] == "123"
    assert recorder.url.params["season"] == "1"


async def test_api_key_header(server, recorder):
    await call(server, "maintainerr_health_health")
    assert recorder.headers["x-api-key"] == "test-key"


async def test_no_api_key_header(recorder, monkeypatch):
    client = maintainerr_mcp.build_client(
        "http://10.10.10.22:6246",
        None,
        transport=httpx.MockTransport(recorder.handler),
    )
    monkeypatch.setattr(maintainerr_mcp, "_client", client)
    await call(maintainerr_mcp.mcp, "maintainerr_health_health")
    assert "x-api-key" not in recorder.headers
    await client.aclose()


async def test_text_scalar_response(server, recorder):
    recorder.response = httpx.Response(
        200, text="3.33.0", headers={"content-type": "text/html"}
    )
    result = await call(server, "maintainerr_setting_get_version")
    assert result.data == "3.33.0"


async def test_integer_scalar_response(server, recorder):
    recorder.response = httpx.Response(
        200, text="7", headers={"content-type": "text/html"}
    )
    result = await call(server, "maintainerr_rule_get_rule_group_count")
    assert result.data == 7


async def test_binary_response_is_base64(server, recorder):
    recorder.response = httpx.Response(200, content=b"\x89PNG\r\n\x1a\n")
    result = await call(server, "maintainerr_collection_get_collection_poster", id=7)
    assert result.data == base64.b64encode(b"\x89PNG\r\n\x1a\n").decode("ascii")


async def test_file_upload(server, recorder):
    await call(
        server,
        "maintainerr_collection_upload_collection_poster",
        id=7,
        file_b64=base64.b64encode(b"png-bytes").decode("ascii"),
    )
    assert recorder.method == "POST"
    assert recorder.url.path == "/api/collections/7/poster"
    assert "multipart/form-data" in recorder.headers["content-type"]
    assert b"png-bytes" in (recorder.raw or b"")


async def test_list_returning_tool(server, recorder):
    recorder.response = httpx.Response(200, json=[{"id": 1}, {"id": 2}])
    result = await call(server, "maintainerr_notification_get_notification_agents")
    assert result.structured_content == {"result": [{"id": 1}, {"id": 2}]}
    assert result.data is not None


async def test_error_message(server, recorder):
    recorder.response = httpx.Response(503, json={"message": "Database is busy"})
    with pytest.raises(ToolError, match="503.*Database is busy"):
        await call(server, "maintainerr_app_get_app_status")


async def test_non_json_error(server, recorder):
    recorder.response = httpx.Response(502, text="<html>Bad Gateway</html>")
    with pytest.raises(ToolError, match="502"):
        await call(server, "maintainerr_app_get_app_status")


def test_main_requires_url(monkeypatch):
    monkeypatch.delenv("MAINTAINERR_URL", raising=False)
    with pytest.raises(SystemExit):
        maintainerr_mcp.main()


# --- full-surface smoke coverage ---------------------------------------------
# Only a subset of the 226 operations has exact request-shape assertions above.
# This exercises every endpoint function's URL-templating/body-marshaling path
# with type-appropriate dummy arguments, so all grouped operations are covered.

ALL_ENDPOINT_NAMES = sorted(
    name
    for name in dir(maintainerr_mcp)
    if name.startswith("maintainerr_")
    and inspect.iscoroutinefunction(getattr(maintainerr_mcp, name))
)


def _sample_value(param: inspect.Parameter):
    if param.name == "file_b64":
        return base64.b64encode(b"x").decode("ascii")
    ann = str(param.annotation)
    if "dict" in ann:
        return {}
    if "list" in ann:
        return []
    if "bool" in ann:
        return True
    if "int" in ann:
        return 1
    if "float" in ann:
        return 1
    return "x"


@pytest.mark.parametrize("name", ALL_ENDPOINT_NAMES)
async def test_every_endpoint_is_callable(server, recorder, name):
    fn = getattr(maintainerr_mcp, name)
    kwargs = {
        p.name: _sample_value(p)
        for p in inspect.signature(fn).parameters.values()
        if p.default is inspect.Parameter.empty
    }
    await call(server, name, **kwargs)
    assert recorder.method in ("GET", "POST", "PUT", "DELETE", "PATCH")
    assert recorder.url.path.startswith("/")


# --- portmanteau grouping safety net ------------------------------------------

def test_all_maintainerr_grouped():
    """Every endpoint function must land in exactly one portmanteau group."""
    grouped_names = [n for names in maintainerr_mcp._GROUPS.values() for n in names]
    assert sorted(grouped_names) == sorted(ALL_ENDPOINT_NAMES)
    assert len(grouped_names) == len(set(grouped_names))


async def test_group_tools_are_the_only_registered_tools(server):
    async with Client(server) as client:
        tools = await client.list_tools()
    assert {tool.name for tool in tools} == set(maintainerr_mcp._GROUPS)


async def test_unknown_operation_rejected_by_schema(server):
    # The Literal[...] enum on `operation` means an invalid value never reaches
    # _register_group's dispatch body - pydantic rejects it first.
    with pytest.raises(ToolError, match="validation error"):
        async with Client(server) as client:
            await client.call_tool("maintainerr_rules", {"operation": "not_real"})
