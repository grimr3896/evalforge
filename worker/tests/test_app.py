from app.main import app
from app.metrics import cohens_kappa

def test_health_route_registered():
    assert any(route.path == "/health" for route in app.routes)

def test_auth_and_evaluation_routes_registered():
    paths = {route.path for route in app.routes}
    assert "/v1/auth/me" in paths
    assert "/v1/runs" in paths
    assert "/v1/annotations" in paths
    assert "/v1/analytics/kappa" in paths

def test_cohens_kappa_perfect_agreement():
    assert cohens_kappa(["a", "b", "tie"], ["a", "b", "tie"]) == 1.0

def test_cohens_kappa_chance_agreement():
    assert cohens_kappa(["a", "a", "b", "b"], ["a", "b", "a", "b"]) == 0.0

def test_cohens_kappa_ignores_unpaired_labels():
    assert cohens_kappa(["a", None, "b"], ["a", "b", "b"]) == 1.0

def test_cohens_kappa_empty_input():
    assert cohens_kappa([], []) is None
