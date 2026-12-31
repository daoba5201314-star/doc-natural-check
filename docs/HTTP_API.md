# Hosted API and remote MCP

The audit core remains dependency-free. The hosted HTTP and MCP adapters are optional server components; install their dependencies only on the hosted service.

## HTTP API

- `GET /healthz`: public health check.
- `GET /v1/capabilities`: public supported-format and limit declaration.
- `POST /v1/audits?mode=report`: authenticated multipart upload. Send `Authorization: Bearer <token>` and a multipart field named `file`.

## Remote MCP

The service exposes a Streamable HTTP MCP endpoint at `https://<your-service-host>/mcp`.

The first tool is `audit_document`:

- `filename`: display filename, not a path.
- `content_base64`: standard Base64 encoding of the uploaded file bytes.
- `mode`: `academic`, `report`, or `casual`.

The MCP adapter accepts no URL, local path, shell command, or custom rule path. Documents are limited to 20 MiB, audited with the shared core, and temporary files are deleted before the tool returns. The tool returns the structured report and limitations.

MCP requests require the same `Authorization: Bearer <token>` header as the HTTP audit endpoint. Missing server configuration fails closed. DNS-rebinding protection is enabled. `MCP_ALLOWED_HOSTS` is a comma-separated exact host allowlist. The Render Blueprint includes the initial service hostname. Add the exact custom host (including `:*`) before using a custom domain.

The MCP SDK session manager is started by the host FastAPI lifespan. The mounted MCP app is registered after the normal API routes so it does not shadow `/healthz` or `/v1/*`.

## Local maintainer setup

```bash
python -m venv .venv
# Activate the virtual environment, then:
pip install -r requirements-api.txt
# Set DOC_NATURAL_CHECK_API_TOKEN to a long random secret.
uvicorn api.app:app --host 127.0.0.1 --port 8000
```

Configure an MCP client to connect to `/mcp` and send the bearer token in its HTTP Authorization header. Do not paste service tokens into public Skill files, source code, issue reports, or screenshots.

## Private beta web upload

The root page `/` serves a minimal, dependency-free upload interface for
invited testers. It asks for the current Bearer Token at request time and
sends it only in the `Authorization` header. The page does not save the token
to browser storage. It supports the same file types and 20 MiB limit as the
HTTP API.

This is a private beta interface, not public self-service registration:
- testers must receive a token through a private channel;
- the current server token is shared by the beta environment;
- do not publish the token in a Skill or give it to unknown users;
- per-user accounts, revocation, quotas, and durable rate limiting are not
  implemented yet.

## Render Blueprint

The repository includes `render.yaml` for a free Singapore Web Service. Create the service from the repository Blueprint and set `DOC_NATURAL_CHECK_API_TOKEN` as a secret environment variable when prompted. Do not expose audit endpoints before setting a strong random token.

Render free instances can sleep and have ephemeral filesystems. This MVP does not persist uploads or reports. It is for controlled development and testing, not a production promise. Before inviting public users, add durable abuse controls, request-rate limits, observability, privacy/retention disclosures, and a production capacity review.

## Security boundary

The API and MCP adapter do not accept arbitrary URLs, local paths, shell commands, or custom rule-file paths. They do not store audit reports for later retrieval. They do not log document content. This is a baseline, not a complete security audit.
