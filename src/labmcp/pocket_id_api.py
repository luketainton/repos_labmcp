"""Validated access to Pocket ID v3 JSON API operations."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import quote

from fastmcp.server.providers import Provider
from fastmcp.tools import Tool

from .clients import ServiceClient, ServiceClientFactory
from .tool_annotations import api_operation_annotations


@dataclass(frozen=True)
class PocketIDOperation:
    method: Literal["GET", "POST", "PUT", "DELETE"]
    path: str
    encoding: Literal["json", "form"] = "json"


# Matched against Pocket ID v3.0.0's OpenAPI spec (backend/cmd/openapi).
# Keep existing tool names where there is an equivalent operation. Binary image
# upload/download operations need an MCP attachment interface and are excluded.
OPERATIONS: dict[str, PocketIDOperation] = {
    "get_json_web_key_set_jwks": PocketIDOperation("GET", "/.well-known/jwks.json"),
    "get_openid_connect_discovery_configuration": PocketIDOperation(
        "GET", "/.well-known/openid-configuration"
    ),
    "get_client_api_access": PocketIDOperation("GET", "/api/admin/api-access/{clientId}/apis"),
    "list_client_assignable_apis": PocketIDOperation(
        "GET", "/api/admin/api-access/{clientId}/assignable-apis"
    ),
    "update_client_access_for_api": PocketIDOperation(
        "PUT", "/api/admin/apis/{id}/clients/{clientId}"
    ),
    "remove_client_access_for_api": PocketIDOperation(
        "DELETE", "/api/admin/apis/{id}/clients/{clientId}"
    ),
    "list_api_keys": PocketIDOperation("GET", "/api/api-keys"),
    "create_api_key": PocketIDOperation("POST", "/api/api-keys"),
    "revoke_api_key": PocketIDOperation("DELETE", "/api/api-keys/{id}"),
    "renew_api_key": PocketIDOperation("POST", "/api/api-keys/{id}/renew"),
    "list_apis": PocketIDOperation("GET", "/api/admin/apis"),
    "create_api": PocketIDOperation("POST", "/api/admin/apis"),
    "delete_api": PocketIDOperation("DELETE", "/api/admin/apis/{id}"),
    "get_api_by_id": PocketIDOperation("GET", "/api/admin/apis/{id}"),
    "update_api": PocketIDOperation("PUT", "/api/admin/apis/{id}"),
    "update_api_permissions": PocketIDOperation("PUT", "/api/admin/apis/{id}/permissions"),
    "list_public_application_configurations": PocketIDOperation(
        "GET", "/api/application-configuration"
    ),
    "update_application_configurations": PocketIDOperation(
        "PUT", "/api/admin/application-configuration"
    ),
    "list_all_application_configurations": PocketIDOperation(
        "GET", "/api/admin/application-configuration"
    ),
    "synchronize_ldap": PocketIDOperation("POST", "/api/admin/application-configuration/sync-ldap"),
    "send_test_email": PocketIDOperation("POST", "/api/admin/application-configuration/test-email"),
    "delete_background_image": PocketIDOperation(
        "DELETE", "/api/admin/application-assets/background"
    ),
    "delete_default_profile_picture_image": PocketIDOperation(
        "DELETE", "/api/admin/application-assets/default-profile-picture"
    ),
    "list_audit_logs": PocketIDOperation("GET", "/api/audit-logs"),
    "list_all_audit_logs": PocketIDOperation("GET", "/api/admin/audit-logs"),
    "list_client_names": PocketIDOperation("GET", "/api/admin/audit-logs/filters/client-names"),
    "list_users_with_ids": PocketIDOperation("GET", "/api/admin/audit-logs/filters/users"),
    "get_custom_claim_suggestions": PocketIDOperation(
        "GET", "/api/admin/custom-claims/suggestions"
    ),
    "update_custom_claims_for_a_user_group": PocketIDOperation(
        "PUT", "/api/admin/custom-claims/user-group/{userGroupId}"
    ),
    "update_custom_claims_for_a_user": PocketIDOperation(
        "PUT", "/api/admin/custom-claims/user/{userId}"
    ),
    "list_oidc_clients": PocketIDOperation("GET", "/api/admin/clients"),
    "create_oidc_client": PocketIDOperation("POST", "/api/admin/clients"),
    "delete_oidc_client": PocketIDOperation("DELETE", "/api/admin/clients/{id}"),
    "get_oidc_client": PocketIDOperation("GET", "/api/admin/clients/{id}"),
    "update_oidc_client": PocketIDOperation("PUT", "/api/admin/clients/{id}"),
    "update_allowed_user_groups": PocketIDOperation(
        "PUT", "/api/admin/clients/{id}/allowed-user-groups"
    ),
    "delete_client_logo": PocketIDOperation("DELETE", "/api/admin/clients/{id}/logo"),
    "preview_oidc_client_data_for_user": PocketIDOperation(
        "GET", "/api/admin/clients/{id}/preview/{userId}"
    ),
    "get_scim_service_provider": PocketIDOperation(
        "GET", "/api/admin/clients/{id}/scim-service-provider"
    ),
    "create_client_secret": PocketIDOperation("POST", "/api/admin/clients/{id}/secrets"),
    "introspect_oidc_tokens": PocketIDOperation("POST", "/api/oidc/introspect", "form"),
    "get_user_information": PocketIDOperation("GET", "/api/oidc/userinfo"),
    "list_authorized_clients_for_a_user": PocketIDOperation(
        "GET", "/api/admin/users/{id}/authorized-clients"
    ),
    "list_authorized_clients_for_current_user": PocketIDOperation(
        "GET", "/api/users/me/authorized-clients"
    ),
    "revoke_authorization_for_an_oidc_client": PocketIDOperation(
        "DELETE", "/api/users/me/authorized-clients/{clientId}"
    ),
    "list_accessible_oidc_clients_for_current_user": PocketIDOperation(
        "GET", "/api/users/me/clients"
    ),
    "request_one_time_access_email": PocketIDOperation("POST", "/api/one-time-access-email"),
    "exchange_one_time_access_token": PocketIDOperation("POST", "/api/one-time-access-token"),
    "create_scim_service_provider": PocketIDOperation("POST", "/api/admin/scim/service-provider"),
    "delete_scim_service_provider": PocketIDOperation(
        "DELETE", "/api/admin/scim/service-provider/{id}"
    ),
    "update_scim_service_provider": PocketIDOperation(
        "PUT", "/api/admin/scim/service-provider/{id}"
    ),
    "sync_scim_service_provider": PocketIDOperation(
        "POST", "/api/admin/scim/service-provider/{id}/sync"
    ),
    "sign_up": PocketIDOperation("POST", "/api/signup"),
    "list_signup_tokens": PocketIDOperation("GET", "/api/admin/signup-tokens"),
    "create_signup_token": PocketIDOperation("POST", "/api/admin/signup-tokens"),
    "delete_signup_token": PocketIDOperation("DELETE", "/api/admin/signup-tokens/{id}"),
    "sign_up_initial_admin_user": PocketIDOperation("POST", "/api/signup/setup"),
    "list_user_groups": PocketIDOperation("GET", "/api/admin/user-groups"),
    "create_user_group": PocketIDOperation("POST", "/api/admin/user-groups"),
    "delete_user_group": PocketIDOperation("DELETE", "/api/admin/user-groups/{id}"),
    "get_user_group_by_id": PocketIDOperation("GET", "/api/admin/user-groups/{id}"),
    "update_user_group": PocketIDOperation("PUT", "/api/admin/user-groups/{id}"),
    "update_allowed_oidc_clients": PocketIDOperation(
        "PUT", "/api/admin/user-groups/{id}/allowed-clients"
    ),
    "update_users_in_a_group": PocketIDOperation("PUT", "/api/admin/user-groups/{id}/users"),
    "list_users": PocketIDOperation("GET", "/api/admin/users"),
    "create_user": PocketIDOperation("POST", "/api/admin/users"),
    "delete_user": PocketIDOperation("DELETE", "/api/admin/users/{id}"),
    "get_user_by_id": PocketIDOperation("GET", "/api/admin/users/{id}"),
    "update_user": PocketIDOperation("PUT", "/api/admin/users/{id}"),
    "get_user_groups": PocketIDOperation("GET", "/api/admin/users/{id}/groups"),
    "request_one_time_access_email_admin": PocketIDOperation(
        "POST", "/api/admin/users/{id}/one-time-access-email"
    ),
    "create_one_time_access_token_for_user_admin": PocketIDOperation(
        "POST", "/api/admin/users/{id}/one-time-access-token"
    ),
    "reset_user_profile_picture": PocketIDOperation(
        "DELETE", "/api/admin/users/{id}/profile-picture"
    ),
    "update_user_groups": PocketIDOperation("PUT", "/api/admin/users/{id}/user-groups"),
    "list_user_passkeys": PocketIDOperation("GET", "/api/admin/users/{id}/webauthn-credentials"),
    "delete_user_passkey": PocketIDOperation(
        "DELETE", "/api/admin/users/{id}/webauthn-credentials/{credentialId}"
    ),
    "get_current_user": PocketIDOperation("GET", "/api/users/me"),
    "update_current_user": PocketIDOperation("PUT", "/api/users/me"),
    "reset_current_user_s_profile_picture": PocketIDOperation(
        "DELETE", "/api/users/me/profile-picture"
    ),
    "send_email_verification": PocketIDOperation("POST", "/api/users/me/send-email-verification"),
    "verify_email": PocketIDOperation("POST", "/api/users/me/verify-email"),
    "get_current_deployed_version_of_pocket_id": PocketIDOperation("GET", "/api/version/current"),
    "get_latest_available_version_of_pocket_id": PocketIDOperation("GET", "/api/version/latest"),
    "responds_to_healthchecks": PocketIDOperation("GET", "/healthz"),
}


async def call_operation(
    client: ServiceClient,
    operation_name: str,
    *,
    path_params: Mapping[str, str] | None = None,
    query: Mapping[str, Any] | None = None,
    body: Any = None,
    form: Mapping[str, str] | None = None,
) -> Any:
    """Call one documented Pocket ID operation after validating its route."""
    operation = OPERATIONS.get(operation_name)
    if operation is None:
        raise ValueError(f"Unknown Pocket ID operation: {operation_name}")
    if body is not None and form is not None:
        raise ValueError("Provide either body or form, not both.")
    if operation.encoding == "form":
        if body is not None:
            raise ValueError(f"{operation_name} requires form data, not a JSON body.")
    elif form is not None:
        raise ValueError(f"{operation_name} requires a JSON body, not form data.")

    values = dict(path_params or {})
    required = _path_parameter_names(operation.path)
    if set(values) != required:
        raise ValueError(
            f"{operation_name} requires path_params {sorted(required)}, got {sorted(values)}."
        )
    path = operation.path
    for name, value in values.items():
        path = path.replace(f"{{{name}}}", quote(value, safe=""))
    return await client.request(
        operation.method,
        path,
        params=query,
        json=body,
        data=form,
    )


class PocketIDOperationProvider(Provider):
    """Expose one MCP tool per documented non-binary Pocket ID operation."""

    def __init__(self, client_factory: ServiceClientFactory, auth: Any = None) -> None:
        super().__init__()
        self._tools = tuple(
            _make_operation_tool(name, operation, client_factory, auth)
            for name, operation in sorted(OPERATIONS.items())
        )

    async def _list_tools(self) -> Sequence[Tool]:
        return self._tools


def _make_operation_tool(
    operation_name: str,
    operation: PocketIDOperation,
    client_factory: ServiceClientFactory,
    auth: Any,
) -> Tool:
    async def execute(
        path_params: dict[str, str] | None = None,
        query: dict[str, Any] | None = None,
        body: Any = None,
        form: dict[str, str] | None = None,
    ) -> Any:
        return await call_operation(
            client_factory(),
            operation_name,
            path_params=path_params,
            query=query,
            body=body,
            form=form,
        )

    tool_name = f"pocket_id_{operation_name}"
    execute.__name__ = tool_name
    description = (
        f"Pocket ID {operation.method} {operation.path}. "
        f"Use {'form' if operation.encoding == 'form' else 'JSON'} request data."
    )
    if operation_name == "list_users":
        description += " Use pagination.totalItems for the user count, not the page length."
    return Tool.from_function(
        execute,
        name=tool_name,
        description=description,
        annotations=api_operation_annotations(operation.method),
        auth=auth,
    )


def _path_parameter_names(path: str) -> set[str]:
    return {segment[1:-1] for segment in path.split("/") if segment.startswith("{")}
