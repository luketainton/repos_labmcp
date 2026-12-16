from secrets import token_urlsafe

import httpx
import pytest
from fastmcp import Client

from labmcp import server
from labmcp.config import Settings

from labmcp.pocket_id_api import OPERATIONS, PocketIDOperationProvider, call_operation


class FakeClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict[str, object]]] = []

    async def request(self, method: str, path: str, **kwargs: object) -> dict[str, bool]:
        self.calls.append((method, path, kwargs))
        return {"ok": True}


@pytest.mark.asyncio
async def test_operation_provider_exposes_one_tool_per_supported_operation() -> None:
    provider = PocketIDOperationProvider(lambda: FakeClient())
    names = {tool.name for tool in await provider.list_tools()}

    assert {
        "pocket_id_list_users",
        "pocket_id_list_user_groups",
        "pocket_id_list_oidc_clients",
        "pocket_id_list_api_keys",
    } <= names
    assert len(names) == len(OPERATIONS)


@pytest.mark.asyncio
async def test_call_operation_renders_and_encodes_path_parameters() -> None:
    client = FakeClient()

    result = await call_operation(
        client,
        "get_user_by_id",
        path_params={"id": "user/a"},
        query={"pagination[page]": 2},
    )

    assert result == {"ok": True}
    assert client.calls == [
        (
            "GET",
            "/api/admin/users/user%2Fa",
            {"params": {"pagination[page]": 2}, "json": None, "data": None},
        )
    ]


@pytest.mark.asyncio
async def test_form_operation_uses_form_encoding() -> None:
    client = FakeClient()

    await call_operation(client, "introspect_oidc_tokens", form={"token": "token-value"})

    assert client.calls[0] == (
        "POST",
        "/api/oidc/introspect",
        {"params": None, "json": None, "data": {"token": "token-value"}},
    )


@pytest.mark.asyncio
async def test_call_operation_rejects_unknown_or_incomplete_routes() -> None:
    client = FakeClient()

    with pytest.raises(ValueError, match="Unknown Pocket ID operation"):
        await call_operation(client, "anything")
    with pytest.raises(ValueError, match="requires path_params"):
        await call_operation(client, "get_user_by_id")


@pytest.mark.asyncio
async def test_call_operation_rejects_mismatched_body_encodings() -> None:
    client = FakeClient()

    with pytest.raises(ValueError, match="either body or form"):
        await call_operation(client, "introspect_oidc_tokens", body={}, form={"token": "value"})
    with pytest.raises(ValueError, match="requires form data"):
        await call_operation(client, "introspect_oidc_tokens", body={})
    with pytest.raises(ValueError, match="requires a JSON body"):
        await call_operation(client, "get_current_user", form={"unexpected": "value"})


@pytest.mark.parametrize(
    ("name", "method", "path"),
    [
        ("list_users", "GET", "/api/admin/users"),
        ("get_current_user", "GET", "/api/users/me"),
        ("list_api_keys", "GET", "/api/api-keys"),
        ("list_audit_logs", "GET", "/api/audit-logs"),
        ("list_all_audit_logs", "GET", "/api/admin/audit-logs"),
        ("list_oidc_clients", "GET", "/api/admin/clients"),
        ("create_client_secret", "POST", "/api/admin/clients/{id}/secrets"),
        ("list_authorized_clients_for_current_user", "GET", "/api/users/me/authorized-clients"),
        ("list_authorized_clients_for_a_user", "GET", "/api/admin/users/{id}/authorized-clients"),
        ("get_client_api_access", "GET", "/api/admin/api-access/{clientId}/apis"),
        ("update_client_access_for_api", "PUT", "/api/admin/apis/{id}/clients/{clientId}"),
        ("remove_client_access_for_api", "DELETE", "/api/admin/apis/{id}/clients/{clientId}"),
        ("list_all_application_configurations", "GET", "/api/admin/application-configuration"),
    ],
)
def test_v3_route_mappings(name, method, path) -> None:
    operation = OPERATIONS[name]
    assert (operation.method, operation.path) == (method, path)


@pytest.mark.asyncio
async def test_v3_token_exchange_sends_the_code_in_a_json_body() -> None:
    client = FakeClient()
    await call_operation(client, "exchange_one_time_access_token", body={"token": "test-code"})
    assert client.calls == [
        (
            "POST",
            "/api/one-time-access-token",
            {"params": None, "json": {"token": "test-code"}, "data": None},
        )
    ]


@pytest.mark.asyncio
async def test_pocket_id_mcp_list_users_uses_v3_and_preserves_pagination(monkeypatch) -> None:
    api_key = token_urlsafe(16)
    settings = Settings(
        pocket_id_url="https://id.example",
        pocket_id_token=api_key,
        mcp_transport="stdio",
        mcp_auth_mode="none",
    )
    calls = []
    response = {
        "data": [{"id": "test-user"}],
        "pagination": {"currentPage": 1, "itemsPerPage": 1, "totalItems": 3, "totalPages": 3},
    }

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.path == "/healthz":
            return httpx.Response(204)
        assert request.method == "GET"
        assert request.url.path == "/api/admin/users"
        assert request.url.params["pagination[limit]"] == "1"
        assert request.headers["X-API-Key"] == api_key
        return httpx.Response(200, json=response)

    http_client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: http_client(transport=httpx.MockTransport(handle), **kwargs),
    )
    monkeypatch.setattr(server, "get_settings", lambda: settings)
    async with Client(server.create_mcp(settings, "pocket_id")) as mcp:
        tools = {tool.name: tool for tool in await mcp.list_tools()}
        assert tools["pocket_id_list_users"].annotations.read_only_hint is True
        assert "pagination.totalItems" in tools["pocket_id_list_users"].description
        assert "pocket_id_get_client_metadata" not in tools
        assert "pocket_id_update_client_api_access" not in tools
        result = await mcp.call_tool("pocket_id_list_users", {"query": {"pagination[limit]": 1}})
        assert result.data == response
        health = await mcp.call_tool("pocket_id_health", {})
        assert health.data == {"status_code": 204}

    assert [request.url.path for request in calls] == ["/api/admin/users", "/healthz"]
