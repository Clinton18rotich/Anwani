# Anwani API Client Configuration

**Status:** Initial environment-backed client registry for controlled development and integration. It is not a complete production credential-management service.

## Client record

Set `ANWANI_API_CLIENTS_JSON` to a JSON array. Store only SHA-256 token digests in this configuration:

```json
[
  {
    "client_id": "farmdirect",
    "token_sha256": "<64-character SHA-256 digest>",
    "scopes": ["geography:counties:read"],
    "active": true
  },
  {
    "client_id": "farmdirect-logistics",
    "token_sha256": "<a different 64-character SHA-256 digest>",
    "scopes": ["geography:counties:read"],
    "active": true
  }
]
```

Each client ID and token digest must be unique. Supported scope names are:

- `geography:counties:read`
- `geography:admin-units:read` (reserved until those endpoints are implemented)
- `geography:places:read` (reserved)
- `geography:spatial:read` (reserved)
- `geography:sources:read` (reserved)

Only `geography:counties:read` is currently authorised by an implemented data endpoint. Assigning a reserved scope does not make a planned endpoint available.

## Generate and configure a client token

Generate a high-entropy token in a private operator environment, calculate its digest, and transfer the raw token to the authorised client through a separate secure channel. For example:

```sh
python -c 'import secrets; print(secrets.token_urlsafe(48))'
```

Calculate the SHA-256 digest without placing the raw token in shell history or logs. Use a protected secret manager or a short-lived private input mechanism; do not commit either the token or the client configuration containing sensitive deployment details.

The client sends:

```
Authorization: Bearer <raw-client-token>
```

Anwani hashes the supplied token and compares it with the configured digest. Raw tokens are never stored by the application.

## Disable a client

Set that client's `active` field to `false` and restart the service after the protected configuration update. The disabled credential receives HTTP 403 with `CLIENT_NOT_ACTIVE`.

## Current limitations

- Configuration is loaded at process startup; there is no public credential-issuance, rotation or revocation API.
- Updates require a protected configuration deployment and service restart.
- The current request limiter is process-local; production needs a shared distributed limiter and edge/network abuse protection.
- The built-in WSGI server is for local development only. Production requires a hardened WSGI deployment, TLS, secret management, monitoring and operational access controls.
- Client IDs and scopes isolate access logically, but do not make unverified geographical data authoritative or grant redistribution rights.
