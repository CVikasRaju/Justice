import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "staging_smoke_test.py"

spec = importlib.util.spec_from_file_location("staging_smoke_test", SCRIPT)
assert spec is not None and spec.loader is not None
smoke = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = smoke
spec.loader.exec_module(smoke)


def _csp(nonce: str) -> str:
    return (
        "default-src 'self'; "
        f"script-src 'self' 'nonce-{nonce}' 'strict-dynamic' "
        "https://checkout.razorpay.com; "
        "connect-src 'self' https://project.supabase.co"
    )


def test_distinct_nonces_without_unsafe_sources_pass() -> None:
    assert smoke.csp_problems(_csp("first"), _csp("second")) == []


def test_repeated_nonce_is_reported() -> None:
    problems = smoke.csp_problems(_csp("same"), _csp("same"))

    assert any("did not rotate" in problem for problem in problems)


def test_unsafe_inline_and_eval_are_reported() -> None:
    first = _csp("first").replace(
        "'strict-dynamic'", "'strict-dynamic' 'unsafe-inline' 'unsafe-eval'"
    )

    problems = smoke.csp_problems(first, _csp("second"))

    assert any("unsafe-inline" in problem for problem in problems)
    assert any("unsafe-eval" in problem for problem in problems)


def test_missing_security_headers_are_reported() -> None:
    headers = {
        "strict-transport-security": "max-age=63072000; includeSubDomains",
        "content-security-policy": _csp("nonce"),
    }

    problems = smoke.missing_security_headers(headers)

    assert any("x-frame-options" in problem for problem in problems)
    assert any("x-content-type-options" in problem for problem in problems)
    assert any("referrer-policy" in problem for problem in problems)
    assert any("permissions-policy" in problem for problem in problems)


def test_complete_security_headers_pass() -> None:
    headers = {
        "content-security-policy": _csp("nonce"),
        "strict-transport-security": "max-age=63072000; includeSubDomains; preload",
        "x-frame-options": "DENY",
        "x-content-type-options": "nosniff",
        "referrer-policy": "strict-origin-when-cross-origin",
        "permissions-policy": (
            "camera=(self), microphone=(self), geolocation=(), payment=()"
        ),
    }

    assert smoke.missing_security_headers(headers) == []
