"""boto3 client factory. `endpoint_url` points at floci locally and is None on real AWS."""

from typing import Any

import boto3
from botocore.config import Config

_CONFIG = Config(
    retries={"max_attempts": 3, "mode": "standard"}, connect_timeout=3, read_timeout=25
)


def aws_client(service: str, *, region: str, endpoint_url: str | None = None) -> Any:
    return boto3.client(
        service, region_name=region, endpoint_url=endpoint_url or None, config=_CONFIG
    )


def dynamo_table(name: str, *, region: str, endpoint_url: str | None = None) -> Any:
    resource = boto3.resource(
        "dynamodb", region_name=region, endpoint_url=endpoint_url or None, config=_CONFIG
    )
    return resource.Table(name)  # pyright: ignore[reportAttributeAccessIssue]
