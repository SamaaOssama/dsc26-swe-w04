import pytest

ALLOWED = ["https://branch.nour.example", "http://localhost:5173"]
PREFLIGHT = {"Access-Control-Request-Method": "POST",
             "Access-Control-Request-Headers": "Content-Type"}


@pytest.mark.parametrize("origin", ALLOWED)
def test_preflight_from_allowed_origin(client, origin):
    r = client.options("/v1/transfers", headers={"Origin": origin, **PREFLIGHT})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == origin
    assert r.headers["access-control-allow-credentials"] == "true"


@pytest.mark.parametrize("origin", ["https://evil.example", "http://localhost:3000",
                                    "https://branch.nour.example.evil.com"])
def test_preflight_from_other_origin_is_refused(client, origin):
    r = client.options("/v1/transfers", headers={"Origin": origin, **PREFLIGHT})
    assert r.status_code == 400
    assert "access-control-allow-origin" not in r.headers


@pytest.mark.parametrize("origin", ALLOWED)
def test_simple_request_from_allowed_origin(client, origin):
    r = client.get("/v1/branches/tanta/transfers", headers={"Origin": origin})
    assert r.headers["access-control-allow-origin"] == origin


def test_simple_request_from_other_origin_has_no_allow_origin(client):
    r = client.get("/v1/branches/tanta/transfers", headers={"Origin": "https://evil.example"})
    assert r.status_code == 200
    assert "access-control-allow-origin" not in r.headers
