from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    geth_rpc_url: str = "http://devnet-el:8545"
    target_tps: int = 10
    concurrency: int = 5
    tx_value_wei: int = 1000
    metrics_port: int = 8000
    sender_private_key: str = ""
    receiver_address: str = ""
    run_duration_seconds: int = 0
