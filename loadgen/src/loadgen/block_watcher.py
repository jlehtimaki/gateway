import asyncio
import logging

from loadgen import metrics
from loadgen.rpc_client import RPCClient

logger = logging.getLogger(__name__)


class BlockWatcher:
    def __init__(self, client: RPCClient, poll_interval: float = 2.0) -> None:
        self.client = client
        self.poll_interval = poll_interval
        self._last_block: int = 0
        self._running = True

    async def run(self) -> None:
        while self._running:
            try:
                block = await self.client.get_block("latest")
                number = block.get("number", 0)
                if isinstance(number, int) and number > self._last_block:
                    self._last_block = number
                    gas_used = block.get("gasUsed", 0)
                    if isinstance(gas_used, int):
                        metrics.block_gas_used.set(gas_used)
                    metrics.blocks_observed.inc()
            except Exception as e:
                logger.warning("block watcher: %s", e)
            await asyncio.sleep(self.poll_interval)

    def stop(self) -> None:
        self._running = False
