"""Domain error -> gRPC status mapping, and which statuses count as *our* failures."""

import grpc

from shopkit.domain.exceptions import (
    ConflictError,
    DependencyError,
    DomainError,
    DomainValidationError,
    EntityNotFoundError,
)

# Statuses that burn the availability error budget. Caller mistakes (INVALID_ARGUMENT,
# NOT_FOUND, FAILED_PRECONDITION...) are successful refusals, not outages. Keep this list in
# sync with the SLI recording rules in infra/k8s/observability/rules/slo.yaml.
SERVER_FAULT_CODES = frozenset(
    {
        grpc.StatusCode.UNKNOWN,
        grpc.StatusCode.DEADLINE_EXCEEDED,
        grpc.StatusCode.UNIMPLEMENTED,
        grpc.StatusCode.INTERNAL,
        grpc.StatusCode.UNAVAILABLE,
        grpc.StatusCode.DATA_LOSS,
        grpc.StatusCode.RESOURCE_EXHAUSTED,
    }
)


def status_for(error: DomainError) -> grpc.StatusCode:
    if isinstance(error, DomainValidationError):
        return grpc.StatusCode.INVALID_ARGUMENT
    if isinstance(error, EntityNotFoundError):
        return grpc.StatusCode.NOT_FOUND
    if isinstance(error, ConflictError):
        return grpc.StatusCode.FAILED_PRECONDITION
    if isinstance(error, DependencyError):
        return grpc.StatusCode.UNAVAILABLE
    return grpc.StatusCode.UNKNOWN
