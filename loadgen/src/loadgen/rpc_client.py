import time
from typing import Any

from eth_account import Account
from eth_account.signers.local import LocalAccount
from web3 import AsyncWeb3
from web3.providers import AsyncHTTPProvider

from loadgen import metrics


class RPCClient:
    def __init__(self, rpc_url: str, private_key: str) -> None:
        self.w3 = AsyncWeb3(AsyncHTTPProvider(rpc_url))
        self.account: LocalAccount = Account.from_key(private_key)

    @property
    def address(self) -> str:
        return self.account.address

    async def get_chain_id(self) -> int:
        return await self._call("eth_chainId", self.w3.eth.chain_id)

    async def get_nonce(self) -> int:
        return await self._call(
            "eth_getTransactionCount",
            self.w3.eth.get_transaction_count(self.account.address, "pending"),
        )

    async def get_balance(self, address: str) -> int:
        return await self._call(
            "eth_getBalance",
            self.w3.eth.get_balance(self.w3.to_checksum_address(address)),
        )

    async def send_raw_transaction(self, signed_tx: bytes) -> str:
        tx_hash = await self._call(
            "eth_sendRawTransaction",
            self.w3.eth.send_raw_transaction(signed_tx),
        )
        return tx_hash.hex()

    async def get_transaction_receipt(self, tx_hash: str) -> dict[str, Any] | None:
        try:
            receipt = await self._call(
                "eth_getTransactionReceipt",
                self.w3.eth.get_transaction_receipt(tx_hash),
            )
            return dict(receipt)
        except Exception:
            return None

    async def get_block(self, block_id: str | int = "latest") -> dict[str, Any]:
        block = await self._call(
            "eth_getBlockByNumber",
            self.w3.eth.get_block(block_id),
        )
        return dict(block)

    async def get_gas_price(self) -> int:
        return await self._call("eth_gasPrice", self.w3.eth.gas_price)

    def sign_transaction(self, tx: dict[str, Any]) -> bytes:
        signed = self.account.sign_transaction(tx)
        return signed.raw_transaction

    async def _call(self, method: str, coro: Any) -> Any:
        start = time.monotonic()
        try:
            result = await coro
            elapsed = time.monotonic() - start
            metrics.rpc_requests_total.labels(method=method, status="success").inc()
            metrics.rpc_latency_seconds.labels(method=method).observe(elapsed)
            return result
        except Exception:
            elapsed = time.monotonic() - start
            metrics.rpc_requests_total.labels(method=method, status="error").inc()
            metrics.rpc_latency_seconds.labels(method=method).observe(elapsed)
            raise
