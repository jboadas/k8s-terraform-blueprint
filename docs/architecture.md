# Architecture

## Two independent halves

Terraform and Kubernetes are intentionally decoupled:

1. **Terraform** creates AWS-shaped resources in LocalStack: an S3 bucket, a
   DynamoDB table and an SQS queue. It exists to show provider configuration,
   endpoint overrides, resource dependencies, outputs and a clean destroy.
2. **Helm** deploys the application. Postgres and Redis are plain manifests, not
   subcharts, because the point is to show the objects (PVC, probes, Service)
   rather than hide them behind a dependency.

Nothing in the chart consumes Terraform outputs. Wiring the bucket/queue into the
app would be the next step, but it would also imply a cloud path this lab does
not have.

## Terraform layout

```
infra/terraform/localstack/
├── versions.tf   Terraform and provider constraints
├── providers.tf  AWS provider with LocalStack endpoints and dummy credentials
├── variables.tf  region, endpoint, name prefix, environment
├── main.tf       S3 bucket, DynamoDB table, SQS queue
├── outputs.tf    bucket name, table name, queue URL, endpoint
└── terraform.tfvars.example
```

The provider skips credential validation, metadata lookups, region validation
and account-ID lookup, and forces path-style S3. Without those flags the AWS
provider tries to reach the real AWS control plane before LocalStack answers.

`terraform plan -detailed-exitcode` after `apply` is the drift check: exit code 0
means no changes, 2 means drift.

## Kubernetes layout

```
infra/k8s/
├── kind-config.yaml      single control-plane cluster
└── local/
    ├── postgres.yaml     PVC + Deployment + Service
    └── redis.yaml        PVC + Deployment + Service
charts/app/
├── values.yaml
└── templates/
    ├── deployment.yaml  2 replicas, probes, resources, initContainers
    ├── service.yaml
    ├── configmap.yaml   DATABASE_URL and REDIS_URL
    ├── secret.yaml      dummy APP_SECRET
    └── tests/           helm test pod
```

### Why init containers

The app starts before Postgres and Redis are guaranteed ready in a fresh kind
cluster. Two busybox init containers wait for TCP `5432` and `6379`. The app also
retries schema creation during startup, so a slow database does not crash the
process.

### Probes

- **Readiness** calls `/health`, which checks both Postgres and Redis. A pod
  with a broken dependency is removed from the Service.
- **Liveness** uses the same endpoint. This is a lab simplification: in
  production, a dependency outage would usually not restart the app. It is
  useful here because it makes a broken dependency visible in `kubectl`.

### Security context

The container runs as UID 1000, drops capabilities, disallows privilege
escalation and uses a read-only root filesystem with an `emptyDir` at `/tmp`.
This is a small, real hardening step, not a production security posture.

## CI

Two jobs isolate unrelated failures:

- **terraform**: LocalStack service container; `fmt`, `init`, `validate`, `plan`,
  `apply`, output assertions, drift check, `destroy`.
- **k8s**: build image, create kind cluster, load image, apply Postgres/Redis,
  wait for rollouts, `helm lint`, `helm template`, `helm upgrade --install`, wait
  for the app, port-forward, run the smoke script.

The unit tests run on Python 3.11–3.13 and need no Docker.

## Out of scope

- EKS, RDS, IAM roles for service accounts, IRSA.
- Terraform remote state, workspaces and multi-environment promotion.
- Ingress, TLS, cert-manager, external-secrets, NetworkPolicy.
- Autoscaling, PodDisruptionBudgets, backups and disaster recovery.
