#!/usr/bin/env bash
set -euo pipefail
kind delete cluster --name gateway 2>/dev/null && echo "Cluster deleted." || echo "No cluster to delete."
