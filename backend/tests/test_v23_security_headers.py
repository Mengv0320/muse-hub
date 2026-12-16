"""Regression tests for the baseline HTTP security response headers."""

from app.core.security_headers import CSP_HASH


def test_security_headers_are_applied(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "SAMEORIGIN"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"


def test_csp_allows_the_inline_theme_bootstrap_without_unsafe_eval(client):
    response = client.get("/api/health")
    csp = response.headers["content-security-policy"]
    assert "default-src 'self'" in csp
    assert f"script-src 'self' '{CSP_HASH}'" in csp
    assert "'unsafe-eval'" not in csp
    assert "object-src 'none'" in csp


def test_cross_origin_opener_policy_is_only_sent_for_trustworthy_origins(client):
    response = client.get("/api/health")
    assert "cross-origin-opener-policy" not in response.headers

    response = client.get("/api/health", headers={"X-Forwarded-Proto": "https"})
    assert response.headers["cross-origin-opener-policy"] == "same-origin"
