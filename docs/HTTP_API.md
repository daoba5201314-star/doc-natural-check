# Hosted API: local development and Render

The audit core remains dependency-free. The hosted HTTP adapter has separate
dependencies listed in `requirements-api.txt`.

## Local maintainer setup

```bash
python -m venv .venv
# Activate the virtual environment, then:
pip install -r requirements-api.txt
# Set a long random token in DOC_NATURAL_CHECK_API_TOKEN.
uvicorn api.app:app --host 127.0.0.1 --port 8000
```

- `GET /healthz`: public health check.
- `GET /v1/capabilities`: public supported-format and limit declaration.
- `POST /v1/audits?mode=report`: authenticated multipart upload; send
  `Authorization: Bearer <token>` and a multipart field named `file`.

The audit endpoint requires `DOC_NATURAL_CHECK_API_TOKEN`. If the variable is
missing, audit requests fail closed with HTTP 503. Never commit the token or
place it in a Skill file. Use a different token for each environment.

The current upload limit is 20 MiB. Office ZIP containers are checked for
entry-count, expanded-size, compression-ratio, encrypted-entry, and unsafe
member-path limits. Temporary uploads are deleted in a `finally` block after
the audit. The original filename is treated as display text only and is never
used as a filesystem path.

## Render Blueprint

The repository includes `render.yaml` for a free Singapore Web Service.
Create the service from the repository Blueprint and set
`DOC_NATURAL_CHECK_API_TOKEN` as a secret environment variable when prompted.
Do not expose the audit endpoint before setting a strong random token.

Render free instances can sleep and have ephemeral filesystems. This MVP does
not persist uploads or reports. It is for controlled development and testing,
not a production promise. Before inviting public users, add durable abuse
controls, request-rate limits, observability, privacy/retention disclosures,
and a production capacity review.

## Security boundary

The API does not accept arbitrary URLs, local paths, shell commands, or custom
rule-file paths. It does not store audit reports for later retrieval. It does
not log document content. This is a baseline, not a complete security audit.
