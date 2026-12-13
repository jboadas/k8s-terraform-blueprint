.PHONY: install test lint fmt up down tf-init tf-fmt tf-validate tf-plan tf-apply tf-destroy kind-up kind-down k8s-deploy k8s-down smoke

install:
	python -m pip install -e ".[dev]"

test:
	pytest -q

lint:
	ruff check .
	ruff format --check .
	terraform -chdir=infra/terraform/localstack fmt -check

fmt:
	ruff format .
	terraform -chdir=infra/terraform/localstack fmt

up:
	docker compose up -d --build --wait

down:
	docker compose down -v

tf-init:
	terraform -chdir=infra/terraform/localstack init

tf-fmt:
	terraform -chdir=infra/terraform/localstack fmt -check

tf-validate:
	terraform -chdir=infra/terraform/localstack validate

tf-plan:
	terraform -chdir=infra/terraform/localstack plan -out=tfplan

tf-apply:
	terraform -chdir=infra/terraform/localstack apply -auto-approve

tf-destroy:
	terraform -chdir=infra/terraform/localstack destroy -auto-approve

kind-up:
	kind create cluster --config infra/k8s/kind-config.yaml --name blueprint
	kind load docker-image blueprint-app:dev --name blueprint

kind-down:
	kind delete cluster --name blueprint

k8s-deploy:
	kubectl apply -f infra/k8s/local/
	helm upgrade --install blueprint charts/app \
		--set image.repository=blueprint-app \
		--set image.tag=dev \
		--wait --timeout 5m
	kubectl rollout status deployment/app --timeout=180s

k8s-down:
	helm uninstall blueprint || true
	kubectl delete -f infra/k8s/local/ --ignore-not-found

smoke:
	kubectl port-forward svc/app 8080:80 >/tmp/blueprint-port-forward.log 2>&1 &
	sleep 3
	python scripts/smoke.py --base-url http://127.0.0.1:8080
