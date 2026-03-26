#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
CLUSTER="gateway"
NS="gateway"

# Loadgen sender key (pre-generated, address: 0xdfdf770420843e08ee9FcD9517aa612aD008c827)
SENDER_KEY="0x4be83440df7ca01d74537d248821b8123ed84438c008fd42b6dac799c9836fd4"

# Create Kind cluster
if kind get clusters 2>/dev/null | grep -q "^${CLUSTER}$"; then
    echo "Cluster '${CLUSTER}' exists."
else
    echo "Creating cluster..."
    kind create cluster --config "${ROOT}/kind-config.yaml"
fi
kubectl wait --for=condition=Ready nodes --all --timeout=60s

# Namespace
kubectl create namespace "${NS}" --dry-run=client -o yaml | kubectl apply -f -

# Build and load image
docker build -t gateway-loadgen:local "${ROOT}/loadgen"
kind load docker-image gateway-loadgen:local --name "${CLUSTER}"

# Helm repos
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts 2>/dev/null || true
helm repo add grafana https://grafana.github.io/helm-charts 2>/dev/null || true
helm repo update >/dev/null

# Deploy
helm upgrade --install geth "${ROOT}/charts/geth" -n "${NS}" --wait --timeout 120s
helm upgrade --install observability "${ROOT}/charts/observability" -n "${NS}" --wait --timeout 300s
helm upgrade --install loadgen "${ROOT}/charts/loadgen" -n "${NS}" \
    --set senderPrivateKey="${SENDER_KEY}" \
    --wait --timeout 120s

echo ""
echo "Done. Grafana: http://localhost:30300"
echo "Pods: kubectl get pods -n ${NS}"
