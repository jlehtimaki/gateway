# Ethereum Devnet Gateway

Single-node Ethereum devnet (Geth `--dev`) on Kubernetes with a Python load generator and Grafana observability.

## Architecture

```
┌─────────────────────────────────────────────────────┐
│  Kind Cluster                                       │
│                                                     │
│  ┌──────────┐  JSON-RPC   ┌───────────────────┐    │
│  │ Loadgen  │────────────▶│  Geth (--dev)     │    │
│  │ :8000    │             │  :8545  :6060      │    │
│  └────┬─────┘             │  PVC: 10Gi         │    │
│       │ /metrics          └─────────┬──────────┘    │
│       ▼                        /metrics│             │
│  ┌──────────────────────────────────▼──┐            │
│  │           Prometheus                │            │
│  └──────────────────┬──────────────────┘            │
│                     ▼                               │
│  ┌──────────────────────────────────────┐           │
│  │        Grafana (:30300)              │           │
│  └──────────────────────────────────────┘           │
└─────────────────────────────────────────────────────┘
```

**Components:**

- **Geth** — Ethereum execution client in `--dev` mode with 6-second block interval. Uses the upstream [ethpandaops/geth](https://github.com/ethpandaops/ethereum-helm-charts) Helm chart. State persists via PVC.
- **Load generator** — Python async app (web3.py + asyncio) that sends transactions at configurable TPS and exposes Prometheus metrics.
- **Prometheus** — Scrapes both Geth native metrics and load generator metrics.
- **Grafana** — Dashboard auto-provisioned with 12 panels covering TPS, RPS, MGas/s, latency, and failure rates.

## Prerequisites

- Docker
- [Kind](https://kind.sigs.k8s.io/)
- kubectl
- Helm 3

## Quick Start

```bash
./scripts/setup.sh
```

This creates a Kind cluster, builds the load generator image, and deploys all components. Takes ~3 minutes.

**Grafana:** http://localhost:30300 (admin/admin)

## Verify Block Production (6s interval)

```bash
kubectl port-forward -n gateway svc/devnet-el 8545:8545 &

# Get two consecutive block timestamps
BLOCK=$(curl -s -X POST localhost:8545 -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","method":"eth_blockNumber","params":[],"id":1}' | python3 -c "import sys,json; print(int(json.load(sys.stdin)['result'],16))")

for B in $((BLOCK-1)) $BLOCK; do
  curl -s -X POST localhost:8545 -H 'Content-Type: application/json' \
    -d "{\"jsonrpc\":\"2.0\",\"method\":\"eth_getBlockByNumber\",\"params\":[\"$(printf '0x%x' $B)\",false],\"id\":1}" \
    | python3 -c "import sys,json; r=json.load(sys.stdin)['result']; print(f'Block {int(r[\"number\"],16)}: ts={int(r[\"timestamp\"],16)}')"
done
```

Timestamps should differ by ~6 seconds.

## Verify Persistence

```bash
# Note current block number, delete pod, wait, check block number again
kubectl delete pod -n gateway -l app.kubernetes.io/name=geth
kubectl wait --for=condition=Ready pod -n gateway -l app.kubernetes.io/name=geth --timeout=60s
# Block number should be >= previous value
```

## Verify Funded Account

```bash
curl -s -X POST localhost:8545 -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","method":"eth_getBalance","params":["0x62358b29b9e3e70ff51D88766e41a339D3e8FFff","latest"],"id":1}'
# Result: 0x56bc75e2d63100000 (100 ETH in wei)
```

## Configuration

The load generator is configured via environment variables (set through Helm values):

| Variable | Default | Description |
|---|---|---|
| `TARGET_TPS` | 10 | Target transactions per second |
| `CONCURRENCY` | 5 | Number of async workers |
| `TX_VALUE_WEI` | 1000 | Wei per transaction |
| `SENDER_PRIVATE_KEY` | (required) | Private key of funded sender |
| `RECEIVER_ADDRESS` | (random) | Destination address |

Adjust at deploy time:

```bash
helm upgrade loadgen ./charts/loadgen -n gateway \
  --set config.targetTps=50 \
  --set config.concurrency=10 \
  --set senderPrivateKey=0x...
```

## Grafana Dashboard

The "Ethereum Devnet Gateway" dashboard includes:

1. Achieved TPS
2. Target vs Achieved TPS
3. RPC RPS by Method
4. MGas/s
5. TX Latency (p50/p95/p99)
6. RPC Latency by Method
7. Failure Rate
8. Failed TX Count
9. Pending TX Pool
10. Block Gas Used
11. Active Workers
12. Geth Process Memory

## Teardown

```bash
./scripts/teardown.sh
```

## Design Choices

- **ethpandaops/geth chart** over custom manifests — battle-tested, handles security contexts, RBAC, and probes. We wrap it with a thin chart that adds `--dev` flags and a funding job.
- **`fullnameOverride: devnet-el`** — Kubernetes auto-injects `GETH_PORT` env var from a service named `geth`, which conflicts with Geth's `--port` flag parsing. Renaming the service avoids this.
- **Helm post-install hook** for account funding — runs a Python script that sends ETH from the dev account using `eth_sendTransaction` (dev account is auto-unlocked). Idempotent on re-runs.
- **asyncio + web3.py** — non-blocking concurrent TX submission with a token-bucket-style rate limiter (sleep interval per worker = concurrency / target_tps).
- **Prometheus pull model** — standard for Kubernetes. The load generator exposes `/metrics` via `prometheus_client`. Geth exposes native metrics at `:6060/debug/metrics/prometheus`.
- **Standalone Prometheus** — lighter than kube-prometheus-stack. No CRDs, no AlertManager.

## Project Structure

```
├── charts/
│   ├── geth/           # Wrapper around ethpandaops/geth + funding job
│   ├── loadgen/        # Python load generator deployment
│   └── observability/  # Prometheus + Grafana umbrella chart
├── loadgen/
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── src/loadgen/    # Python source
├── scripts/
│   ├── setup.sh
│   └── teardown.sh
├── kind-config.yaml
└── Makefile
```
