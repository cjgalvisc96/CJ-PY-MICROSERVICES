"""Settings shared by every service (Pydantic BaseSettings, sourced from the environment)."""

from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ServiceSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    service_name: str = "service"
    service_version: str = "dev"
    environment: str = "local"
    log_level: str = "INFO"

    grpc_port: int = 50051
    # Hard cap on in-flight RPCs: the denominator of the saturation signal.
    grpc_max_concurrent_rpcs: int = 64

    aws_region: str = "us-east-1"
    aws_endpoint_url: str | None = None  # set only against floci; empty on real AWS
    # Every AWS resource of an environment is named "<resource_prefix>-...", the same
    # convention infra/terraform/modules/environment uses. One variable selects the environment.
    resource_prefix: str = "shop-local"
    event_source: str = "shop.service"
    consumer_concurrency: int = 4

    otel_enabled: bool = False
    otel_exporter_otlp_endpoint: str = "http://localhost:4317"
    otel_metric_export_interval_ms: int = 15000
    pyroscope_enabled: bool = False
    pyroscope_server_address: str = "http://localhost:4040"

    @computed_field
    @property
    def event_bus_name(self) -> str:
        return self.resource_prefix

    def resource(self, suffix: str) -> str:
        return f"{self.resource_prefix}-{suffix}"
