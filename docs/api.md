# API and outputs contract

## App API

Base URL in Compose: `http://localhost:8000`; in Kubernetes the Service `app`
port 80 forwards to container port 8000. No authentication.

### `GET /health`

Checks PostgreSQL `SELECT 1` and Redis `PING`.

`200`:

```json
{"status": "ok", "database": "ok", "redis": "ok"}
```

`503` when either dependency fails:

```json
{"detail": "database unavailable: ..."}
```

```json
{"detail": "redis unavailable: ..."}
```

### `POST /items`

```json
{"name": "smoke-item"}
```

`201`:

```json
{"id": 1, "name": "smoke-item", "created_at": "2026-12-13T15:00:00Z"}
```

`422` for `name` empty or longer than 120 chars.

### `GET /items`

`200` with the 50 most recent items:

```json
[{"id": 1, "name": "smoke-item", "created_at": "2026-12-13T15:00:00Z"}]
```

### `GET /items/{item_id}`

`200` with one item. `404`:

```json
{"detail": "item not found"}
```

`422` when `item_id` is not an integer.

### `POST /cache`

Redis SET/GET roundtrip.

```json
{"key": "smoke:...", "value": "ok"}
```

### `GET /cache/ping`

```json
{"pong": true, "latency_ms": 0.42}
```

`503` when Redis is unavailable.

## Terraform outputs

After `terraform apply` in `infra/terraform/localstack`:

| Output | Meaning |
|---|---|
| `bucket_name` | S3 assets bucket, e.g. `blueprint-local-assets` |
| `table_name` | DynamoDB table, e.g. `blueprint-local-items` |
| `queue_url` | SQS jobs queue URL |
| `localstack_endpoint` | Provider endpoint, e.g. `http://localhost:4566` |

The API does not consume these outputs; Terraform and Helm are intentionally
separate in this lab.

## Kubernetes objects

- Deployment `app` with 2 replicas, readiness/liveness on `/health`, resources
  and init containers waiting for `postgres:5432` and `redis:6379`.
- Service `app` (ClusterIP, port 80 → 8000).
- ConfigMap `app-config` (`APP_DATABASE_URL`, `APP_REDIS_URL`,
  `APP_INITIALIZE_SCHEMA`) and Secret `app-secret` (`APP_SECRET`, dummy).
- Postgres/Redis Deployments and Services with PVCs in `infra/k8s/local/`.

## Out of scope

No auth, TLS, ingress, autoscaling, HA, real AWS, EKS, RDS or remote Terraform
state. The service exposes `200`, `201`, `404`, `422` and `503`; it does not use
`409`.
