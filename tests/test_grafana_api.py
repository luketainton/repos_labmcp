import json
from secrets import token_urlsafe
from types import SimpleNamespace

import httpx
import pytest
from fastmcp import Client
from starlette.testclient import TestClient

from labmcp import clients, grafana_api, server
from labmcp.config import Settings


def settings(**overrides):
    defaults = {
        "grafana_url": "https://grafana.example",
        "grafana_service_account_token": token_urlsafe(16),
        "mcp_transport": "http",
        "mcp_auth_mode": "jwt",
        "mcp_auth_base_url": "https://mcp.example.com",
        "mcp_auth_jwt_issuer": "https://id.example.com",
        "mcp_auth_jwt_jwks_uri": "https://id.example.com/.well-known/jwks.json",
        "mcp_service_groups": {"grafana": ["grafana-operators"]},
    }
    return Settings(**(defaults | overrides))


async def test_grafana_authorized_mcp_reads_and_writes_call_http_api(monkeypatch):
    configured = settings()
    requests = []
    token = None

    def api(request):
        requests.append(request)
        assert request.url.host == "grafana.example"
        assert request.headers["Authorization"] == (
            "Bearer " + configured.grafana_service_account_token.get_secret_value()
        )
        return httpx.Response(200, json={"ok": True})

    http_client = httpx.AsyncClient

    def stub_client(**kwargs):
        return http_client(transport=httpx.MockTransport(api), **kwargs)

    monkeypatch.setattr(clients.httpx, "AsyncClient", stub_client)
    monkeypatch.setattr(grafana_api, "get_access_token", lambda: token)
    monkeypatch.setattr(server, "create_auth_provider", lambda _: None)
    async with Client(server.create_mcp(configured, "grafana")) as client:
        assert [t.name for t in await client.list_tools()] == ["labmcp_get_version"]
        assert not requests
        token = SimpleNamespace(claims={"groups": ["grafana-operators"]}, scopes=[])
        tools = {t.name: t for t in await client.list_tools()}
        assert tools["grafana_query_loki_logs"].annotations.read_only_hint
        assert not tools["grafana_save_dashboard"].annotations.read_only_hint
        assert tools["grafana_delete_dashboard"].annotations.destructive_hint

        calls = [
            ("list_datasources", {}),
            (
                "query_loki_logs",
                {
                    "path_params": {"uid": "ds1-loki"},
                    "query": {
                        "query": '{host="DS1"}',
                        "start": "1797528000000000000",
                        "end": "1797531600000000000",
                    },
                },
            ),
            (
                "query_prometheus_range",
                {
                    "path_params": {"uid": "mimir"},
                    "query": {"query": "up", "start": 1797528000, "end": 1797531600, "step": 60},
                },
            ),
            ("save_dashboard", {"body": {"dashboard": {"title": "Fixture"}, "overwrite": False}}),
            ("delete_dashboard", {"path_params": {"uid": "fixture"}}),
        ]
        for name, args in calls:
            result = await client.call_tool(f"grafana_{name}", args)
            assert result.data == {"ok": True}

        assert [(r.method, r.url.path) for r in requests] == [
            ("GET", "/api/datasources"),
            ("GET", "/api/datasources/proxy/uid/ds1-loki/loki/api/v1/query_range"),
            ("GET", "/api/datasources/proxy/uid/mimir/api/v1/query_range"),
            ("POST", "/api/dashboards/db"),
            ("DELETE", "/api/dashboards/uid/fixture"),
        ]
        assert requests[1].url.params["limit"] == "100"
        assert requests[2].url.params["step"] == "60"
        assert json.loads(requests[3].content)["dashboard"]["title"] == "Fixture"

        for bad_uid in ("..", "../admin", "%2e%2e", "x\\admin"):
            result = await client.call_tool(
                "grafana_delete_dashboard", {"path_params": {"uid": bad_uid}}, raise_on_error=False
            )
            assert result.is_error

        result = await client.call_tool(
            "grafana_create_snapshot", {"body": {"external": True}}, raise_on_error=False
        )
        assert result.is_error
        token = SimpleNamespace(claims={"groups": ["other"]}, scopes=[])
        result = await client.call_tool(
            "grafana_delete_dashboard", {"path_params": {"uid": "fixture"}}, raise_on_error=False
        )
        assert result.is_error
        assert len(requests) == 5


@pytest.mark.parametrize(
    "overrides",
    [
        {"mcp_service_groups": {}},
        {"mcp_auth_mode": "none"},
        {"mcp_service_groups": {"other": ["grafana-operators"]}},
    ],
)
async def test_grafana_requires_explicit_service_grant(monkeypatch, overrides):
    token = SimpleNamespace(claims={"groups": ["grafana-operators"]}, scopes=[])
    monkeypatch.setattr(grafana_api, "get_access_token", lambda: token)
    provider = grafana_api.GrafanaToolProvider(settings(**overrides))
    assert not await provider.list_tools()
    assert await provider.get_tool("grafana_save_dashboard") is None


def test_dedicated_grafana_route_is_opt_in_and_authenticated():
    app = server.create_network_app(settings())
    assert "/grafana" in [route.path for route in app.routes]
    with TestClient(app) as client:
        assert client.get("/grafana/").status_code == 401
    for unconfigured in (settings(grafana_url=None), settings(grafana_service_account_token=None)):
        assert "/grafana" not in [
            route.path for route in server.create_network_app(unconfigured).routes
        ]
    assert server._path_settings(settings(), "grafana").mcp_auth_jwt_audience == (
        "https://mcp.example.com/grafana/"
    )


@pytest.mark.parametrize("suffix", ["?auth=foo", "#fragment"])
def test_grafana_url_disallows_query_or_fragment(suffix):
    with pytest.raises(ValueError, match="without credentials"):
        grafana_api.GrafanaToolProvider(settings(grafana_url=f"https://grafana.example/{suffix}"))


def test_grafana_oauth_discovery_follows_advertised_urls(monkeypatch):
    from urllib.parse import urlsplit

    from fastmcp.server.auth.oauth_proxy import OAuthProxy
    from fastmcp.server.auth.providers.jwt import StaticTokenVerifier
    from key_value.aio.stores.memory import MemoryStore

    upstream = "https://id.example.com"

    def auth_provider(configured):
        return OAuthProxy(
            upstream_authorization_endpoint="https://id.example.com/authorize",
            upstream_token_endpoint=f"{upstream}/token",
            upstream_client_id="labmcp",
            token_verifier=StaticTokenVerifier({}),
            base_url=configured.mcp_auth_base_url.rstrip("/"),
            jwt_signing_key=token_urlsafe(48),
            client_storage=MemoryStore(),
        )

    monkeypatch.setattr(server, "create_auth_provider", auth_provider)
    app = server.create_network_app(settings(mcp_auth_mode="oidc_proxy"))
    with TestClient(app) as client:
        challenge = client.get("/grafana/")
        assert challenge.status_code == 401
        resource_url = (
            challenge.headers["WWW-Authenticate"].split('resource_metadata="')[1].split('"')[0]
        )
        resource = client.get(urlsplit(resource_url).path)
        assert resource.status_code == 200
        assert resource.json()["resource"] == "https://mcp.example.com/grafana/"
        [issuer] = resource.json()["authorization_servers"]
        metadata = client.get(f"/.well-known/oauth-authorization-server{urlsplit(issuer).path}")
        assert metadata.status_code == 200
        assert metadata.json()["issuer"] == issuer
        assert (
            metadata.json()["authorization_endpoint"] == "https://mcp.example.com/grafana/authorize"
        )
        assert urlsplit(metadata.json()["token_endpoint"]).path == "/grafana/token"
        assert client.get("/grafana/").status_code == 401
