"""Safe, read-only smoke test for a deployed staging environment.

It never writes user data or unlocks entitlements. The only state-changing call
is a *forged* Razorpay webhook that must be rejected with 401. RAG checks need a
short-lived Supabase access token for a staged test account that has completed
onboarding and consent; without a token they are reported as skipped.

Usage:
    STAGING_ENGINE_URL=https://engine-staging.example \
    STAGING_WEB_URL=https://staging.example \
    STAGING_ACCESS_TOKEN=... \
    python scripts/staging_smoke_test.py
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from typing import Literal
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

NONCE_RE = re.compile(r"'nonce-([^']+)'")

REQUIRED_HEADERS = {
    "strict-transport-security": "max-age=63072000",
    "x-frame-options": "deny",
    "x-content-type-options": "nosniff",
    "referrer-policy": "strict-origin-when-cross-origin",
    "permissions-policy": "camera=(",
}

RAG_CHECKS = (
    ("IPC 420 -> BNS 318", "IPC 420 fraud cheating", "BNS_2023", "318"),
    (
        "BNSS 105 search videography",
        "house search conducted without audio-video recording",
        "BNSS_2023",
        "105",
    ),
    (
        "BNSS 173 Zero FIR",
        "police refused FIR because the crime happened in another district",
        "BNSS_2023",
        "173",
    ),
    (
        "Article 22 arrest safeguards",
        "arrested without being told grounds or produced before magistrate",
        "CONSTITUTION_INDIA",
        "22",
    ),
)

SMOKE_FACTS = {
    "jurisdiction_state": "Karnataka",
    "fir_registered": True,
    "arrest_status": True,
}

Status = Literal["PASS", "FAIL", "SKIP"]


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict[str, str]
    body: bytes

    def json(self) -> object:
        return json.loads(self.body.decode("utf-8", "replace"))


@dataclass(frozen=True)
class Result:
    name: str
    status: Status
    detail: str


def request(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    timeout: float = 15.0,
) -> Response | None:
    request_headers = {"User-Agent": "nyayasetu-staging-smoke/1.0"}
    request_headers.update(headers or {})
    try:
        with urlopen(
            Request(url, data=body, headers=request_headers, method=method),
            timeout=timeout,
        ) as response:
            return Response(
                status=response.status,
                headers={key.lower(): value for key, value in response.headers.items()},
                body=response.read(),
            )
    except HTTPError as exc:
        return Response(
            status=exc.code,
            headers={key.lower(): value for key, value in (exc.headers or {}).items()},
            body=exc.read(),
        )
    except (URLError, TimeoutError):
        return None


def script_src(csp: str) -> str:
    for part in csp.split(";"):
        stripped = part.strip()
        if stripped.startswith("script-src "):
            return stripped
    return ""


def csp_nonce(csp: str) -> str | None:
    match = NONCE_RE.search(script_src(csp))
    return match.group(1) if match else None


def csp_problems(first: str, second: str) -> list[str]:
    """Return every reason the live CSP pair fails the nonce policy."""

    problems: list[str] = []
    first_nonce = csp_nonce(first)
    second_nonce = csp_nonce(second)

    if not first_nonce or not second_nonce:
        problems.append("CSP is missing a script nonce")
    elif first_nonce == second_nonce:
        problems.append("CSP nonce did not rotate between requests")

    for label, csp in (("first", first), ("second", second)):
        source = script_src(csp)
        if not source:
            problems.append(f"{label} response has no script-src directive")
            continue
        if "'unsafe-inline'" in source:
            problems.append(f"{label} script-src still permits unsafe-inline")
        if "'unsafe-eval'" in source:
            problems.append(f"{label} script-src still permits unsafe-eval")
        if "'strict-dynamic'" not in source:
            problems.append(f"{label} script-src is missing strict-dynamic")

    return problems


def missing_security_headers(headers: dict[str, str]) -> list[str]:
    problems: list[str] = []
    for name, fragment in REQUIRED_HEADERS.items():
        value = headers.get(name)
        if value is None:
            problems.append(f"missing {name}")
        elif fragment.lower() not in value.lower():
            problems.append(f"{name} has an unexpected value")
    if "content-security-policy" not in headers:
        problems.append("missing content-security-policy")
    return problems


def _record(
    results: list[Result],
    name: str,
    status: Status,
    detail: str,
) -> None:
    results.append(Result(name=name, status=status, detail=detail))


def check_engine(
    engine_url: str,
    timeout: float,
    results: list[Result],
) -> None:
    base = engine_url.rstrip("/")

    health = request(f"{base}/api/v1/health", timeout=timeout)
    if health is None:
        _record(results, "engine health", "FAIL", "engine is unreachable")
    elif health.status == 200 and isinstance(health.json(), dict):
        payload = health.json()
        if isinstance(payload, dict) and payload.get("status") == "ok":
            _record(results, "engine health", "PASS", "HTTP 200 status=ok")
        else:
            _record(results, "engine health", "FAIL", "unexpected health payload")
    else:
        _record(
            results,
            "engine health",
            "FAIL",
            f"expected 200, got {health.status}",
        )

    docs = request(f"{base}/api/v1/docs", timeout=timeout)
    if docs is not None and docs.status == 404:
        _record(results, "production docs disabled", "PASS", "HTTP 404")
    else:
        got = "unreachable" if docs is None else str(docs.status)
        _record(
            results,
            "production docs disabled",
            "FAIL",
            f"expected 404, got {got}",
        )

    forged = request(
        f"{base}/api/v1/billing/razorpay-webhook",
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Razorpay-Signature": "0" * 64,
            "X-Razorpay-Event-Id": "evt_staging_smoke_forged",
        },
        body=json.dumps(
            {
                "event": "payment.captured",
                "payload": {
                    "payment": {
                        "entity": {
                            "id": "pay_staging_smoke",
                            "notes": {"plan_code": "citizen_case_pack"},
                        }
                    }
                },
            }
        ).encode("utf-8"),
        timeout=timeout,
    )
    if forged is not None and forged.status == 401:
        _record(results, "forged Razorpay webhook", "PASS", "HTTP 401")
    else:
        got = "unreachable" if forged is None else str(forged.status)
        _record(
            results,
            "forged Razorpay webhook",
            "FAIL",
            f"expected 401, got {got}",
        )


def check_web(web_url: str, timeout: float, results: list[Result]) -> None:
    first = request(web_url, timeout=timeout)
    second = request(web_url, timeout=timeout)

    if first is None or second is None:
        _record(results, "web security headers", "FAIL", "web app is unreachable")
        _record(results, "CSP nonce rotation", "FAIL", "web app is unreachable")
        return

    problems = missing_security_headers(first.headers)
    if problems:
        _record(
            results,
            "web security headers",
            "FAIL",
            "; ".join(problems),
        )
    else:
        _record(
            results,
            "web security headers",
            "PASS",
            "HSTS, XFO, nosniff, referrer and permissions intact",
        )

    first_csp = first.headers.get("content-security-policy", "")
    second_csp = second.headers.get("content-security-policy", "")
    csp_issues = csp_problems(first_csp, second_csp)
    if csp_issues:
        _record(
            results,
            "CSP nonce rotation",
            "FAIL",
            "; ".join(csp_issues),
        )
    else:
        _record(
            results,
            "CSP nonce rotation",
            "PASS",
            "distinct nonces; no unsafe-inline/unsafe-eval; strict-dynamic set",
        )


def check_rag(
    engine_url: str,
    token: str | None,
    timeout: float,
    results: list[Result],
) -> None:
    if not token:
        for label, _, _, _ in RAG_CHECKS:
            _record(
                results,
                f"RAG {label}",
                "SKIP",
                "STAGING_ACCESS_TOKEN is not set",
            )
        return

    base = engine_url.rstrip("/")
    for label, query, act_code, section in RAG_CHECKS:
        response = request(
            f"{base}/api/v1/analysis/analyze",
            method="POST",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            body=json.dumps(
                {"query": query, "facts": SMOKE_FACTS}
            ).encode("utf-8"),
            timeout=max(timeout, 60.0),
        )
        if response is None:
            _record(results, f"RAG {label}", "FAIL", "engine is unreachable")
            continue
        if response.status != 200:
            _record(
                results,
                f"RAG {label}",
                "FAIL",
                f"expected 200, got {response.status}",
            )
            continue

        try:
            payload = response.json()
        except json.JSONDecodeError:
            _record(results, f"RAG {label}", "FAIL", "response was not JSON")
            continue

        citations = set()
        if isinstance(payload, dict):
            for item in payload.get("verified_citations", []) or []:
                if isinstance(item, dict):
                    citations.add(
                        (
                            str(item.get("act_code")),
                            str(item.get("section_number")),
                        )
                    )
        if (act_code, section) in citations:
            _record(
                results,
                f"RAG {label}",
                "PASS",
                f"verified {act_code} {section}",
            )
        else:
            _record(
                results,
                f"RAG {label}",
                "FAIL",
                f"{act_code} {section} absent from verified citations",
            )


def run(args: argparse.Namespace) -> int:
    results: list[Result] = []
    check_engine(args.engine_url, args.timeout, results)
    check_web(args.web_url, args.timeout, results)
    check_rag(args.engine_url, args.access_token, args.timeout, results)

    for result in results:
        print(f"{result.status:<4}  {result.name}: {result.detail}")

    failures = [result for result in results if result.status == "FAIL"]
    skipped = [result for result in results if result.status == "SKIP"]
    print()
    if failures:
        print(
            f"STAGING SMOKE TEST: FAILED "
            f"({len(failures)} failure(s), {len(skipped)} skipped)"
        )
        return 1
    print(
        f"STAGING SMOKE TEST: PASSED "
        f"({len(results) - len(skipped)} passed, {len(skipped)} skipped)"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Safe, non-destructive staging smoke test",
    )
    parser.add_argument(
        "--engine-url",
        default=os.environ.get("STAGING_ENGINE_URL"),
        help="FastAPI base URL (or STAGING_ENGINE_URL)",
    )
    parser.add_argument(
        "--web-url",
        default=os.environ.get("STAGING_WEB_URL"),
        help="Next.js base URL (or STAGING_WEB_URL)",
    )
    parser.add_argument(
        "--access-token",
        default=os.environ.get("STAGING_ACCESS_TOKEN"),
        help="Supabase access token for RAG checks (or STAGING_ACCESS_TOKEN)",
    )
    parser.add_argument("--timeout", type=float, default=15.0)
    args = parser.parse_args(argv)

    if not args.engine_url or not args.web_url:
        parser.error(
            "--engine-url and --web-url are required "
            "(or set STAGING_ENGINE_URL and STAGING_WEB_URL)"
        )

    return run(args)


if __name__ == "__main__":
    sys.exit(main())
