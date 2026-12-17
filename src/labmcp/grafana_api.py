"""Fixed Grafana API routes exposed through LabMCP's service authorization."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any
from urllib.parse import quote

from fastmcp.exceptions import ToolError
from fastmcp.server.dependencies import get_access_token
from fastmcp.server.providers import Provider
from fastmcp.tools.base import Tool

from .authorization import require_service_access
from .clients import ServiceClient
from .config import Settings
from .tool_annotations import api_operation_annotations


@dataclass(frozen=True)
class Operation:
    method: str
    path: str
    purpose: str = ""


# Match Grafana's documented APIs, not caller-supplied URLs or methods.
# Legacy routes remain supported on Grafana 13 and work across supported versions.
OPERATIONS = {
    "health": Operation("GET", "/api/health"),
    "search_dashboards_and_folders": Operation("GET", "/api/search"),
    "get_dashboard": Operation("GET", "/api/dashboards/uid/{uid}"),
    "save_dashboard": Operation(
        "POST",
        "/api/dashboards/db",
        "Provide a dashboard object and optional folderUid and overwrite.",
    ),
    "delete_dashboard": Operation("DELETE", "/api/dashboards/uid/{uid}"),
    "list_dashboard_versions": Operation("GET", "/api/dashboards/uid/{uid}/versions"),
    "get_dashboard_version": Operation("GET", "/api/dashboards/uid/{uid}/versions/{version}"),
    "get_dashboard_permissions": Operation("GET", "/api/dashboards/uid/{uid}/permissions"),
    "set_dashboard_permissions": Operation("POST", "/api/dashboards/uid/{uid}/permissions"),
    "list_folders": Operation("GET", "/api/folders"),
    "get_folder": Operation("GET", "/api/folders/{uid}"),
    "create_folder": Operation("POST", "/api/folders"),
    "update_folder": Operation("PUT", "/api/folders/{uid}"),
    "delete_folder": Operation("DELETE", "/api/folders/{uid}", "Can delete contained dashboards."),
    "get_folder_permissions": Operation("GET", "/api/folders/{uid}/permissions"),
    "set_folder_permissions": Operation("POST", "/api/folders/{uid}/permissions"),
    "list_datasources": Operation("GET", "/api/datasources"),
    "get_datasource": Operation("GET", "/api/datasources/uid/{uid}"),
    "check_datasource_health": Operation("GET", "/api/datasources/uid/{uid}/health"),
    "create_datasource": Operation("POST", "/api/datasources"),
    "update_datasource": Operation("PUT", "/api/datasources/uid/{uid}"),
    "delete_datasource": Operation("DELETE", "/api/datasources/uid/{uid}"),
    "query_datasource": Operation(
        "POST",
        "/api/ds/query",
        "Use Grafana Explore query JSON with from, to, and queries. A backend-specific query can have side effects.",
    ),
    "query_prometheus": Operation(
        "GET",
        "/api/datasources/proxy/uid/{uid}/api/v1/query",
        "Use Prometheus datasource UID and query=PromQL; optional time.",
    ),
    "query_prometheus_range": Operation(
        "GET",
        "/api/datasources/proxy/uid/{uid}/api/v1/query_range",
        "Use Prometheus datasource UID with query=PromQL, start, end, step in seconds.",
    ),
    "list_prometheus_label_names": Operation(
        "GET",
        "/api/datasources/proxy/uid/{uid}/api/v1/labels",
        "Use start/end to bound the lookup.",
    ),
    "list_prometheus_label_values": Operation(
        "GET",
        "/api/datasources/proxy/uid/{uid}/api/v1/label/{label}/values",
        "Use start/end to bound the lookup.",
    ),
    "query_loki_logs": Operation(
        "GET",
        "/api/datasources/proxy/uid/{uid}/loki/api/v1/query_range",
        "Use Loki datasource UID and query=LogQL, start/end as Unix nanoseconds; default limit 100, maximum 1000.",
    ),
    "list_loki_label_names": Operation(
        "GET",
        "/api/datasources/proxy/uid/{uid}/loki/api/v1/labels",
        "Use start/end as Unix nanoseconds.",
    ),
    "list_loki_label_values": Operation(
        "GET",
        "/api/datasources/proxy/uid/{uid}/loki/api/v1/label/{label}/values",
        "Use start/end as Unix nanoseconds.",
    ),
    "search_annotations": Operation("GET", "/api/annotations"),
    "create_annotation": Operation("POST", "/api/annotations"),
    "update_annotation": Operation("PUT", "/api/annotations/{id}"),
    "patch_annotation": Operation("PATCH", "/api/annotations/{id}"),
    "delete_annotation": Operation("DELETE", "/api/annotations/{id}"),
    "list_annotation_tags": Operation("GET", "/api/annotations/tags"),
    "list_alert_rules": Operation("GET", "/api/v1/provisioning/alert-rules"),
    "get_alert_rule": Operation("GET", "/api/v1/provisioning/alert-rules/{uid}"),
    "create_alert_rule": Operation("POST", "/api/v1/provisioning/alert-rules"),
    "update_alert_rule": Operation("PUT", "/api/v1/provisioning/alert-rules/{uid}"),
    "delete_alert_rule": Operation("DELETE", "/api/v1/provisioning/alert-rules/{uid}"),
    "get_alert_rule_group": Operation(
        "GET", "/api/v1/provisioning/folder/{uid}/rule-groups/{group}"
    ),
    "set_alert_rule_group": Operation(
        "PUT", "/api/v1/provisioning/folder/{uid}/rule-groups/{group}"
    ),
    "delete_alert_rule_group": Operation(
        "DELETE", "/api/v1/provisioning/folder/{uid}/rule-groups/{group}"
    ),
    "list_contact_points": Operation("GET", "/api/v1/provisioning/contact-points"),
    "create_contact_point": Operation("POST", "/api/v1/provisioning/contact-points"),
    "update_contact_point": Operation("PUT", "/api/v1/provisioning/contact-points/{uid}"),
    "delete_contact_point": Operation("DELETE", "/api/v1/provisioning/contact-points/{uid}"),
    "get_notification_policies": Operation("GET", "/api/v1/provisioning/policies"),
    "set_notification_policies": Operation("PUT", "/api/v1/provisioning/policies"),
    "reset_notification_policies": Operation("DELETE", "/api/v1/provisioning/policies"),
    "list_notification_templates": Operation("GET", "/api/v1/provisioning/templates"),
    "get_notification_template": Operation("GET", "/api/v1/provisioning/templates/{name}"),
    "set_notification_template": Operation("PUT", "/api/v1/provisioning/templates/{name}"),
    "delete_notification_template": Operation("DELETE", "/api/v1/provisioning/templates/{name}"),
    "list_mute_timings": Operation("GET", "/api/v1/provisioning/mute-timings"),
    "get_mute_timing": Operation("GET", "/api/v1/provisioning/mute-timings/{name}"),
    "create_mute_timing": Operation("POST", "/api/v1/provisioning/mute-timings"),
    "update_mute_timing": Operation("PUT", "/api/v1/provisioning/mute-timings/{name}"),
    "delete_mute_timing": Operation("DELETE", "/api/v1/provisioning/mute-timings/{name}"),
    "list_alert_instances": Operation("GET", "/api/alertmanager/grafana/api/v2/alerts"),
    "list_alert_silences": Operation("GET", "/api/alertmanager/grafana/api/v2/silences"),
    "save_alert_silence": Operation("POST", "/api/alertmanager/grafana/api/v2/silences"),
    "delete_alert_silence": Operation("DELETE", "/api/alertmanager/grafana/api/v2/silence/{id}"),
    "list_library_elements": Operation("GET", "/api/library-elements"),
    "get_library_element": Operation("GET", "/api/library-elements/{uid}"),
    "create_library_element": Operation("POST", "/api/library-elements"),
    "update_library_element": Operation("PATCH", "/api/library-elements/{uid}"),
    "delete_library_element": Operation("DELETE", "/api/library-elements/{uid}"),
    "list_snapshots": Operation("GET", "/api/dashboard/snapshots"),
    "get_snapshot": Operation("GET", "/api/snapshots/{key}"),
    "create_snapshot": Operation(
        "POST",
        "/api/snapshots",
        "Creates an internal snapshot; external publishing is not supported.",
    ),
    "delete_snapshot": Operation("DELETE", "/api/snapshots/{key}"),
    "create_short_url": Operation("POST", "/api/short-urls"),
    "search_teams": Operation("GET", "/api/teams/search"),
    "get_team": Operation("GET", "/api/teams/{id}"),
    "list_team_members": Operation("GET", "/api/teams/{id}/members"),
    "list_org_users": Operation("GET", "/api/org/users"),
}


class GrafanaToolProvider(Provider):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self._access = (
            require_service_access("grafana", settings)
            if settings.mcp_auth_mode != "none"
            else None
        )
        url = settings.grafana_url
        token = settings.grafana_service_account_token
        if url is None or url.username or url.password or url.query or url.fragment:
            raise ValueError("GRAFANA_URL must be an HTTP(S) base URL without credentials")
        if token is None or not token.get_secret_value():
            raise ValueError("GRAFANA_SERVICE_ACCOUNT_TOKEN must be configured")
        self._client = ServiceClient(str(url), token.get_secret_value(), settings.http_timeout)
        self._tools = tuple(self._make_tool(name, op) for name, op in sorted(OPERATIONS.items()))

    def _allowed(self) -> bool:
        token = get_access_token()
        return (
            self._access is not None
            and token is not None
            and self._access(SimpleNamespace(token=token))
        )

    async def _list_tools(self) -> Sequence[Tool]:
        return self._tools if self._allowed() else ()

    def _make_tool(self, name: str, operation: Operation) -> Tool:
        async def execute(
            path_params: dict[str, str] | None = None,
            query: dict[str, Any] | None = None,
            body: dict[str, Any] | None = None,
        ) -> Any:
            if not self._allowed():
                raise ToolError("Grafana access is not granted.")
            values = path_params or {}
            keys = set(re.findall(r"{(\w+)}", operation.path))
            if set(values) != keys:
                raise ToolError(f"Expected path_params: {', '.join(sorted(keys)) or 'none'}.")
            if any(
                value.strip() in {"", ".", ".."}
                or any(ch in value for ch in ("/", "\\", "%"))
                or any(not ch.isprintable() for ch in value)
                for value in values.values()
            ):
                raise ToolError("Each path parameter must be a single non-empty path segment.")
            path = operation.path.format(
                **{key: quote(value, safe="") for key, value in values.items()}
            )
            if operation.method in {"GET", "DELETE"} and body is not None:
                raise ToolError("This operation does not accept a JSON body.")
            if (
                name == "create_snapshot"
                and body
                and (body.get("external") or body.get("externalUrl"))
            ):
                raise ToolError("Only internal Grafana snapshots are supported.")
            params = dict(query or {})
            if name == "query_loki_logs":
                try:
                    limit = int(params.get("limit", 100))
                except (TypeError, ValueError) as exc:
                    raise ToolError("Loki limit must be an integer between 1 and 1000.") from exc
                if not 1 <= limit <= 1000:
                    raise ToolError("Loki limit must be between 1 and 1000.")
                params["limit"] = limit
            return await self._client.request(operation.method, path, params=params, json=body)

        description = f"Grafana {operation.method} {operation.path}. {operation.purpose}".strip()
        return Tool.from_function(
            execute,
            name=f"grafana_{name}",
            description=description,
            annotations=api_operation_annotations(operation.method),
        )
