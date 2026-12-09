"""Capture the documentation screenshots from the running lab.

    task docs:screenshots

Logs in once through Dex (the same single sign-on a person uses), then walks Argo CD, Gitea,
Grafana, Prometheus and Alertmanager. Needs the lab up (`task up`); Chromium is fetched on first
use with `uv run --with playwright --no-project playwright install chromium`.
"""

import contextlib
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import BrowserContext, Page, sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeout

SUFFIX = os.environ.get("LAB_URL_SUFFIX", "localhost:8088")
ENV = os.environ.get("ENV", "prod")
USER, PASSWORD = "admin@shop.local", "shop-admin"  # lab-only static Dex user
OUT = Path(__file__).parent
ONLY = set(sys.argv[1:])


def url(app: str, path: str = "") -> str:
    return f"http://{app}.{SUFFIX}{path}"


def shot(page: Page, name: str, *, settle: float = 2.5, full_page: bool = False) -> None:
    with contextlib.suppress(PlaywrightTimeout):  # live pages (SSE, auto-refresh) never go idle
        page.wait_for_load_state("networkidle", timeout=8_000)
    time.sleep(settle)
    page.screenshot(path=OUT / f"{name}.png", full_page=full_page)
    print(f"captured {name}.png")


def wanted(name: str) -> bool:
    return not ONLY or name in ONLY


def dex_login(page: Page) -> None:
    """Fill the Dex form if we landed on it (later logins reuse nothing: Dex keeps no session)."""
    page.wait_for_load_state("domcontentloaded")
    if "dex." in page.url:
        page.fill("input[name=login]", USER)
        page.fill("input[name=password]", PASSWORD)
        page.click("button[type=submit]")


def explore(datasource: str, query: dict, minutes: int = 30) -> str:
    panes = {
        "a": {
            "datasource": datasource,
            "queries": [{"refId": "A", "datasource": {"uid": datasource}, **query}],
            "range": {"from": f"now-{minutes}m", "to": "now"},
        }
    }
    return url("grafana", f"/explore?schemaVersion=1&orgId=1&panes={quote(json.dumps(panes))}")


def recent_checkout(context: BrowserContext) -> tuple[str, str]:
    """(transaction_id, trace_id) of a recent successful checkout journey, read from Loki."""
    response = context.request.get(
        url("grafana", "/api/datasources/proxy/uid/loki/loki/api/v1/query_range"),
        params={
            "query": f'{{service_name="cuj-prober", k8s_namespace_name="shop-{ENV}"}}'
            ' | event="cuj.ok" |= `"checkout"`',
            "limit": "1",
        },
    )
    stream = response.json()["data"]["result"][0]["stream"]
    return stream["transaction_id"], stream["trace_id"]


def capture_sso_and_argocd(page: Page) -> None:
    page.goto(url("argocd", "/auth/login"))
    page.wait_for_url("**/dex.**")
    shot(page, "sso-dex-login", settle=1)
    dex_login(page)
    page.wait_for_url("**/applications**")
    shot(page, "argocd-applications", settle=4)
    page.goto(url("argocd", f"/applications/argocd/shop-{ENV}?view=tree"))
    page.wait_for_selector(".application-resource-tree")
    for _ in range(3):  # zoom out so the whole resource tree fits
        page.click(".graph-options-panel a:has(i.fa-search-minus)")
    shot(page, "argocd-shop-app", settle=4)


def capture_gitea(page: Page) -> None:
    page.goto(url("gitea", "/user/oauth2/dex"))
    dex_login(page)
    page.wait_for_url(f"**gitea.{SUFFIX}/**")
    page.goto(url("gitea", "/gitops/shop"))
    shot(page, "gitea-repo")
    page.goto(url("gitea", "/gitops/shop/actions"))
    shot(page, "gitea-actions")
    page.goto(url("gitea", "/gitops/shop/commits/branch/main"))
    shot(page, "gitea-deploy-commits")


def capture_grafana(page: Page, context: BrowserContext) -> None:
    page.goto(url("grafana", "/login/generic_oauth"))
    dex_login(page)
    page.wait_for_url(f"**grafana.{SUFFIX}/**")
    # Grafana renders panels lazily, so use a viewport as tall as the dashboard, not full_page.
    page.set_viewport_size({"width": 1600, "height": 2080})
    page.goto(url("grafana", f"/d/shop-golden-signals?var-env={ENV}&from=now-15m&to=now&kiosk"))
    shot(page, "grafana-golden-signals", settle=8)
    page.set_viewport_size({"width": 1600, "height": 1240})
    # grafana-slo-dev is taken by `alerting`, during a game day.
    page.goto(url("grafana", "/d/shop-slo?var-env=prod&from=now-1h&to=now&kiosk"))
    shot(page, "grafana-slo-prod", settle=8)
    page.set_viewport_size({"width": 1600, "height": 1000})

    transaction_id, trace_id = recent_checkout(context)
    print(f"using transaction_id={transaction_id} trace_id={trace_id}")
    page.goto(explore("tempo", {"queryType": "traceql", "query": trace_id}))
    shot(page, "grafana-trace", settle=6)
    page.goto(
        explore(
            "tempo",
            {"queryType": "traceql", "query": f'{{ span.transaction.id = "{transaction_id}" }}'},
        )
    )
    shot(page, "grafana-trace-search-by-transaction-id", settle=5)
    page.goto(
        explore(
            "loki",
            {"expr": f'{{k8s_namespace_name="shop-{ENV}"}} | transaction_id="{transaction_id}"'},
        )
    )
    shot(page, "grafana-logs-by-transaction-id", settle=5)
    page.goto(
        explore(
            "pyroscope",
            {
                "queryType": "profile",
                "profileTypeId": "process_cpu:cpu:nanoseconds:cpu:nanoseconds",
                "labelSelector": f'{{service_name="orders", env="{ENV}"}}',
                "groupBy": [],
            },
        )
    )
    shot(page, "grafana-profile-flamegraph", settle=6)


def capture_alerting(page: Page) -> None:
    page.set_viewport_size({"width": 1600, "height": 520})
    page.goto(url("prometheus", "/alerts?search=SLO&state=firing&state=pending&showEmptyGroups=0"))
    shot(page, "prometheus-slo-alerts", settle=3)
    page.set_viewport_size({"width": 1600, "height": 680})
    page.goto(url("alertmanager", "/#/alerts?filter=%7Balertname%3D~%22SL.%2B%22%7D"))
    shot(page, "alertmanager", settle=3)
    # The SLO dashboard again, now with the burn visible (run during `task chaos:inventory-down`).
    page.goto(url("grafana", "/login/generic_oauth"))
    dex_login(page)
    page.wait_for_url(f"**grafana.{SUFFIX}/**")
    page.set_viewport_size({"width": 1600, "height": 1240})
    page.goto(url("grafana", "/d/shop-slo?var-env=dev&from=now-1h&to=now&kiosk"))
    shot(page, "grafana-slo-dev", settle=8)


def capture_docs(page: Page) -> None:
    page.set_viewport_size({"width": 1600, "height": 1000})
    page.goto(url("docs", "/"))
    shot(page, "docs-site", settle=2)


def main() -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(viewport={"width": 1600, "height": 1000})
        page = context.new_page()
        if wanted("argocd"):
            capture_sso_and_argocd(page)
        if wanted("gitea"):
            capture_gitea(page)
        if wanted("grafana"):
            capture_grafana(page, context)
        if wanted("alerting"):
            capture_alerting(page)
        if wanted("docs"):
            capture_docs(page)
        browser.close()


if __name__ == "__main__":
    main()
