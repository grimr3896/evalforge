from app.main import app

def test_health_route_registered():
    assert any(route.path == "/health" for route in app.routes)

def test_auth_and_evaluation_routes_registered():
    paths = {route.path for route in app.routes}
    assert "/v1/auth/me" in paths
    assert "/v1/runs" in paths
    assert "/v1/annotations" in paths
