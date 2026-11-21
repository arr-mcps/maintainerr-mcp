"""Opt-in smoke tests for a live Maintainerr instance."""

import os

import pytest
from fastmcp import Client

import maintainerr_mcp

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.environ.get("MAINTAINERR_URL"),
        reason="requires MAINTAINERR_URL (and optionally MAINTAINERR_API_KEY)",
    ),
]


@pytest.fixture(autouse=True)
def configure_client():
    maintainerr_mcp._client = maintainerr_mcp.build_client(
        os.environ["MAINTAINERR_URL"], os.environ.get("MAINTAINERR_API_KEY")
    )
    yield


async def call(group, operation, **arguments):
    async with Client(maintainerr_mcp.mcp) as client:
        return await client.call_tool(
            group, {"operation": operation, "arguments": arguments}
        )


async def test_health():
    result = await call("maintainerr_system", "maintainerr_health_health")
    assert result.data is not None


async def test_status_and_rules():
    assert (await call("maintainerr_system", "maintainerr_app_get_app_status")).data is not None
    assert (await call("maintainerr_rules", "maintainerr_rule_get_rule_group_count")).data is not None


async def test_settings_and_collections():
    assert (await call("maintainerr_settings", "maintainerr_setting_get_settings")).data is not None
    assert (
        await call(
            "maintainerr_collections",
            "maintainerr_collection_get_collections",
            library_id="",
            type_id="",
        )
    ).data is not None
