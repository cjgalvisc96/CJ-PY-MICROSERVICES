"""Service boundaries: the rules import-linter needs a maintained list for, checked without one.

``task check:architecture`` runs this next to the import-linter contracts in ``pyproject.toml``.
"""

import ast
import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[2]
SERVICES = sorted(path.parent.name for path in ROOT.glob("services/*/pyproject.toml"))


def _imported_packages(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module)
    return {name.split(".")[0] for name in names}


def _offenders(root: Path, forbidden: set[str]) -> list[str]:
    return [
        f"{path.relative_to(ROOT)}: imports {name}"
        for path in root.rglob("*.py")
        for name in sorted(_imported_packages(path) & forbidden)
    ]


def test_services_never_import_each_other():
    """Whatever services exist, tests included: they share contracts, events and shopkit."""
    assert SERVICES
    offenders = [
        offender
        for service in SERVICES
        for offender in _offenders(ROOT / "services" / service, set(SERVICES) - {service})
    ]
    assert not offenders, "\n".join(offenders)


def test_shared_kernel_never_imports_a_service():
    offenders = _offenders(ROOT / "libs" / "shopkit", set(SERVICES))
    assert not offenders, "\n".join(offenders)


def test_every_service_is_covered_by_the_import_linter_contracts():
    """A new service cannot be forgotten in ``pyproject.toml``."""
    config = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["importlinter"]
    contracts = {contract["name"]: contract for contract in config["contracts"]}

    assert set(SERVICES) <= set(config["root_packages"])
    assert set(SERVICES) == set(contracts["Services are independent"]["modules"])
    for service in SERVICES:
        assert contracts[f"{service} layering"]["containers"] == [service]
        assert (
            f"{service}.domain" in contracts["Domain layers are framework-free"]["source_modules"]
        )
        assert (
            f"{service}.application"
            in contracts["Application layers do not know transports or AWS"]["source_modules"]
        )
