from prometheus_client import Counter, Gauge, Histogram

tx_sent_total = Counter("loadgen_tx_sent_total", "Transactions sent", ["status"])
tx_latency_seconds = Histogram(
    "loadgen_tx_latency_seconds",
    "TX submission latency",
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)
tx_confirmed_total = Counter("loadgen_tx_confirmed_total", "Transactions confirmed on-chain")
tx_pending = Gauge("loadgen_tx_pending", "Pending transactions")

rpc_requests_total = Counter("loadgen_rpc_requests_total", "RPC requests", ["method", "status"])
rpc_latency_seconds = Histogram(
    "loadgen_rpc_latency_seconds",
    "RPC call latency",
    ["method"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)

gas_used_total = Counter("loadgen_gas_used_total", "Cumulative gas used")
block_gas_used = Gauge("loadgen_block_gas_used", "Gas used in latest block")
blocks_observed = Counter("loadgen_blocks_observed", "Blocks observed")

target_tps = Gauge("loadgen_target_tps", "Configured target TPS")
active_workers = Gauge("loadgen_active_workers", "Active async workers")
