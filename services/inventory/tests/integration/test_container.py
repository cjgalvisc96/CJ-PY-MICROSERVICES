"""The DI container resolves a complete object graph from plain settings (no network calls)."""

from inventory.config import Settings
from inventory.container import build_container


def test_container_wires_the_service(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    settings = Settings(
        aws_endpoint_url="http://localhost:1", environment="test", resource_prefix="shop-test"
    )
    container = build_container(settings)

    consumer = next(p for name, p in container.providers.items() if name.endswith("_consumer"))()

    assert consumer.queue_name == settings.consumer_queue
    assert consumer.queue_name.startswith("shop-test-")
    assert container.servicer() is container.servicer()
