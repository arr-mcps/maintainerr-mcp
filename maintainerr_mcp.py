"""MCP tools for the Maintainerr REST API.

Full API coverage, exposed as 14 resource-scoped *portmanteau* tools instead
of one tool per endpoint. Each tool takes an `operation` enum plus an
`arguments` dict; see AGENTS.md for the rationale (a 200+-tool server blows
the MCP context budget on session start). `_GROUPS` near the bottom buckets
every endpoint function by resource and `_register_group` wraps each bucket
in one dispatching MCP tool; the functions themselves are not tools anymore.

Maintainerr runs behind Tailnet/reverse-proxy auth here. If a key is set it
is sent as `X-Api-Key`, matching Maintainerr's own internal API client.
Request bodies stay plain JSON dictionaries so this server follows the
running version's DTOs without duplicating validation.
"""

import base64
import inspect
import json
import os
import sys
from typing import Any, Literal
from urllib.parse import quote

import httpx
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.tools import Tool
from mcp.types import ToolAnnotations

JSONObj = dict[str, Any]
JSONVal = JSONObj | list[Any]
ReturnVal = JSONVal | str | int | float | bool | None
READONLY = ToolAnnotations(readOnlyHint=True)

mcp = FastMCP("maintainerr-mcp")
_client: httpx.AsyncClient | None = None


def build_client(
    base_url: str,
    api_key: str | None,
    transport: httpx.BaseTransport | None = None,
) -> httpx.AsyncClient:
    headers = {"X-Api-Key": api_key} if api_key else {}
    return httpx.AsyncClient(
        base_url=f"{base_url.rstrip('/')}/api", headers=headers, transport=transport
    )


def _path(value: Any) -> str:
    return quote(str(value), safe="")


def _params(**values: Any) -> dict[str, Any]:
    return {key: value for key, value in values.items() if value is not None}


def _decode_response(response: httpx.Response) -> ReturnVal:
    """Parse a successful response as JSON, a JSON scalar, or raw text."""
    if not response.content:
        return {}
    content_type = response.headers.get("content-type", "")
    if "json" in content_type:
        return response.json()
    text = response.text
    try:
        return json.loads(text)
    except ValueError:
        return text


async def _req(
    method: str,
    path: str,
    json: Any = None,
    params: dict[str, Any] | None = None,
) -> ReturnVal:
    assert _client is not None, "client not configured"
    response = await _client.request(method, path, json=json, params=params)
    if response.status_code >= 400:
        try:
            body = response.json()
            message = body.get("message", body) if isinstance(body, dict) else body
        except ValueError:
            message = response.text
        raise ToolError(f"Maintainerr API {response.status_code}: {message}")
    return _decode_response(response)


async def _req_b64(method: str, path: str) -> str:
    """Fetch a binary endpoint (poster/font/image/database) as base64."""
    assert _client is not None, "client not configured"
    response = await _client.request(method, path)
    if response.status_code >= 400:
        raise ToolError(f"Maintainerr API {response.status_code}: {response.text}")
    return base64.b64encode(response.content).decode("ascii")


async def _upload(path: str, file_b64: str) -> ReturnVal:
    """Upload a file to a multipart endpoint (form field name `file`)."""
    assert _client is not None, "client not configured"
    data = base64.b64decode(file_b64)
    response = await _client.post(path, files={"file": ("upload.bin", data)})
    if response.status_code >= 400:
        try:
            body = response.json()
            message = body.get("message", body) if isinstance(body, dict) else body
        except ValueError:
            message = response.text
        raise ToolError(f"Maintainerr API {response.status_code}: {message}")
    return _decode_response(response)


# system  ----------------------------------------------------------------------

async def maintainerr_app_get_app_status() -> ReturnVal:
    """Get App Status (GET /api/app/status)."""
    return await _req("GET", "/app/status")


async def maintainerr_app_get_app_timezone() -> ReturnVal:
    """Get App Timezone (GET /api/app/timezone)."""
    return await _req("GET", "/app/timezone")


async def maintainerr_app_get_git_hub_releases() -> ReturnVal:
    """Get Git Hub Releases (GET /api/app/releases)."""
    return await _req("GET", "/app/releases")


async def maintainerr_health_live() -> ReturnVal:
    """Live (GET /api/health/live)."""
    return await _req("GET", "/health/live")


async def maintainerr_health_ready() -> ReturnVal:
    """Ready (GET /api/health/ready)."""
    return await _req("GET", "/health/ready")


async def maintainerr_health_health() -> ReturnVal:
    """Health (GET /api/health)."""
    return await _req("GET", "/health")


# logs  ------------------------------------------------------------------------

async def maintainerr_log_stream() -> ReturnVal:
    """Stream (GET /api/logs/stream)."""
    return await _req("GET", "/logs/stream")


async def maintainerr_log_get_files() -> ReturnVal:
    """Get Files (GET /api/logs/files)."""
    return await _req("GET", "/logs/files")


async def maintainerr_log_get_file(file: str) -> ReturnVal:
    """Get File (GET /api/logs/files/{file})."""
    return await _req("GET", f"/logs/files/{_path(file)}")


async def maintainerr_log_get_log_settings() -> ReturnVal:
    """Get Log Settings (GET /api/logs/settings)."""
    return await _req("GET", "/logs/settings")


async def maintainerr_log_set_log_settings(payload: dict) -> ReturnVal:
    """Set Log Settings (POST /api/logs/settings)."""
    return await _req("POST", "/logs/settings", json=payload)


async def maintainerr_log_log_client_error(payload: dict) -> ReturnVal:
    """Log Client Error (POST /api/logs/client-error)."""
    return await _req("POST", "/logs/client-error", json=payload)


# settings  --------------------------------------------------------------------

async def maintainerr_setting_get_settings() -> ReturnVal:
    """Get Settings (GET /api/settings)."""
    return await _req("GET", "/settings")


async def maintainerr_setting_update_settings(payload: dict) -> ReturnVal:
    """Update Settings (POST /api/settings)."""
    return await _req("POST", "/settings", json=payload)


async def maintainerr_setting_patch_settings(payload: dict) -> ReturnVal:
    """Patch Settings (PATCH /api/settings)."""
    return await _req("PATCH", "/settings", json=payload)


# servarr  ---------------------------------------------------------------------

async def maintainerr_setting_get_radarr_settings() -> ReturnVal:
    """Get Radarr Settings (GET /api/settings/radarr)."""
    return await _req("GET", "/settings/radarr")


async def maintainerr_setting_add_radarr_setting(payload: dict) -> ReturnVal:
    """Add Radarr Setting (POST /api/settings/radarr)."""
    return await _req("POST", "/settings/radarr", json=payload)


async def maintainerr_setting_get_sonarr_settings() -> ReturnVal:
    """Get Sonarr Settings (GET /api/settings/sonarr)."""
    return await _req("GET", "/settings/sonarr")


async def maintainerr_setting_add_sonarr_setting(payload: dict) -> ReturnVal:
    """Add Sonarr Setting (POST /api/settings/sonarr)."""
    return await _req("POST", "/settings/sonarr", json=payload)


async def maintainerr_setting_get_sportarr_settings() -> ReturnVal:
    """Get Sportarr Settings (GET /api/settings/sportarr)."""
    return await _req("GET", "/settings/sportarr")


async def maintainerr_setting_add_sportarr_setting(payload: dict) -> ReturnVal:
    """Add Sportarr Setting (POST /api/settings/sportarr)."""
    return await _req("POST", "/settings/sportarr", json=payload)


# system  ----------------------------------------------------------------------

async def maintainerr_setting_get_version() -> ReturnVal:
    """Get Version (GET /api/settings/version)."""
    return await _req("GET", "/settings/version")


# settings  --------------------------------------------------------------------

async def maintainerr_setting_download_database() -> ReturnVal:
    """Download Database (GET /api/settings/database/download). Returns base64-encoded bytes."""
    return await _req_b64("GET", "/settings/database/download")


async def maintainerr_setting_generate_api_key() -> ReturnVal:
    """Generate Api Key (GET /api/settings/api/generate)."""
    return await _req("GET", "/settings/api/generate")


# integrations  ----------------------------------------------------------------

async def maintainerr_setting_delete_plex_api_auth() -> ReturnVal:
    """Delete Plex Api Auth (DELETE /api/settings/plex/auth)."""
    return await _req("DELETE", "/settings/plex/auth")


async def maintainerr_setting_update_auth_token(payload: dict) -> ReturnVal:
    """Update Auth Token (POST /api/settings/plex/token)."""
    return await _req("POST", "/settings/plex/token", json=payload)


# settings  --------------------------------------------------------------------

async def maintainerr_setting_test_setup() -> ReturnVal:
    """Test Setup (GET /api/settings/test/setup)."""
    return await _req("GET", "/settings/test/setup")


# servarr  ---------------------------------------------------------------------

async def maintainerr_setting_test_radarr(payload: dict) -> ReturnVal:
    """Test Radarr (POST /api/settings/test/radarr)."""
    return await _req("POST", "/settings/test/radarr", json=payload)


async def maintainerr_setting_update_radarr_setting(id: int, payload: dict) -> ReturnVal:
    """Update Radarr Setting (PUT /api/settings/radarr/{id})."""
    return await _req("PUT", f"/settings/radarr/{_path(id)}", json=payload)


async def maintainerr_setting_delete_radarr_setting(id: int) -> ReturnVal:
    """Delete Radarr Setting (DELETE /api/settings/radarr/{id})."""
    return await _req("DELETE", f"/settings/radarr/{_path(id)}")


async def maintainerr_setting_test_sonarr(payload: dict) -> ReturnVal:
    """Test Sonarr (POST /api/settings/test/sonarr)."""
    return await _req("POST", "/settings/test/sonarr", json=payload)


async def maintainerr_setting_update_sonarr_setting(id: int, payload: dict) -> ReturnVal:
    """Update Sonarr Setting (PUT /api/settings/sonarr/{id})."""
    return await _req("PUT", f"/settings/sonarr/{_path(id)}", json=payload)


async def maintainerr_setting_delete_sonarr_setting(id: int) -> ReturnVal:
    """Delete Sonarr Setting (DELETE /api/settings/sonarr/{id})."""
    return await _req("DELETE", f"/settings/sonarr/{_path(id)}")


async def maintainerr_setting_test_sportarr(payload: dict) -> ReturnVal:
    """Test Sportarr (POST /api/settings/test/sportarr)."""
    return await _req("POST", "/settings/test/sportarr", json=payload)


async def maintainerr_setting_update_sportarr_setting(id: int, payload: dict) -> ReturnVal:
    """Update Sportarr Setting (PUT /api/settings/sportarr/{id})."""
    return await _req("PUT", f"/settings/sportarr/{_path(id)}", json=payload)


async def maintainerr_setting_delete_sportarr_setting(id: int) -> ReturnVal:
    """Delete Sportarr Setting (DELETE /api/settings/sportarr/{id})."""
    return await _req("DELETE", f"/settings/sportarr/{_path(id)}")


# integrations  ----------------------------------------------------------------

async def maintainerr_setting_get_tautulli_setting() -> ReturnVal:
    """Get Tautulli Setting (GET /api/settings/tautulli)."""
    return await _req("GET", "/settings/tautulli")


async def maintainerr_setting_update_tautlli_setting(payload: dict) -> ReturnVal:
    """Update Tautlli Setting (POST /api/settings/tautulli)."""
    return await _req("POST", "/settings/tautulli", json=payload)


async def maintainerr_setting_remove_tautlli_setting() -> ReturnVal:
    """Remove Tautlli Setting (DELETE /api/settings/tautulli)."""
    return await _req("DELETE", "/settings/tautulli")


async def maintainerr_setting_test_tautulli(payload: dict) -> ReturnVal:
    """Test Tautulli (POST /api/settings/test/tautulli)."""
    return await _req("POST", "/settings/test/tautulli", json=payload)


async def maintainerr_setting_get_streamystats_setting() -> ReturnVal:
    """Get Streamystats Setting (GET /api/settings/streamystats)."""
    return await _req("GET", "/settings/streamystats")


async def maintainerr_setting_update_streamystats_setting(payload: dict) -> ReturnVal:
    """Update Streamystats Setting (POST /api/settings/streamystats)."""
    return await _req("POST", "/settings/streamystats", json=payload)


async def maintainerr_setting_remove_streamystats_setting() -> ReturnVal:
    """Remove Streamystats Setting (DELETE /api/settings/streamystats)."""
    return await _req("DELETE", "/settings/streamystats")


async def maintainerr_setting_test_streamystats(payload: dict) -> ReturnVal:
    """Test Streamystats (POST /api/settings/test/streamystats)."""
    return await _req("POST", "/settings/test/streamystats", json=payload)


async def maintainerr_setting_get_tracearr_setting() -> ReturnVal:
    """Get Tracearr Setting (GET /api/settings/tracearr)."""
    return await _req("GET", "/settings/tracearr")


async def maintainerr_setting_update_tracearr_setting(payload: dict) -> ReturnVal:
    """Update Tracearr Setting (POST /api/settings/tracearr)."""
    return await _req("POST", "/settings/tracearr", json=payload)


async def maintainerr_setting_remove_tracearr_setting() -> ReturnVal:
    """Remove Tracearr Setting (DELETE /api/settings/tracearr)."""
    return await _req("DELETE", "/settings/tracearr")


async def maintainerr_setting_get_tracearr_servers(payload: dict) -> ReturnVal:
    """Get Tracearr Servers (POST /api/settings/tracearr/servers)."""
    return await _req("POST", "/settings/tracearr/servers", json=payload)


async def maintainerr_setting_test_tracearr(payload: dict) -> ReturnVal:
    """Test Tracearr (POST /api/settings/test/tracearr)."""
    return await _req("POST", "/settings/test/tracearr", json=payload)


# servarr  ---------------------------------------------------------------------

async def maintainerr_setting_get_download_client_setting() -> ReturnVal:
    """Get Download Client Setting (GET /api/settings/download-client)."""
    return await _req("GET", "/settings/download-client")


async def maintainerr_setting_update_download_client_setting(payload: dict) -> ReturnVal:
    """Update Download Client Setting (POST /api/settings/download-client)."""
    return await _req("POST", "/settings/download-client", json=payload)


async def maintainerr_setting_remove_download_client_setting() -> ReturnVal:
    """Remove Download Client Setting (DELETE /api/settings/download-client)."""
    return await _req("DELETE", "/settings/download-client")


async def maintainerr_setting_test_download_client(payload: dict) -> ReturnVal:
    """Test Download Client (POST /api/settings/test/download-client)."""
    return await _req("POST", "/settings/test/download-client", json=payload)


# integrations  ----------------------------------------------------------------

async def maintainerr_setting_get_tmdb_setting() -> ReturnVal:
    """Get Tmdb Setting (GET /api/settings/tmdb)."""
    return await _req("GET", "/settings/tmdb")


async def maintainerr_setting_update_tmdb_setting(payload: dict) -> ReturnVal:
    """Update Tmdb Setting (POST /api/settings/tmdb)."""
    return await _req("POST", "/settings/tmdb", json=payload)


async def maintainerr_setting_remove_tmdb_setting() -> ReturnVal:
    """Remove Tmdb Setting (DELETE /api/settings/tmdb)."""
    return await _req("DELETE", "/settings/tmdb")


async def maintainerr_setting_test_tmdb(payload: dict) -> ReturnVal:
    """Test Tmdb (POST /api/settings/test/tmdb)."""
    return await _req("POST", "/settings/test/tmdb", json=payload)


async def maintainerr_setting_get_tvdb_setting() -> ReturnVal:
    """Get Tvdb Setting (GET /api/settings/tvdb)."""
    return await _req("GET", "/settings/tvdb")


async def maintainerr_setting_update_tvdb_setting(payload: dict) -> ReturnVal:
    """Update Tvdb Setting (POST /api/settings/tvdb)."""
    return await _req("POST", "/settings/tvdb", json=payload)


async def maintainerr_setting_remove_tvdb_setting() -> ReturnVal:
    """Remove Tvdb Setting (DELETE /api/settings/tvdb)."""
    return await _req("DELETE", "/settings/tvdb")


async def maintainerr_setting_test_tvdb(payload: dict) -> ReturnVal:
    """Test Tvdb (POST /api/settings/test/tvdb)."""
    return await _req("POST", "/settings/test/tvdb", json=payload)


# settings  --------------------------------------------------------------------

async def maintainerr_setting_get_metadata_provider_preference() -> ReturnVal:
    """Get Metadata Provider Preference (GET /api/settings/metadata-provider)."""
    return await _req("GET", "/settings/metadata-provider")


async def maintainerr_setting_update_metadata_provider_preference(payload: dict) -> ReturnVal:
    """Update Metadata Provider Preference (POST /api/settings/metadata-provider)."""
    return await _req("POST", "/settings/metadata-provider", json=payload)


async def maintainerr_setting_preview_telemetry() -> ReturnVal:
    """Preview Telemetry (GET /api/settings/telemetry/preview)."""
    return await _req("GET", "/settings/telemetry/preview")


async def maintainerr_setting_telemetry_status() -> ReturnVal:
    """Telemetry Status (GET /api/settings/telemetry/status)."""
    return await _req("GET", "/settings/telemetry/status")


async def maintainerr_setting_update_telemetry_setting(payload: dict) -> ReturnVal:
    """Update Telemetry Setting (POST /api/settings/telemetry)."""
    return await _req("POST", "/settings/telemetry", json=payload)


async def maintainerr_setting_refresh_metadata_cache(provider: str) -> ReturnVal:
    """Refresh Metadata Cache (POST /api/settings/metadata/refresh/{provider})."""
    return await _req("POST", f"/settings/metadata/refresh/{_path(provider)}")


# integrations  ----------------------------------------------------------------

async def maintainerr_setting_get_seerr_setting() -> ReturnVal:
    """Get Seerr Setting (GET /api/settings/seerr)."""
    return await _req("GET", "/settings/seerr")


async def maintainerr_setting_update_seerr_setting(payload: dict) -> ReturnVal:
    """Update Seerr Setting (POST /api/settings/seerr)."""
    return await _req("POST", "/settings/seerr", json=payload)


async def maintainerr_setting_remove_seerr_setting() -> ReturnVal:
    """Remove Seerr Setting (DELETE /api/settings/seerr)."""
    return await _req("DELETE", "/settings/seerr")


async def maintainerr_setting_test_seerr(payload: dict) -> ReturnVal:
    """Test Seerr (POST /api/settings/test/seerr)."""
    return await _req("POST", "/settings/test/seerr", json=payload)


async def maintainerr_setting_get_ombi_setting() -> ReturnVal:
    """Get Ombi Setting (GET /api/settings/ombi)."""
    return await _req("GET", "/settings/ombi")


async def maintainerr_setting_update_ombi_setting(payload: dict) -> ReturnVal:
    """Update Ombi Setting (POST /api/settings/ombi)."""
    return await _req("POST", "/settings/ombi", json=payload)


async def maintainerr_setting_remove_ombi_setting() -> ReturnVal:
    """Remove Ombi Setting (DELETE /api/settings/ombi)."""
    return await _req("DELETE", "/settings/ombi")


async def maintainerr_setting_test_ombi(payload: dict) -> ReturnVal:
    """Test Ombi (POST /api/settings/test/ombi)."""
    return await _req("POST", "/settings/test/ombi", json=payload)


async def maintainerr_setting_get_jellyfin_setting() -> ReturnVal:
    """Get Jellyfin Setting (GET /api/settings/jellyfin)."""
    return await _req("GET", "/settings/jellyfin")


async def maintainerr_setting_save_jellyfin_settings(payload: dict) -> ReturnVal:
    """Save Jellyfin Settings (POST /api/settings/jellyfin)."""
    return await _req("POST", "/settings/jellyfin", json=payload)


async def maintainerr_setting_remove_jellyfin_settings() -> ReturnVal:
    """Remove Jellyfin Settings (DELETE /api/settings/jellyfin)."""
    return await _req("DELETE", "/settings/jellyfin")


async def maintainerr_setting_test_jellyfin(payload: dict) -> ReturnVal:
    """Test Jellyfin (POST /api/settings/jellyfin/test)."""
    return await _req("POST", "/settings/jellyfin/test", json=payload)


async def maintainerr_setting_get_emby_setting() -> ReturnVal:
    """Get Emby Setting (GET /api/settings/emby)."""
    return await _req("GET", "/settings/emby")


async def maintainerr_setting_save_emby_settings(payload: dict) -> ReturnVal:
    """Save Emby Settings (POST /api/settings/emby)."""
    return await _req("POST", "/settings/emby", json=payload)


async def maintainerr_setting_remove_emby_settings() -> ReturnVal:
    """Remove Emby Settings (DELETE /api/settings/emby)."""
    return await _req("DELETE", "/settings/emby")


async def maintainerr_setting_test_emby(payload: dict) -> ReturnVal:
    """Test Emby (POST /api/settings/emby/test)."""
    return await _req("POST", "/settings/emby/test", json=payload)


async def maintainerr_setting_login_emby(payload: dict) -> ReturnVal:
    """Login Emby (POST /api/settings/emby/login)."""
    return await _req("POST", "/settings/emby/login", json=payload)


async def maintainerr_setting_test_plex() -> ReturnVal:
    """Test Plex (GET /api/settings/test/plex)."""
    return await _req("GET", "/settings/test/plex")


async def maintainerr_setting_test_plex_auth() -> ReturnVal:
    """Test Plex Auth (GET /api/settings/test/plex/auth)."""
    return await _req("GET", "/settings/test/plex/auth")


async def maintainerr_setting_get_plex_servers() -> ReturnVal:
    """Get Plex Servers (GET /api/settings/plex/devices/servers)."""
    return await _req("GET", "/settings/plex/devices/servers")


# settings  --------------------------------------------------------------------

async def maintainerr_setting_validate_single_cron(payload: dict) -> ReturnVal:
    """Validate Single Cron (POST /api/settings/cron/validate)."""
    return await _req("POST", "/settings/cron/validate", json=payload)


async def maintainerr_setting_preview_media_server_switch(target_server_type: str) -> ReturnVal:
    """Preview Media Server Switch (GET /api/settings/media-server/switch/preview/{targetServerType})."""
    return await _req("GET", f"/settings/media-server/switch/preview/{_path(target_server_type)}")


async def maintainerr_setting_switch_media_server(payload: dict) -> ReturnVal:
    """Switch Media Server (POST /api/settings/media-server/switch)."""
    return await _req("POST", "/settings/media-server/switch", json=payload)


# media_server  ----------------------------------------------------------------

async def maintainerr_media_server_get_status() -> ReturnVal:
    """Get Status (GET /api/media-server)."""
    return await _req("GET", "/media-server")


async def maintainerr_media_server_get_server_type() -> ReturnVal:
    """Get Server Type (GET /api/media-server/type)."""
    return await _req("GET", "/media-server/type")


async def maintainerr_media_server_get_libraries() -> ReturnVal:
    """Get Libraries (GET /api/media-server/libraries)."""
    return await _req("GET", "/media-server/libraries")


async def maintainerr_media_server_get_overview_bootstrap(limit: int = None, sort: str = None, sort_order: str = None) -> ReturnVal:
    """Get Overview Bootstrap (GET /api/media-server/overview/bootstrap)."""
    return await _req("GET", "/media-server/overview/bootstrap", params=_params(limit=limit, sort=sort, sortOrder=sort_order))


async def maintainerr_media_server_get_library_content(id: str, page: int = None, limit: int = None, type: str = None, sort: str = None, sort_order: str = None) -> ReturnVal:
    """Get Library Content (GET /api/media-server/library/{id}/content)."""
    return await _req("GET", f"/media-server/library/{_path(id)}/content", params=_params(page=page, limit=limit, type=type, sort=sort, sortOrder=sort_order))


async def maintainerr_media_server_search_library_content(id: str, query: str, type: str = None) -> ReturnVal:
    """Search Library Content (GET /api/media-server/library/{id}/content/search/{query})."""
    return await _req("GET", f"/media-server/library/{_path(id)}/content/search/{_path(query)}", params=_params(type=type))


async def maintainerr_media_server_get_recently_added(id: str, limit: int = None) -> ReturnVal:
    """Get Recently Added (GET /api/media-server/library/{id}/recent)."""
    return await _req("GET", f"/media-server/library/{_path(id)}/recent", params=_params(limit=limit))


async def maintainerr_media_server_get_users() -> ReturnVal:
    """Get Users (GET /api/media-server/users)."""
    return await _req("GET", "/media-server/users")


async def maintainerr_media_server_get_user(id: str) -> ReturnVal:
    """Get User (GET /api/media-server/user/{id})."""
    return await _req("GET", f"/media-server/user/{_path(id)}")


async def maintainerr_media_server_get_metadata(id: str) -> ReturnVal:
    """Get Metadata (GET /api/media-server/meta/{id})."""
    return await _req("GET", f"/media-server/meta/{_path(id)}")


async def maintainerr_media_server_get_maintainerr_status_details(id: str) -> ReturnVal:
    """Get Maintainerr Status Details (GET /api/media-server/meta/{id}/maintainerr-status)."""
    return await _req("GET", f"/media-server/meta/{_path(id)}/maintainerr-status")


async def maintainerr_media_server_get_children_metadata(id: str) -> ReturnVal:
    """Get Children Metadata (GET /api/media-server/meta/{id}/children)."""
    return await _req("GET", f"/media-server/meta/{_path(id)}/children")


async def maintainerr_media_server_get_watch_history(id: str) -> ReturnVal:
    """Get Watch History (GET /api/media-server/meta/{id}/seen)."""
    return await _req("GET", f"/media-server/meta/{_path(id)}/seen")


async def maintainerr_media_server_search_content(query: str) -> ReturnVal:
    """Search Content (GET /api/media-server/search/{query})."""
    return await _req("GET", f"/media-server/search/{_path(query)}")


async def maintainerr_media_server_get_collections(id: str) -> ReturnVal:
    """Get Collections (GET /api/media-server/library/{id}/collections)."""
    return await _req("GET", f"/media-server/library/{_path(id)}/collections")


async def maintainerr_media_server_get_collection(id: str) -> ReturnVal:
    """Get Collection (GET /api/media-server/collection/{id})."""
    return await _req("GET", f"/media-server/collection/{_path(id)}")


async def maintainerr_media_server_delete_collection(id: str) -> ReturnVal:
    """Delete Collection (DELETE /api/media-server/collection/{id})."""
    return await _req("DELETE", f"/media-server/collection/{_path(id)}")


async def maintainerr_media_server_get_collection_children(id: str) -> ReturnVal:
    """Get Collection Children (GET /api/media-server/collection/{id}/children)."""
    return await _req("GET", f"/media-server/collection/{_path(id)}/children")


async def maintainerr_media_server_create_collection(payload: dict) -> ReturnVal:
    """Create Collection (POST /api/media-server/collection)."""
    return await _req("POST", "/media-server/collection", json=payload)


async def maintainerr_media_server_update_collection(payload: dict) -> ReturnVal:
    """Update Collection (PUT /api/media-server/collection)."""
    return await _req("PUT", "/media-server/collection", json=payload)


async def maintainerr_media_server_add_to_collection(collection_id: str, item_id: str) -> ReturnVal:
    """Add To Collection (PUT /api/media-server/collection/{collectionId}/item/{itemId})."""
    return await _req("PUT", f"/media-server/collection/{_path(collection_id)}/item/{_path(item_id)}")


async def maintainerr_media_server_remove_from_collection(collection_id: str, item_id: str) -> ReturnVal:
    """Remove From Collection (DELETE /api/media-server/collection/{collectionId}/item/{itemId})."""
    return await _req("DELETE", f"/media-server/collection/{_path(collection_id)}/item/{_path(item_id)}")


async def maintainerr_media_server_update_collection_visibility(payload: dict) -> ReturnVal:
    """Update Collection Visibility (PUT /api/media-server/collection/visibility)."""
    return await _req("PUT", "/media-server/collection/visibility", json=payload)


# servarr  ---------------------------------------------------------------------

async def maintainerr_servarr_get_sonarr_diskspace(id: int) -> ReturnVal:
    """Get Sonarr Diskspace (GET /api/servarr/sonarr/{id}/diskspace)."""
    return await _req("GET", f"/servarr/sonarr/{_path(id)}/diskspace")


async def maintainerr_servarr_get_radarr_diskspace(id: int) -> ReturnVal:
    """Get Radarr Diskspace (GET /api/servarr/radarr/{id}/diskspace)."""
    return await _req("GET", f"/servarr/radarr/{_path(id)}/diskspace")


async def maintainerr_servarr_get_radarr_profiles(id: int) -> ReturnVal:
    """Get Radarr Profiles (GET /api/servarr/radarr/{id}/profiles)."""
    return await _req("GET", f"/servarr/radarr/{_path(id)}/profiles")


async def maintainerr_servarr_get_sonarr_profiles(id: int) -> ReturnVal:
    """Get Sonarr Profiles (GET /api/servarr/sonarr/{id}/profiles)."""
    return await _req("GET", f"/servarr/sonarr/{_path(id)}/profiles")


async def maintainerr_servarr_get_sportarr_profiles(id: int) -> ReturnVal:
    """Get Sportarr Profiles (GET /api/servarr/sportarr/{id}/profiles)."""
    return await _req("GET", f"/servarr/sportarr/{_path(id)}/profiles")


# api_proxy  -------------------------------------------------------------------

async def maintainerr_seerr_get_movie(id: str) -> ReturnVal:
    """Get Movie (GET /api/seerr/movie/{id})."""
    return await _req("GET", f"/seerr/movie/{_path(id)}")


async def maintainerr_seerr_get_requested_by_usernames(tmdb_id: int, type: str, season: int = None) -> ReturnVal:
    """Get Requested By Usernames (GET /api/seerr/requests/{tmdbId}/users)."""
    return await _req("GET", f"/seerr/requests/{_path(tmdb_id)}/users", params=_params(type=type, season=season))


async def maintainerr_seerr_get_show(id: str) -> ReturnVal:
    """Get Show (GET /api/seerr/show/{id})."""
    return await _req("GET", f"/seerr/show/{_path(id)}")


async def maintainerr_seerr_delete_request(request_id: str) -> ReturnVal:
    """Delete Request (DELETE /api/seerr/request/{requestId})."""
    return await _req("DELETE", f"/seerr/request/{_path(request_id)}")


async def maintainerr_seerr_delete_media(media_id: str) -> ReturnVal:
    """Delete Media (DELETE /api/seerr/media/{mediaId})."""
    return await _req("DELETE", f"/seerr/media/{_path(media_id)}")


async def maintainerr_seerr_remove_media_by_tmdb_id(media_id: str) -> ReturnVal:
    """Remove Media By Tmdb Id (DELETE /api/seerr/media/tmdb/{mediaId})."""
    return await _req("DELETE", f"/seerr/media/tmdb/{_path(media_id)}")


async def maintainerr_ombi_get_requested_by_usernames(tmdb_id: int, type: str, season: int = None, episode: int = None) -> ReturnVal:
    """Get Requested By Usernames (GET /api/ombi/requests/{tmdbId}/users)."""
    return await _req("GET", f"/ombi/requests/{_path(tmdb_id)}/users", params=_params(type=type, season=season, episode=episode))


async def maintainerr_tautulli_get_item_stats(item_id: str) -> ReturnVal:
    """Get Item Stats (GET /api/tautulli/items/{itemId})."""
    return await _req("GET", f"/tautulli/items/{_path(item_id)}")


async def maintainerr_streamystats_get_info() -> ReturnVal:
    """Get Info (GET /api/streamystats/info)."""
    return await _req("GET", "/streamystats/info")


async def maintainerr_streamystats_get_item_details(item_id: str) -> ReturnVal:
    """Get Item Details (GET /api/streamystats/items/{itemId})."""
    return await _req("GET", f"/streamystats/items/{_path(item_id)}")


async def maintainerr_tracearr_get_item_stats(item_id: str) -> ReturnVal:
    """Get Item Stats (GET /api/tracearr/items/{itemId})."""
    return await _req("GET", f"/tracearr/items/{_path(item_id)}")


# tasks  -----------------------------------------------------------------------

async def maintainerr_task_get_task_status(id: str) -> ReturnVal:
    """Get Task Status (GET /api/tasks/{id}/status)."""
    return await _req("GET", f"/tasks/{_path(id)}/status")


# metadata  --------------------------------------------------------------------

async def maintainerr_metadata_get_backdrop_image(type: str, query: dict | None = None) -> ReturnVal:
    """Get Backdrop Image (GET /api/metadata/backdrop/{type})."""
    return await _req("GET", f"/metadata/backdrop/{_path(type)}", params=_params(**(query or {})))


async def maintainerr_metadata_get_overview(type: str, query: dict | None = None) -> ReturnVal:
    """Get Overview (GET /api/metadata/overview/{type})."""
    return await _req("GET", f"/metadata/overview/{_path(type)}", params=_params(**(query or {})))


async def maintainerr_metadata_get_image(type: str, query: dict | None = None) -> ReturnVal:
    """Get Image (GET /api/metadata/image/{type})."""
    return await _req("GET", f"/metadata/image/{_path(type)}", params=_params(**(query or {})))


# rules  -----------------------------------------------------------------------

async def maintainerr_rule_get_rule_constants() -> ReturnVal:
    """Get Rule Constants (GET /api/rules/constants)."""
    return await _req("GET", "/rules/constants")


async def maintainerr_rule_get_rule_usernames() -> ReturnVal:
    """Get Rule Usernames (GET /api/rules/users)."""
    return await _req("GET", "/rules/users")


async def maintainerr_rule_get_community_rules() -> ReturnVal:
    """Get Community Rules (GET /api/rules/community)."""
    return await _req("GET", "/rules/community")


async def maintainerr_rule_update_community_rules(payload: dict) -> ReturnVal:
    """Update Community Rules (POST /api/rules/community)."""
    return await _req("POST", "/rules/community", json=payload)


async def maintainerr_rule_get_community_rule_count() -> ReturnVal:
    """Get Community Rule Count (GET /api/rules/community/count)."""
    return await _req("GET", "/rules/community/count")


async def maintainerr_rule_get_community_rule_karma_history() -> ReturnVal:
    """Get Community Rule Karma History (GET /api/rules/community/karma/history)."""
    return await _req("GET", "/rules/community/karma/history")


async def maintainerr_rule_get_exclusion(rulegroup_id: int = None, media_server_id: str = None) -> ReturnVal:
    """Get Exclusion (GET /api/rules/exclusion)."""
    return await _req("GET", "/rules/exclusion", params=_params(rulegroupId=rulegroup_id, mediaServerId=media_server_id))


async def maintainerr_rule_set_exclusion(payload: dict) -> ReturnVal:
    """Set Exclusion (POST /api/rules/exclusion)."""
    return await _req("POST", "/rules/exclusion", json=payload)


async def maintainerr_rule_get_rule_group_count() -> ReturnVal:
    """Get Rule Group Count (GET /api/rules/count)."""
    return await _req("GET", "/rules/count")


async def maintainerr_rule_get_rules(id: int) -> ReturnVal:
    """Get Rules (GET /api/rules/{id}/rules)."""
    return await _req("GET", f"/rules/{_path(id)}/rules")


async def maintainerr_rule_get_rule_group_by_collection_id(id: int) -> ReturnVal:
    """Get Rule Group By Collection Id (GET /api/rules/collection/{id})."""
    return await _req("GET", f"/rules/collection/{_path(id)}")


async def maintainerr_rule_get_rule_groups(active_only: str = None, library_id: str = None, type_id: int = None) -> ReturnVal:
    """Get Rule Groups (GET /api/rules)."""
    return await _req("GET", "/rules", params=_params(activeOnly=active_only, libraryId=library_id, typeId=type_id))


async def maintainerr_rule_set_rules(payload: dict) -> ReturnVal:
    """Set Rules (POST /api/rules)."""
    return await _req("POST", "/rules", json=payload)


async def maintainerr_rule_update_rule(payload: dict) -> ReturnVal:
    """Update Rule (PUT /api/rules)."""
    return await _req("PUT", "/rules", json=payload)


async def maintainerr_rule_get_rule_group(id: int) -> ReturnVal:
    """Get Rule Group (GET /api/rules/{id})."""
    return await _req("GET", f"/rules/{_path(id)}")


async def maintainerr_rule_delete_rule_group(id: int) -> ReturnVal:
    """Delete Rule Group (DELETE /api/rules/{id})."""
    return await _req("DELETE", f"/rules/{_path(id)}")


async def maintainerr_rule_execute_rules() -> ReturnVal:
    """Execute Rules (POST /api/rules/execute)."""
    return await _req("POST", "/rules/execute")


async def maintainerr_rule_execute_rule(id: int) -> ReturnVal:
    """Execute Rule (POST /api/rules/{id}/execute)."""
    return await _req("POST", f"/rules/{_path(id)}/execute")


async def maintainerr_rule_get_execution_status() -> ReturnVal:
    """Get Execution Status (GET /api/rules/execute/status)."""
    return await _req("GET", "/rules/execute/status")


async def maintainerr_rule_stop_executing_rules() -> ReturnVal:
    """Stop Executing Rules (POST /api/rules/execute/stop)."""
    return await _req("POST", "/rules/execute/stop")


async def maintainerr_rule_stop_executing_rule(id: int) -> ReturnVal:
    """Stop Executing Rule (POST /api/rules/{id}/execute/stop)."""
    return await _req("POST", f"/rules/{_path(id)}/execute/stop")


async def maintainerr_rule_set_bulk_exclusions(payload: dict) -> ReturnVal:
    """Set Bulk Exclusions (POST /api/rules/exclusions/bulk)."""
    return await _req("POST", "/rules/exclusions/bulk", json=payload)


async def maintainerr_rule_remove_exclusion(id: int) -> ReturnVal:
    """Remove Exclusion (DELETE /api/rules/exclusion/{id})."""
    return await _req("DELETE", f"/rules/exclusion/{_path(id)}")


async def maintainerr_rule_remove_all_exclusion(media_server_id: str) -> ReturnVal:
    """Remove All Exclusion (DELETE /api/rules/exclusions/{mediaServerId})."""
    return await _req("DELETE", f"/rules/exclusions/{_path(media_server_id)}")


async def maintainerr_rule_update_community_rule_karma(payload: dict) -> ReturnVal:
    """Update Community Rule Karma (POST /api/rules/community/karma)."""
    return await _req("POST", "/rules/community/karma", json=payload)


async def maintainerr_rule_yaml_encode(payload: dict) -> ReturnVal:
    """Yaml Encode (POST /api/rules/yaml/encode)."""
    return await _req("POST", "/rules/yaml/encode", json=payload)


async def maintainerr_rule_yaml_decode(payload: dict) -> ReturnVal:
    """Yaml Decode (POST /api/rules/yaml/decode)."""
    return await _req("POST", "/rules/yaml/decode", json=payload)


async def maintainerr_rule_test_rule_group(payload: dict) -> ReturnVal:
    """Test Rule Group (POST /api/rules/test)."""
    return await _req("POST", "/rules/test", json=payload)


async def maintainerr_rule_migrate_rules(payload: dict) -> ReturnVal:
    """Migrate Rules (POST /api/rules/migrate)."""
    return await _req("POST", "/rules/migrate", json=payload)


# collections  -----------------------------------------------------------------

async def maintainerr_collection_get_collections(library_id: str, type_id: str) -> ReturnVal:
    """Get Collections (GET /api/collections)."""
    return await _req("GET", "/collections", params=_params(libraryId=library_id, typeId=type_id))


async def maintainerr_collection_create_collection(payload: dict) -> ReturnVal:
    """Create Collection (POST /api/collections)."""
    return await _req("POST", "/collections", json=payload)


async def maintainerr_collection_update_collection(payload: dict) -> ReturnVal:
    """Update Collection (PUT /api/collections)."""
    return await _req("PUT", "/collections", json=payload)


async def maintainerr_collection_add_to_collection(payload: dict) -> ReturnVal:
    """Add To Collection (POST /api/collections/add)."""
    return await _req("POST", "/collections/add", json=payload)


async def maintainerr_collection_remove_from_collection(payload: dict) -> ReturnVal:
    """Remove From Collection (POST /api/collections/remove)."""
    return await _req("POST", "/collections/remove", json=payload)


async def maintainerr_collection_remove_collection(payload: dict) -> ReturnVal:
    """Remove Collection (POST /api/collections/removeCollection)."""
    return await _req("POST", "/collections/removeCollection", json=payload)


async def maintainerr_collection_handle_collection() -> ReturnVal:
    """Handle Collection (POST /api/collections/handle)."""
    return await _req("POST", "/collections/handle")


async def maintainerr_collection_update_schedule(payload: dict) -> ReturnVal:
    """Update Schedule (PUT /api/collections/schedule/update)."""
    return await _req("PUT", "/collections/schedule/update", json=payload)


async def maintainerr_collection_deactivate(id: int) -> ReturnVal:
    """Deactivate (GET /api/collections/deactivate/{id})."""
    return await _req("GET", f"/collections/deactivate/{_path(id)}")


async def maintainerr_collection_activate(id: int) -> ReturnVal:
    """Activate (GET /api/collections/activate/{id})."""
    return await _req("GET", f"/collections/activate/{_path(id)}")


async def maintainerr_collection_get_collections_for_overlay_data(library_id: str, type_id: str) -> ReturnVal:
    """Get Collections For Overlay Data (GET /api/collections/overlay-data)."""
    return await _req("GET", "/collections/overlay-data", params=_params(libraryId=library_id, typeId=type_id))


async def maintainerr_collection_get_collection(collection_id: int) -> ReturnVal:
    """Get Collection (GET /api/collections/collection/{id})."""
    return await _req("GET", f"/collections/collection/{_path(collection_id)}")


async def maintainerr_collection_manual_action_on_collection(payload: dict) -> ReturnVal:
    """Manual Action On Collection (POST /api/collections/media/add)."""
    return await _req("POST", "/collections/media/add", json=payload)


async def maintainerr_collection_bulk_media_collection_action(payload: dict) -> ReturnVal:
    """Bulk Media Collection Action (POST /api/collections/media/bulk)."""
    return await _req("POST", "/collections/media/bulk", json=payload)


async def maintainerr_collection_handle_collection_media(payload: dict) -> ReturnVal:
    """Handle Collection Media (POST /api/collections/media/handle)."""
    return await _req("POST", "/collections/media/handle", json=payload)


async def maintainerr_collection_postpone_collection_media(payload: dict) -> ReturnVal:
    """Postpone Collection Media (POST /api/collections/media/postpone)."""
    return await _req("POST", "/collections/media/postpone", json=payload)


async def maintainerr_collection_get_media_in_collection(collection_id: int) -> ReturnVal:
    """Get Media In Collection (GET /api/collections/media)."""
    return await _req("GET", "/collections/media", params=_params(collectionId=collection_id))


async def maintainerr_collection_delete_media_from_collection(media_id: str, collection_id: int = None) -> ReturnVal:
    """Delete Media From Collection (DELETE /api/collections/media)."""
    return await _req("DELETE", "/collections/media", params=_params(mediaId=media_id, collectionId=collection_id))


async def maintainerr_collection_get_media_in_collection_count(collection_id: int = None) -> ReturnVal:
    """Get Media In Collection Count (GET /api/collections/media/count)."""
    return await _req("GET", "/collections/media/count", params=_params(collectionId=collection_id))


async def maintainerr_collection_get_library_content(id: int, page: int, sort: str = None, sort_order: str = None, amount: int = None) -> ReturnVal:
    """Get Library Content (GET /api/collections/media/{id}/content/{page})."""
    return await _req("GET", f"/collections/media/{_path(id)}/content/{_path(page)}", params=_params(sort=sort, sortOrder=sort_order, size=amount))


async def maintainerr_collection_get_exclusions(id: int, page: int, sort: str = None, sort_order: str = None, amount: int = None) -> ReturnVal:
    """Get Exclusions (GET /api/collections/exclusions/{id}/content/{page})."""
    return await _req("GET", f"/collections/exclusions/{_path(id)}/content/{_path(page)}", params=_params(sort=sort, sortOrder=sort_order, size=amount))


async def maintainerr_collection_get_collection_poster(id: int) -> ReturnVal:
    """Get Collection Poster (GET /api/collections/{id}/poster). Returns base64-encoded bytes."""
    return await _req_b64("GET", f"/collections/{_path(id)}/poster")


async def maintainerr_collection_upload_collection_poster(id: int, file_b64: str) -> ReturnVal:
    """Upload Collection Poster (POST /api/collections/{id}/poster). The file is a base64 string."""
    return await _upload(f"/collections/{_path(id)}/poster", file_b64)


async def maintainerr_collection_delete_collection_poster(id: int) -> ReturnVal:
    """Delete Collection Poster (DELETE /api/collections/{id}/poster)."""
    return await _req("DELETE", f"/collections/{_path(id)}/poster")


async def maintainerr_collection_get_collection_logs(id: int, page: int, search: str, filter: str, sort: str = None, amount: int = None) -> ReturnVal:
    """Get Collection Logs (GET /api/collections/logs/{id}/content/{page})."""
    return await _req("GET", f"/collections/logs/{_path(id)}/content/{_path(page)}", params=_params(search=search, filter=filter, sort=sort, size=amount))


# overlays  --------------------------------------------------------------------

async def maintainerr_overlay_get_settings() -> ReturnVal:
    """Get Settings (GET /api/overlays/settings)."""
    return await _req("GET", "/overlays/settings")


async def maintainerr_overlay_update_settings(payload: dict) -> ReturnVal:
    """Update Settings (PUT /api/overlays/settings)."""
    return await _req("PUT", "/overlays/settings", json=payload)


async def maintainerr_overlay_get_sections() -> ReturnVal:
    """Get Sections (GET /api/overlays/sections)."""
    return await _req("GET", "/overlays/sections")


async def maintainerr_overlay_get_random_item(section_id: str) -> ReturnVal:
    """Get Random Item (GET /api/overlays/random-item)."""
    return await _req("GET", "/overlays/random-item", params=_params(sectionId=section_id))


async def maintainerr_overlay_get_random_episode(section_id: str) -> ReturnVal:
    """Get Random Episode (GET /api/overlays/random-episode)."""
    return await _req("GET", "/overlays/random-episode", params=_params(sectionId=section_id))


async def maintainerr_overlay_get_poster(item_id: str) -> ReturnVal:
    """Get Poster (GET /api/overlays/poster)."""
    return await _req("GET", "/overlays/poster", params=_params(itemId=item_id))


async def maintainerr_overlay_get_status() -> ReturnVal:
    """Get Status (GET /api/overlays/status)."""
    return await _req("GET", "/overlays/status")


async def maintainerr_overlay_process_all(payload: dict) -> ReturnVal:
    """Process All (POST /api/overlays/process)."""
    return await _req("POST", "/overlays/process", json=payload)


async def maintainerr_overlay_process_collection(collection_id: int) -> ReturnVal:
    """Process Collection (POST /api/overlays/process/{collectionId})."""
    return await _req("POST", f"/overlays/process/{_path(collection_id)}")


async def maintainerr_overlay_revert_collection(collection_id: int) -> ReturnVal:
    """Revert Collection (POST /api/overlays/revert/{collectionId})."""
    return await _req("POST", f"/overlays/revert/{_path(collection_id)}")


async def maintainerr_overlay_reset_all() -> ReturnVal:
    """Reset All (DELETE /api/overlays/reset)."""
    return await _req("DELETE", "/overlays/reset")


async def maintainerr_overlay_list_fonts() -> ReturnVal:
    """List Fonts (GET /api/overlays/fonts)."""
    return await _req("GET", "/overlays/fonts")


async def maintainerr_overlay_upload_font(file_b64: str) -> ReturnVal:
    """Upload Font (POST /api/overlays/fonts). The file is a base64 string."""
    return await _upload("/overlays/fonts", file_b64)


async def maintainerr_overlay_get_font(name: str) -> ReturnVal:
    """Get Font (GET /api/overlays/fonts/{name}). Returns base64-encoded bytes."""
    return await _req_b64("GET", f"/overlays/fonts/{_path(name)}")


async def maintainerr_overlay_list_images() -> ReturnVal:
    """List Images (GET /api/overlays/images)."""
    return await _req("GET", "/overlays/images")


async def maintainerr_overlay_upload_image(file_b64: str) -> ReturnVal:
    """Upload Image (POST /api/overlays/images). The file is a base64 string."""
    return await _upload("/overlays/images", file_b64)


async def maintainerr_overlay_get_image(name: str) -> ReturnVal:
    """Get Image (GET /api/overlays/images/{name}). Returns base64-encoded bytes."""
    return await _req_b64("GET", f"/overlays/images/{_path(name)}")


async def maintainerr_overlay_delete_image(name: str) -> ReturnVal:
    """Delete Image (DELETE /api/overlays/images/{name})."""
    return await _req("DELETE", f"/overlays/images/{_path(name)}")


async def maintainerr_overlay_list_templates() -> ReturnVal:
    """List Templates (GET /api/overlays/templates)."""
    return await _req("GET", "/overlays/templates")


async def maintainerr_overlay_create_template(payload: dict) -> ReturnVal:
    """Create Template (POST /api/overlays/templates)."""
    return await _req("POST", "/overlays/templates", json=payload)


async def maintainerr_overlay_get_template(id: int) -> ReturnVal:
    """Get Template (GET /api/overlays/templates/{id})."""
    return await _req("GET", f"/overlays/templates/{_path(id)}")


async def maintainerr_overlay_update_template(id: int, payload: dict) -> ReturnVal:
    """Update Template (PUT /api/overlays/templates/{id})."""
    return await _req("PUT", f"/overlays/templates/{_path(id)}", json=payload)


async def maintainerr_overlay_delete_template(id: int) -> ReturnVal:
    """Delete Template (DELETE /api/overlays/templates/{id})."""
    return await _req("DELETE", f"/overlays/templates/{_path(id)}")


async def maintainerr_overlay_duplicate_template(id: int) -> ReturnVal:
    """Duplicate Template (POST /api/overlays/templates/{id}/duplicate)."""
    return await _req("POST", f"/overlays/templates/{_path(id)}/duplicate")


async def maintainerr_overlay_set_default_template(id: int) -> ReturnVal:
    """Set Default Template (POST /api/overlays/templates/{id}/default)."""
    return await _req("POST", f"/overlays/templates/{_path(id)}/default")


async def maintainerr_overlay_export_template(id: int) -> ReturnVal:
    """Export Template (POST /api/overlays/templates/{id}/export)."""
    return await _req("POST", f"/overlays/templates/{_path(id)}/export")


async def maintainerr_overlay_import_template(payload: dict) -> ReturnVal:
    """Import Template (POST /api/overlays/templates/import)."""
    return await _req("POST", "/overlays/templates/import", json=payload)


async def maintainerr_overlay_preview_template(id: int, item_id: str) -> ReturnVal:
    """Preview Template (POST /api/overlays/templates/{id}/preview)."""
    return await _req("POST", f"/overlays/templates/{_path(id)}/preview", params=_params(itemId=item_id))


# notifications  ---------------------------------------------------------------

async def maintainerr_notification_send_test_notification(payload: dict) -> ReturnVal:
    """Send Test Notification (POST /api/notifications/test)."""
    return await _req("POST", "/notifications/test", json=payload)


async def maintainerr_notification_get_notification_agents() -> ReturnVal:
    """Get Notification Agents (GET /api/notifications/agents)."""
    return await _req("GET", "/notifications/agents")


async def maintainerr_notification_get_notification_types() -> ReturnVal:
    """Get Notification Types (GET /api/notifications/types)."""
    return await _req("GET", "/notifications/types")


async def maintainerr_notification_add_notification_configuration(payload: dict) -> ReturnVal:
    """Add Notification Configuration (POST /api/notifications/configuration/add)."""
    return await _req("POST", "/notifications/configuration/add", json=payload)


async def maintainerr_notification_connect_notification_configuration(payload: dict) -> ReturnVal:
    """Connect Notification Configuration (POST /api/notifications/configuration/connect)."""
    return await _req("POST", "/notifications/configuration/connect", json=payload)


async def maintainerr_notification_disconnection_notification_configuration(payload: dict) -> ReturnVal:
    """Disconnection Notification Configuration (POST /api/notifications/configuration/disconnect)."""
    return await _req("POST", "/notifications/configuration/disconnect", json=payload)


async def maintainerr_notification_get_notification_configurations() -> ReturnVal:
    """Get Notification Configurations (GET /api/notifications/configurations)."""
    return await _req("GET", "/notifications/configurations")


async def maintainerr_notification_delete_notification_configuration(notification_id: int) -> ReturnVal:
    """Delete Notification Configuration (DELETE /api/notifications/configuration/{id})."""
    return await _req("DELETE", f"/notifications/configuration/{_path(notification_id)}")


# logs  ------------------------------------------------------------------------

async def maintainerr_event_stream() -> ReturnVal:
    """Stream (GET /api/events/stream)."""
    return await _req("GET", "/events/stream")


# storage  ---------------------------------------------------------------------

async def maintainerr_storage_get_metrics() -> ReturnVal:
    """Get Metrics (GET /api/storage-metrics)."""
    return await _req("GET", "/storage-metrics")


async def maintainerr_storage_get_library_sizes() -> ReturnVal:
    """Get Library Sizes (GET /api/storage-metrics/library-sizes)."""
    return await _req("GET", "/storage-metrics/library-sizes")


# Resource groups for portmanteau registration. Every tool function name
# must appear in exactly one group - see test_all_maintainerr_grouped.
_GROUPS: dict[str, tuple[str, ...]] = {
    "maintainerr_system": (
        "maintainerr_app_get_app_status",
        "maintainerr_app_get_app_timezone",
        "maintainerr_app_get_git_hub_releases",
        "maintainerr_health_health",
        "maintainerr_health_live",
        "maintainerr_health_ready",
        "maintainerr_setting_get_version",
    ),
    "maintainerr_settings": (
        "maintainerr_setting_download_database",
        "maintainerr_setting_generate_api_key",
        "maintainerr_setting_get_metadata_provider_preference",
        "maintainerr_setting_get_settings",
        "maintainerr_setting_patch_settings",
        "maintainerr_setting_preview_media_server_switch",
        "maintainerr_setting_preview_telemetry",
        "maintainerr_setting_refresh_metadata_cache",
        "maintainerr_setting_switch_media_server",
        "maintainerr_setting_telemetry_status",
        "maintainerr_setting_test_setup",
        "maintainerr_setting_update_metadata_provider_preference",
        "maintainerr_setting_update_settings",
        "maintainerr_setting_update_telemetry_setting",
        "maintainerr_setting_validate_single_cron",
    ),
    "maintainerr_servarr": (
        "maintainerr_servarr_get_radarr_diskspace",
        "maintainerr_servarr_get_radarr_profiles",
        "maintainerr_servarr_get_sonarr_diskspace",
        "maintainerr_servarr_get_sonarr_profiles",
        "maintainerr_servarr_get_sportarr_profiles",
        "maintainerr_setting_add_radarr_setting",
        "maintainerr_setting_add_sonarr_setting",
        "maintainerr_setting_add_sportarr_setting",
        "maintainerr_setting_delete_radarr_setting",
        "maintainerr_setting_delete_sonarr_setting",
        "maintainerr_setting_delete_sportarr_setting",
        "maintainerr_setting_get_download_client_setting",
        "maintainerr_setting_get_radarr_settings",
        "maintainerr_setting_get_sonarr_settings",
        "maintainerr_setting_get_sportarr_settings",
        "maintainerr_setting_remove_download_client_setting",
        "maintainerr_setting_test_download_client",
        "maintainerr_setting_test_radarr",
        "maintainerr_setting_test_sonarr",
        "maintainerr_setting_test_sportarr",
        "maintainerr_setting_update_download_client_setting",
        "maintainerr_setting_update_radarr_setting",
        "maintainerr_setting_update_sonarr_setting",
        "maintainerr_setting_update_sportarr_setting",
    ),
    "maintainerr_media_server": (
        "maintainerr_media_server_add_to_collection",
        "maintainerr_media_server_create_collection",
        "maintainerr_media_server_delete_collection",
        "maintainerr_media_server_get_children_metadata",
        "maintainerr_media_server_get_collection",
        "maintainerr_media_server_get_collection_children",
        "maintainerr_media_server_get_collections",
        "maintainerr_media_server_get_libraries",
        "maintainerr_media_server_get_library_content",
        "maintainerr_media_server_get_maintainerr_status_details",
        "maintainerr_media_server_get_metadata",
        "maintainerr_media_server_get_overview_bootstrap",
        "maintainerr_media_server_get_recently_added",
        "maintainerr_media_server_get_server_type",
        "maintainerr_media_server_get_status",
        "maintainerr_media_server_get_user",
        "maintainerr_media_server_get_users",
        "maintainerr_media_server_get_watch_history",
        "maintainerr_media_server_remove_from_collection",
        "maintainerr_media_server_search_content",
        "maintainerr_media_server_search_library_content",
        "maintainerr_media_server_update_collection",
        "maintainerr_media_server_update_collection_visibility",
    ),
    "maintainerr_rules": (
        "maintainerr_rule_delete_rule_group",
        "maintainerr_rule_execute_rule",
        "maintainerr_rule_execute_rules",
        "maintainerr_rule_get_community_rule_count",
        "maintainerr_rule_get_community_rule_karma_history",
        "maintainerr_rule_get_community_rules",
        "maintainerr_rule_get_exclusion",
        "maintainerr_rule_get_execution_status",
        "maintainerr_rule_get_rule_constants",
        "maintainerr_rule_get_rule_group",
        "maintainerr_rule_get_rule_group_by_collection_id",
        "maintainerr_rule_get_rule_group_count",
        "maintainerr_rule_get_rule_groups",
        "maintainerr_rule_get_rule_usernames",
        "maintainerr_rule_get_rules",
        "maintainerr_rule_migrate_rules",
        "maintainerr_rule_remove_all_exclusion",
        "maintainerr_rule_remove_exclusion",
        "maintainerr_rule_set_bulk_exclusions",
        "maintainerr_rule_set_exclusion",
        "maintainerr_rule_set_rules",
        "maintainerr_rule_stop_executing_rule",
        "maintainerr_rule_stop_executing_rules",
        "maintainerr_rule_test_rule_group",
        "maintainerr_rule_update_community_rule_karma",
        "maintainerr_rule_update_community_rules",
        "maintainerr_rule_update_rule",
        "maintainerr_rule_yaml_decode",
        "maintainerr_rule_yaml_encode",
    ),
    "maintainerr_collections": (
        "maintainerr_collection_activate",
        "maintainerr_collection_add_to_collection",
        "maintainerr_collection_bulk_media_collection_action",
        "maintainerr_collection_create_collection",
        "maintainerr_collection_deactivate",
        "maintainerr_collection_delete_collection_poster",
        "maintainerr_collection_delete_media_from_collection",
        "maintainerr_collection_get_collection",
        "maintainerr_collection_get_collection_logs",
        "maintainerr_collection_get_collection_poster",
        "maintainerr_collection_get_collections",
        "maintainerr_collection_get_collections_for_overlay_data",
        "maintainerr_collection_get_exclusions",
        "maintainerr_collection_get_library_content",
        "maintainerr_collection_get_media_in_collection",
        "maintainerr_collection_get_media_in_collection_count",
        "maintainerr_collection_handle_collection",
        "maintainerr_collection_handle_collection_media",
        "maintainerr_collection_manual_action_on_collection",
        "maintainerr_collection_postpone_collection_media",
        "maintainerr_collection_remove_collection",
        "maintainerr_collection_remove_from_collection",
        "maintainerr_collection_update_collection",
        "maintainerr_collection_update_schedule",
        "maintainerr_collection_upload_collection_poster",
    ),
    "maintainerr_notifications": (
        "maintainerr_notification_add_notification_configuration",
        "maintainerr_notification_connect_notification_configuration",
        "maintainerr_notification_delete_notification_configuration",
        "maintainerr_notification_disconnection_notification_configuration",
        "maintainerr_notification_get_notification_agents",
        "maintainerr_notification_get_notification_configurations",
        "maintainerr_notification_get_notification_types",
        "maintainerr_notification_send_test_notification",
    ),
    "maintainerr_overlays": (
        "maintainerr_overlay_create_template",
        "maintainerr_overlay_delete_image",
        "maintainerr_overlay_delete_template",
        "maintainerr_overlay_duplicate_template",
        "maintainerr_overlay_export_template",
        "maintainerr_overlay_get_font",
        "maintainerr_overlay_get_image",
        "maintainerr_overlay_get_poster",
        "maintainerr_overlay_get_random_episode",
        "maintainerr_overlay_get_random_item",
        "maintainerr_overlay_get_sections",
        "maintainerr_overlay_get_settings",
        "maintainerr_overlay_get_status",
        "maintainerr_overlay_get_template",
        "maintainerr_overlay_import_template",
        "maintainerr_overlay_list_fonts",
        "maintainerr_overlay_list_images",
        "maintainerr_overlay_list_templates",
        "maintainerr_overlay_preview_template",
        "maintainerr_overlay_process_all",
        "maintainerr_overlay_process_collection",
        "maintainerr_overlay_reset_all",
        "maintainerr_overlay_revert_collection",
        "maintainerr_overlay_set_default_template",
        "maintainerr_overlay_update_settings",
        "maintainerr_overlay_update_template",
        "maintainerr_overlay_upload_font",
        "maintainerr_overlay_upload_image",
    ),
    "maintainerr_metadata": (
        "maintainerr_metadata_get_backdrop_image",
        "maintainerr_metadata_get_image",
        "maintainerr_metadata_get_overview",
    ),
    "maintainerr_logs": (
        "maintainerr_event_stream",
        "maintainerr_log_get_file",
        "maintainerr_log_get_files",
        "maintainerr_log_get_log_settings",
        "maintainerr_log_log_client_error",
        "maintainerr_log_set_log_settings",
        "maintainerr_log_stream",
    ),
    "maintainerr_storage": (
        "maintainerr_storage_get_library_sizes",
        "maintainerr_storage_get_metrics",
    ),
    "maintainerr_tasks": (
        "maintainerr_task_get_task_status",
    ),
    "maintainerr_api_proxy": (
        "maintainerr_ombi_get_requested_by_usernames",
        "maintainerr_seerr_delete_media",
        "maintainerr_seerr_delete_request",
        "maintainerr_seerr_get_movie",
        "maintainerr_seerr_get_requested_by_usernames",
        "maintainerr_seerr_get_show",
        "maintainerr_seerr_remove_media_by_tmdb_id",
        "maintainerr_streamystats_get_info",
        "maintainerr_streamystats_get_item_details",
        "maintainerr_tautulli_get_item_stats",
        "maintainerr_tracearr_get_item_stats",
    ),
    "maintainerr_integrations": (
        "maintainerr_setting_delete_plex_api_auth",
        "maintainerr_setting_get_emby_setting",
        "maintainerr_setting_get_jellyfin_setting",
        "maintainerr_setting_get_ombi_setting",
        "maintainerr_setting_get_plex_servers",
        "maintainerr_setting_get_seerr_setting",
        "maintainerr_setting_get_streamystats_setting",
        "maintainerr_setting_get_tautulli_setting",
        "maintainerr_setting_get_tmdb_setting",
        "maintainerr_setting_get_tracearr_servers",
        "maintainerr_setting_get_tracearr_setting",
        "maintainerr_setting_get_tvdb_setting",
        "maintainerr_setting_login_emby",
        "maintainerr_setting_remove_emby_settings",
        "maintainerr_setting_remove_jellyfin_settings",
        "maintainerr_setting_remove_ombi_setting",
        "maintainerr_setting_remove_seerr_setting",
        "maintainerr_setting_remove_streamystats_setting",
        "maintainerr_setting_remove_tautlli_setting",
        "maintainerr_setting_remove_tmdb_setting",
        "maintainerr_setting_remove_tracearr_setting",
        "maintainerr_setting_remove_tvdb_setting",
        "maintainerr_setting_save_emby_settings",
        "maintainerr_setting_save_jellyfin_settings",
        "maintainerr_setting_test_emby",
        "maintainerr_setting_test_jellyfin",
        "maintainerr_setting_test_ombi",
        "maintainerr_setting_test_plex",
        "maintainerr_setting_test_plex_auth",
        "maintainerr_setting_test_seerr",
        "maintainerr_setting_test_streamystats",
        "maintainerr_setting_test_tautulli",
        "maintainerr_setting_test_tmdb",
        "maintainerr_setting_test_tracearr",
        "maintainerr_setting_test_tvdb",
        "maintainerr_setting_update_auth_token",
        "maintainerr_setting_update_ombi_setting",
        "maintainerr_setting_update_seerr_setting",
        "maintainerr_setting_update_streamystats_setting",
        "maintainerr_setting_update_tautlli_setting",
        "maintainerr_setting_update_tmdb_setting",
        "maintainerr_setting_update_tracearr_setting",
        "maintainerr_setting_update_tvdb_setting",
    ),
}


def _op_line(name: str, fn: Any) -> str:
    """One line of a group tool's description: signature + one-line doc."""
    sig = ", ".join(
        p.name if p.default is inspect.Parameter.empty else f"{p.name}={p.default!r}"
        for p in inspect.signature(fn).parameters.values()
    )
    return f"- {name}({sig}) - {' '.join((fn.__doc__ or '').split())}"


def _register_group(
    group: str, names: tuple[str, ...], ns: dict[str, Any], readonly_names: set[str]
) -> None:
    """Register one dispatching tool that fans out to every function named
    in `names`. The functions themselves are untouched - they're just
    looked up by name instead of each becoming its own tool."""
    fns = {n: ns[n] for n in names}

    async def dispatch(
        operation: str, arguments: JSONObj | None = None
    ) -> ReturnVal:
        fn = fns.get(operation)
        if fn is None:
            raise ToolError(
                f"Unknown operation {operation!r} for {group}. Valid: {', '.join(fns)}"
            )
        return await fn(**(arguments or {}))

    dispatch.__annotations__["operation"] = Literal[names]
    ann = READONLY if set(names) <= readonly_names else None
    mcp.add_tool(
        Tool.from_function(
            dispatch,
            name=group,
            description=(
                f"{group.replace('_', ' ')} operations on Maintainerr. Pass `operation` and an "
                f"`arguments` dict matching that operation's parameters.\n\n"
                + "\n".join(_op_line(n, f) for n, f in fns.items())
            ),
            annotations=ann,
        )
    )


def _register_tools() -> None:
    ns = globals()
    readonly_names: set[str] = {
        "maintainerr_app_get_app_status",
        "maintainerr_app_get_app_timezone",
        "maintainerr_app_get_git_hub_releases",
        "maintainerr_collection_activate",
        "maintainerr_collection_deactivate",
        "maintainerr_collection_get_collection",
        "maintainerr_collection_get_collection_logs",
        "maintainerr_collection_get_collection_poster",
        "maintainerr_collection_get_collections",
        "maintainerr_collection_get_collections_for_overlay_data",
        "maintainerr_collection_get_exclusions",
        "maintainerr_collection_get_library_content",
        "maintainerr_collection_get_media_in_collection",
        "maintainerr_collection_get_media_in_collection_count",
        "maintainerr_event_stream",
        "maintainerr_health_health",
        "maintainerr_health_live",
        "maintainerr_health_ready",
        "maintainerr_log_get_file",
        "maintainerr_log_get_files",
        "maintainerr_log_get_log_settings",
        "maintainerr_log_stream",
        "maintainerr_media_server_get_children_metadata",
        "maintainerr_media_server_get_collection",
        "maintainerr_media_server_get_collection_children",
        "maintainerr_media_server_get_collections",
        "maintainerr_media_server_get_libraries",
        "maintainerr_media_server_get_library_content",
        "maintainerr_media_server_get_maintainerr_status_details",
        "maintainerr_media_server_get_metadata",
        "maintainerr_media_server_get_overview_bootstrap",
        "maintainerr_media_server_get_recently_added",
        "maintainerr_media_server_get_server_type",
        "maintainerr_media_server_get_status",
        "maintainerr_media_server_get_user",
        "maintainerr_media_server_get_users",
        "maintainerr_media_server_get_watch_history",
        "maintainerr_media_server_search_content",
        "maintainerr_media_server_search_library_content",
        "maintainerr_metadata_get_backdrop_image",
        "maintainerr_metadata_get_image",
        "maintainerr_metadata_get_overview",
        "maintainerr_notification_get_notification_agents",
        "maintainerr_notification_get_notification_configurations",
        "maintainerr_notification_get_notification_types",
        "maintainerr_ombi_get_requested_by_usernames",
        "maintainerr_overlay_get_font",
        "maintainerr_overlay_get_image",
        "maintainerr_overlay_get_poster",
        "maintainerr_overlay_get_random_episode",
        "maintainerr_overlay_get_random_item",
        "maintainerr_overlay_get_sections",
        "maintainerr_overlay_get_settings",
        "maintainerr_overlay_get_status",
        "maintainerr_overlay_get_template",
        "maintainerr_overlay_list_fonts",
        "maintainerr_overlay_list_images",
        "maintainerr_overlay_list_templates",
        "maintainerr_rule_get_community_rule_count",
        "maintainerr_rule_get_community_rule_karma_history",
        "maintainerr_rule_get_community_rules",
        "maintainerr_rule_get_exclusion",
        "maintainerr_rule_get_execution_status",
        "maintainerr_rule_get_rule_constants",
        "maintainerr_rule_get_rule_group",
        "maintainerr_rule_get_rule_group_by_collection_id",
        "maintainerr_rule_get_rule_group_count",
        "maintainerr_rule_get_rule_groups",
        "maintainerr_rule_get_rule_usernames",
        "maintainerr_rule_get_rules",
        "maintainerr_seerr_get_movie",
        "maintainerr_seerr_get_requested_by_usernames",
        "maintainerr_seerr_get_show",
        "maintainerr_servarr_get_radarr_diskspace",
        "maintainerr_servarr_get_radarr_profiles",
        "maintainerr_servarr_get_sonarr_diskspace",
        "maintainerr_servarr_get_sonarr_profiles",
        "maintainerr_servarr_get_sportarr_profiles",
        "maintainerr_setting_download_database",
        "maintainerr_setting_generate_api_key",
        "maintainerr_setting_get_download_client_setting",
        "maintainerr_setting_get_emby_setting",
        "maintainerr_setting_get_jellyfin_setting",
        "maintainerr_setting_get_metadata_provider_preference",
        "maintainerr_setting_get_ombi_setting",
        "maintainerr_setting_get_plex_servers",
        "maintainerr_setting_get_radarr_settings",
        "maintainerr_setting_get_seerr_setting",
        "maintainerr_setting_get_settings",
        "maintainerr_setting_get_sonarr_settings",
        "maintainerr_setting_get_sportarr_settings",
        "maintainerr_setting_get_streamystats_setting",
        "maintainerr_setting_get_tautulli_setting",
        "maintainerr_setting_get_tmdb_setting",
        "maintainerr_setting_get_tracearr_setting",
        "maintainerr_setting_get_tvdb_setting",
        "maintainerr_setting_get_version",
        "maintainerr_setting_preview_media_server_switch",
        "maintainerr_setting_preview_telemetry",
        "maintainerr_setting_telemetry_status",
        "maintainerr_setting_test_plex",
        "maintainerr_setting_test_plex_auth",
        "maintainerr_setting_test_setup",
        "maintainerr_storage_get_library_sizes",
        "maintainerr_storage_get_metrics",
        "maintainerr_streamystats_get_info",
        "maintainerr_streamystats_get_item_details",
        "maintainerr_task_get_task_status",
        "maintainerr_tautulli_get_item_stats",
        "maintainerr_tracearr_get_item_stats",
    }
    for group, names in _GROUPS.items():
        _register_group(group, names, ns, readonly_names)


_register_tools()


def main() -> None:
    global _client
    url = os.environ.get("MAINTAINERR_URL")
    if not url:
        print(
            "MAINTAINERR_URL environment variable is required (e.g. http://10.10.10.22:6246)",
            file=sys.stderr,
        )
        raise SystemExit(1)
    _client = build_client(url, os.environ.get("MAINTAINERR_API_KEY"))
    mcp.run()


if __name__ == "__main__":
    main()
