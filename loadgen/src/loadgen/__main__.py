import asyncio
import logging
import signal
import sys

from prometheus_client import start_http_server

from loadgen.block_watcher import BlockWatcher
from loadgen.config import Settings
from loadgen.generator import TransactionGenerator
from loadgen.rpc_client import RPCClient


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger = logging.getLogger("loadgen")

    settings = Settings()
    if not settings.sender_private_key:
        logger.error("SENDER_PRIVATE_KEY is required")
        sys.exit(1)

    start_http_server(settings.metrics_port)
    logger.info(
        "rpc=%s tps=%d concurrency=%d metrics=:%d",
        settings.geth_rpc_url,
        settings.target_tps,
        settings.concurrency,
        settings.metrics_port,
    )

    client = RPCClient(settings.geth_rpc_url, settings.sender_private_key)
    generator = TransactionGenerator(client, settings)
    watcher = BlockWatcher(client)

    async def run() -> None:
        watcher_task = asyncio.create_task(watcher.run())
        generator_task = asyncio.create_task(generator.run())

        def shutdown() -> None:
            generator._running = False
            watcher.stop()
            generator_task.cancel()
            watcher_task.cancel()

        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, shutdown)

        await asyncio.gather(generator_task, watcher_task, return_exceptions=True)

    asyncio.run(run())


if __name__ == "__main__":
    main()
