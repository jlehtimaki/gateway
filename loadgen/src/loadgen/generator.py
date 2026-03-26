import asyncio
import logging
import time

from eth_account import Account as EthAccount

from loadgen import metrics
from loadgen.config import Settings
from loadgen.rpc_client import RPCClient

logger = logging.getLogger(__name__)


class TransactionGenerator:
    def __init__(self, client: RPCClient, settings: Settings) -> None:
        self.client = client
        self.settings = settings
        self._nonce_lock = asyncio.Lock()
        self._nonce: int = 0
        self._chain_id: int = 0
        self._running = True
        self._pending_receipts: asyncio.Queue[str] = asyncio.Queue()

    async def initialize(self) -> None:
        self._chain_id = await self.client.get_chain_id()
        self._nonce = await self.client.get_nonce()
        logger.info(
            "chain_id=%d nonce=%d address=%s",
            self._chain_id,
            self._nonce,
            self.client.address,
        )

    async def _next_nonce(self) -> int:
        async with self._nonce_lock:
            n = self._nonce
            self._nonce += 1
            return n

    async def _send_one(self, receiver: str, gas_price: int) -> None:
        nonce = await self._next_nonce()
        tx = {
            "to": receiver,
            "value": self.settings.tx_value_wei,
            "gas": 21000,
            "gasPrice": gas_price,
            "nonce": nonce,
            "chainId": self._chain_id,
        }
        start = time.monotonic()
        try:
            signed = self.client.sign_transaction(tx)
            tx_hash = await self.client.send_raw_transaction(signed)
            elapsed = time.monotonic() - start
            metrics.tx_sent_total.labels(status="success").inc()
            metrics.tx_latency_seconds.observe(elapsed)
            metrics.tx_pending.inc()
            await self._pending_receipts.put(tx_hash)
        except Exception as e:
            metrics.tx_sent_total.labels(status="error").inc()
            metrics.tx_latency_seconds.observe(time.monotonic() - start)
            logger.warning("TX failed (nonce=%d): %s", nonce, e)

    async def _worker(self, worker_id: int, receiver: str, interval: float) -> None:
        metrics.active_workers.inc()
        try:
            gas_price = await self.client.get_gas_price()
            while self._running:
                await self._send_one(receiver, gas_price)
                await asyncio.sleep(interval)
        except asyncio.CancelledError:
            pass
        finally:
            metrics.active_workers.dec()

    async def _receipt_tracker(self) -> None:
        while self._running:
            try:
                tx_hash = await asyncio.wait_for(self._pending_receipts.get(), timeout=1.0)
            except TimeoutError:
                continue

            for _ in range(20):
                receipt = await self.client.get_transaction_receipt(tx_hash)
                if receipt is not None:
                    metrics.tx_confirmed_total.inc()
                    metrics.tx_pending.dec()
                    gas = receipt.get("gasUsed", 0)
                    if isinstance(gas, int):
                        metrics.gas_used_total.inc(gas)
                    break
                await asyncio.sleep(1.0)
            else:
                metrics.tx_pending.dec()

    async def run(self) -> None:
        await self.initialize()

        receiver = self.settings.receiver_address or EthAccount.create().address
        concurrency = self.settings.concurrency
        target_tps = self.settings.target_tps
        metrics.target_tps.set(target_tps)

        interval = concurrency / target_tps if target_tps > 0 else 1.0
        logger.info(
            "workers=%d target_tps=%d interval=%.3fs receiver=%s",
            concurrency,
            target_tps,
            interval,
            receiver,
        )

        tasks = [
            asyncio.create_task(self._worker(i, receiver, interval)) for i in range(concurrency)
        ]
        receipt_task = asyncio.create_task(self._receipt_tracker())

        if self.settings.run_duration_seconds > 0:
            await asyncio.sleep(self.settings.run_duration_seconds)
        else:
            try:
                await asyncio.gather(*tasks)
            except asyncio.CancelledError:
                pass

        self._running = False
        for t in tasks:
            t.cancel()
        receipt_task.cancel()
        await asyncio.gather(*tasks, receipt_task, return_exceptions=True)
