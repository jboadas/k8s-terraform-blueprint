# AGENTS.md

Instructions for agents working in `k8s-terraform-blueprint`.

## Purpose

A reproducible local platform lab: Terraform against LocalStack (S3, DynamoDB,
SQS), a kind cluster, a Helm chart for FastAPI + PostgreSQL + Redis, and smoke
tests in CI. Not EKS, not RDS, not production Kubernetes.

## Commands (verified)

```bash
make install        # pip install -e ".[dev]"
make test           # unit tests, no Docker
make lint           # ruff + terraform fmt -check
make up             # docker compose (LocalStack + Postgres + Redis + app)
make down           # remove Compose volumes
make tf-init        # terraform init
make tf-fmt         # terraform fmt -check
make tf-validate    # terraform validate
make tf-plan        # terraform plan
make tf-apply       # terraform apply -auto-approve
make tf-destroy     # terraform destroy -auto-approve
make kind-up        # create kind cluster + load blueprint-app:dev
make kind-down      # delete kind cluster
make k8s-deploy     # apply local manifests + Helm release
make k8s-down       # uninstall Helm + delete manifests
make smoke          # port-forward + scripts/smoke.py
```

Terraform CI uses a LocalStack service container. Kubernetes CI uses kind,
Helm and a loaded Docker image.

## Environment

App (`APP_` prefix):

| Variable | Default / meaning |
|---|---|
| `APP_DATABASE_URL` | `postgresql://blueprint:blueprint@localhost:5432/blueprint` |
| `APP_REDIS_URL` | `redis://localhost:6379/0` |
| `APP_INITIALIZE_SCHEMA` | `true` |
| `APP_SECRET` | lab-only dummy value; never a real secret |

Terraform (`TF_VAR_` or `terraform.tfvars`): `aws_region`,
`localstack_endpoint`, `name_prefix`, `environment`. LocalStack credentials are
the literal `test`/`test`; there are no real AWS keys.

## Invariants

- Terraform resources are `blueprint-<env>-{assets,items,jobs}`. Do not rename
  them without updating outputs and tests.
- The AWS provider points at LocalStack with dummy credentials, path-style S3 and
  validation skips. Never point it at a real AWS account.
- The Helm chart keeps 2 replicas, readiness/liveness probes, resource requests/
  limits, ConfigMap/Secret and the init containers waiting for Postgres/Redis.
- Postgres and Redis are single-replica local manifests with PVCs. Do not present
  them as HA or managed services.
- No EKS, RDS, IRSA, remote state, TLS, ingress or multi-environment promotion.
- Do not commit `.terraform/`, state, real credentials or kubeconfigs.

## Validation before commit

```bash
make lint
make test
docker compose config -q
```

For the full path, also run `make tf-validate`, `helm lint charts/app` and the
Kubernetes CI job.

## Contract and layout

- App API and Terraform outputs: `docs/api.md`.
- `src/blueprint_app/` — FastAPI + Postgres + Redis demo.
- `charts/app/` — Helm chart.
- `infra/terraform/localstack/` — Terraform.
- `infra/k8s/` — kind config and local Postgres/Redis manifests.
- `scripts/smoke.py`, `tests/unit/`.
