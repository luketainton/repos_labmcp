# Services and tools

## Exposed tools

Gitea:

- `gitea_list_repositories`
- `gitea_get_repository`
- `gitea_list_issues`
- `gitea_create_issue`
- one individually discoverable `gitea_*` tool for every supported Gitea Swagger operation

Pocket ID:

- `pocket_id_openid_configuration`
- `pocket_id_health`
- one individually discoverable `pocket_id_*` tool for every supported Pocket ID operation
- `labmcp_get_version`

n8n:

- one individually discoverable `n8n_*` tool for every supported operation in n8n's OpenAPI document

Meraki:

- one individually discoverable `meraki_*` tool for every supported operation in Meraki's OpenAPI document

Pangolin:

- one individually discoverable `pangolin_*` tool for every supported operation in Pangolin's OpenAPI document

Shlink:

- one individually discoverable `shlink_*` tool for every documented REST management operation, including short URLs, redirect rules, tags, visits, domains, Mercure info, and health

Pushover:

- `pushover_send_notification`

Action1:

- individually discoverable `action1_*` tools for endpoint inventory and groups, patching, reports, vulnerabilities, automations, and scripts.

FreeITSM:

- one individually discoverable `freeitsm_*` tool for each supported JSON operation in the FreeITSM OpenAPI document, including tickets, assets, problems, changes, knowledge, tasks, CMDB, contracts, suppliers, domains, projects, calendar, software, workflows, and reference data.

Configure `FREEITSM_URL` as the FreeITSM origin (default example: `https://itsm.tainton.uk`), `FREEITSM_API_PATH` (default: `/api/v1`), and `FREEITSM_API_KEY` with an API key created in FreeITSM. The key is sent server-side as `Authorization: Bearer ...`. The API key's permissions and company scope are enforced by FreeITSM. FreeITSM publishes its OpenAPI document at `<FREEITSM_URL><FREEITSM_API_PATH>/openapi.json`; LabMCP loads and caches the operation catalogue during tool discovery. Operations accept `path_params`, `query`, and JSON `body` arguments. The published document currently contains 246 JSON operations and no binary or form uploads.

Action1 tools authenticate with API credentials. Configure both `ACTION1_CLIENT_ID` and `ACTION1_CLIENT_SECRET`; LabMCP posts them as form data to `/oauth2/token`, caches the returned bearer token until shortly before expiry, and uses it for API calls. Set `ACTION1_URL` to the matching regional endpoint; it defaults to `https://app.action1.com/api/3.0`.

Pocket ID API requests use the documented `X-API-KEY` header. OIDC discovery and health checks do not require a key. Each supported JSON/form endpoint is exposed as its own tool, including user, group, OIDC client, API key, custom claim, SCIM, and administrative operations. Binary image upload/download endpoints are excluded because they need an MCP attachment interface.

The Pocket ID catalogue targets v3. Most tool names remain unchanged; administrative calls now use `/api/admin/*` and self-service tools still use the account routes. `pocket_id_get_client_api_access` now lists the APIs a client may access. Use `pocket_id_update_client_access_for_api` or `pocket_id_remove_client_access_for_api` instead of the old bulk update, specifying both the API `id` and `clientId`. The legacy `pocket_id_get_client_metadata` is no longer exposed. `pocket_id_exchange_one_time_access_token` takes a JSON body with a `token` field instead of a path argument. Use `clientIds` in the JSON body for `pocket_id_update_allowed_oidc_clients`.

Set `POCKET_ID_URL` to the Pocket ID origin, without an `/api` suffix. Verify that the configured v3 API key has the permissions for the tools you use, such as Users · Read to list users. The default `POCKET_ID_HEALTH_PATH` is `/healthz`; remove or update any deployment override still pointing to `/api/health`. After deploying, refresh the tool list in any client that caches it.

Gitea's tools are generated from `<GITEA_URL>/swagger.v1.json` and cached when the server first serves tool discovery. This exposes the documented non-binary operations for the running Gitea version as individual `gitea_*` tools. Restart labmcp after a Gitea upgrade to rebuild the catalogue. The Gitea token is supplied using Gitea's `Authorization: token ...` scheme.

n8n's tools are generated from `<N8N_URL><N8N_API_PATH>/openapi.yml` (default path: `/api/v1`) and cached when the server first serves tool discovery. The n8n API key is supplied using the `X-N8N-API-KEY` header. Operations accept `path_params`, `query`, and either `body` or `form` arguments.

Meraki's tools are generated from the `MERAKI_OPENAPI_URL` document (default: the upstream [Meraki OpenAPI repository](https://github.com/meraki/openapi)) and cached when the server first serves tool discovery. Configure `MERAKI_URL` as the Dashboard API origin (default: `https://api.meraki.com`), `MERAKI_API_PATH` (default: `/api/v1`), and `MERAKI_DASHBOARD_API_KEY`. The key stays server-side and is sent using standard `Authorization: Bearer ...` authentication. Operations accept `path_params`, `query`, and either `body` or `form` arguments; binary upload/download operations are excluded.

Pangolin's tools are generated from `<PANGOLIN_URL><PANGOLIN_API_PATH>/openapi.json` (default path: `/v1`) and cached when the server first serves tool discovery. Configure `PANGOLIN_URL` as the API origin (for Pangolin Cloud, `https://api.pangolin.net`) and `PANGOLIN_API_KEY` with a scoped Integration API key. Pangolin uses `Authorization: Bearer ...`; operations accept `path_params`, `query`, and either `body` or `form` arguments.

Shlink tools use `<SHLINK_URL>/rest/v<SHLINK_API_VERSION>` (default version: `3`) and the documented `X-Api-Key` header. Configure `SHLINK_URL` as the server root and `SHLINK_API_KEY` with an API key generated by Shlink. Operations accept `path_params`, `query`, and JSON `body` arguments. Public short-link redirect and tracking endpoints are intentionally excluded.

Pushover sends notifications through its documented Message API. Set `PUSHOVER_APP_TOKEN` and `PUSHOVER_USER_KEY` as environment variables; both are kept server-side and are never tool arguments or audit-log contents. `PUSHOVER_API_URL` defaults to `https://api.pushover.net` and is mainly useful for testing or a compatible proxy. The tool accepts a required message plus optional title, device, priority, sound, URL, URL title, HTML flag, timestamp, TTL, and emergency retry/expiry settings.

## Grafana (optional)

LabMCP calls the [Grafana HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/)
directly. No sidecar or external MCP service is required. The dedicated `/grafana/` route
covers dashboard and folder management, data sources, Prometheus/Mimir and Loki queries,
Grafana-managed alerting and silences, annotations, library panels and more. Some
operations require additional service-account permissions. This is not a clone of
the official MCP catalogue: cloud-only tools, UI helpers and arbitrary proxy paths
are not exposed. Legacy API routes used here remain supported on Grafana 13.

1. Set `GRAFANA_URL` to Grafana's base URL as reachable from the LabMCP runtime
   (for example `http://grafana:3000` on a private Docker network). Use a trusted
   private route or verified HTTPS. If the public URL redirects to an interactive
   login, use an internal API route; do not turn off authentication on the dashboard.
2. Inject a dedicated `GRAFANA_SERVICE_ACCOUNT_TOKEN` into LabMCP through your secret
   store. The service account's Grafana permissions control which reads and writes
   succeed. Do not grant more privileges than needed or send the token in chat.
3. Add a `grafana` entry for trusted operators to the existing
   `MCP_SERVICE_GROUPS` or `MCP_SERVICE_SCOPES` map. Keep the other entries.
   Grafana tools are not available on the aggregate `/mcp` endpoint. If using
   JWT mode, register the exact `/grafana/` audience in the issuer.
4. Connect the client to LabMCP's `/grafana/` and sign in with Pocket ID.
   Verify `grafana_list_datasources` before trying queries or writes. Audit entries
   record caller and tool name but redact Grafana arguments and output.

Both URL and token are required to mount the endpoint. Remove either value and
restart LabMCP to disable it. Dashboard and alert writes can alter live monitoring;
use the review and confirmation controls of the client.
