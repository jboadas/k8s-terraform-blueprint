# k8s-terraform-blueprint

Reference implementation of a reproducible local platform: **Terraform against
LocalStack** for AWS-shaped resources, a **kind** cluster, a **Helm** chart for a
FastAPI service, and local PostgreSQL and Redis manifests with smoke tests in CI.

> **This is a lab, not production.** There is no AWS account, EKS, RDS, HA,
> autoscaling, TLS, secrets manager or multi-environment setup. The README says
> so explicitly; the repository never claims production Kubernetes or RDS.

## What it shows

- **Terraform**: S3 bucket, DynamoDB table and SQS queue against LocalStack, with
  pinned provider, dummy credentials, `fmt`/`validate`/`plan`/`apply`/`destroy`
  and outputs.
- **kind + Helm**: a two-replica Deployment with readiness/liveness probes,
  resource requests and limits, ConfigMap and Secret, and a Service.
- **PostgreSQL and Redis**: local Deployments with PVCs and health checks, no
  external charts and no managed services.
- **Smoke test**: `/health`, a Postgres write/read roundtrip and a Redis
  write/read roundtrip, run through a port-forward in CI.
- **Two isolated CI jobs**: Terraform (with a LocalStack service container) and
  Kubernetes (kind + Helm), so one failure does not hide the other.

## Architecture

```mermaid
flowchart LR
    subgraph LocalStack
        S3[S3 bucket]
        DDB[DynamoDB table]
        SQS[SQS queue]
    end

    TF[Terraform] --> LocalStack

    subgraph kind cluster
        App[FastAPI Deployment<br/>2 replicas + probes]
        Pg[(PostgreSQL<br/>PVC)]
        Redis[(Redis<br/>PVC)]
        Svc[Service :80] --> App
        App --> Pg
        App --> Redis
    end

    Helm[Helm chart] --> App
    Helm --> Svc
    Smoke[smoke.py] --> Svc
```

Terraform and Kubernetes are deliberately separate: Terraform owns the
AWS-shaped resources in LocalStack; Helm owns the application; Postgres and Redis
are plain manifests applied before Helm.

## Quickstart

### 1. Local stack (app + Postgres + Redis + LocalStack)

```bash
cp .env.example .env 2>/dev/null || true
docker compose up -d --build --wait
curl http://localhost:8000/health
```

### 2. Terraform against LocalStack

```bash
cd infra/terraform/localstack
terraform init
terraform plan
terraform apply -auto-approve
terraform output
terraform destroy -auto-approve
```

`terraform.tfvars.example` documents the endpoint and name prefix. Credentials
are the literal `test`/`test` values LocalStack expects; there are no real keys.

### 3. kind + Helm

```bash
docker build -t blueprint-app:dev .
kind create cluster --config infra/k8s/kind-config.yaml --name blueprint
kind load docker-image blueprint-app:dev --name blueprint

kubectl apply -f infra/k8s/local/
kubectl wait --for=condition=available deployment/postgres deployment/redis --timeout=180s

helm upgrade --install blueprint charts/app \
  --set image.repository=blueprint-app \
  --set image.tag=dev \
  --wait --timeout 5m

kubectl port-forward svc/app 8080:80 &
python scripts/smoke.py --base-url http://127.0.0.1:8080
```

`make k8s-deploy` and `make smoke` wrap the last steps.

## Endpoints

| Method | Path          | Purpose |
|--------|---------------|---------|
| GET    | `/health`     | PostgreSQL `SELECT 1` + Redis `PING`; 503 if either fails |
| POST   | `/items`      | Insert an item into PostgreSQL |
| GET    | `/items`      | List the 50 most recent items |
| GET    | `/items/{id}` | Read one item |
| POST   | `/cache`      | Redis SET/GET roundtrip |
| GET    | `/cache/ping` | Redis latency check |

## Tests

- **Unit** (no Docker): health success and 503 paths, item validation, create /
  list / get / 404, Redis roundtrip, settings defaults.
- **Terraform CI**: `fmt -check`, `init`, `validate`, `plan`, `apply`, outputs,
  `plan -detailed-exitcode` (no drift) and `destroy`.
- **Kubernetes CI**: `helm lint`, `helm template`, image build, `kind load`,
  Postgres/Redis rollout, `helm upgrade --install`, app rollout and `smoke.py`.

```bash
make test       # unit tests
make lint       # ruff + terraform fmt
```

## Layout

```
src/blueprint_app/          FastAPI app (PostgreSQL + Redis)
charts/app/                 Helm chart with probes, ConfigMap and Secret
infra/terraform/localstack/ Terraform for S3, DynamoDB and SQS
infra/k8s/kind-config.yaml  kind cluster definition
infra/k8s/local/            PostgreSQL and Redis manifests + PVCs
scripts/smoke.py            health, Postgres and Redis smoke test
tests/unit/                 no Docker required
```

## Limits: this is not EKS or RDS

- **No AWS.** LocalStack emulates S3, DynamoDB and SQS. The provider uses dummy
  credentials and local endpoints. There is no real account, IAM policy or bill.
- **No EKS or RDS.** The cluster is kind (Kubernetes in Docker) and the database
  is a single PostgreSQL pod with a local PVC. No managed control plane, no
  Multi-AZ, no backups, no failover.
- **No production Kubernetes.** One node, no autoscaling, no ingress/TLS, no
  network policies, no service mesh, no PodDisruptionBudget, no secrets manager.
- **No HA.** Both Postgres and Redis are single replicas; the app runs two
  replicas but the data layer does not.
- **No Terraform remote state.** State is local and ephemeral in CI.
- **Lab evidence only.** This repository demonstrates wiring and validation; it
  is not professional Terraform, EKS or RDS experience.

## License

MIT

## Agent-readable layer

- [AGENTS.md](AGENTS.md) — commands, env vars, invariants.
- [llms.txt](llms.txt) — compact index for agents.
- [docs/api.md](docs/api.md) — app API, Terraform outputs and Kubernetes objects.
- [docs/architecture.md](docs/architecture.md) — platform flow and limits.
