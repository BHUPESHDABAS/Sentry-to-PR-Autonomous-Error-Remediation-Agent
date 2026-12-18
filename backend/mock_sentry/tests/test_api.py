from datetime import datetime, timedelta, timezone

ORG, PROJECT = "acme", "orders-service"


def _event(exc_type="ZeroDivisionError", function="apply_discount", lineno=42, ts=None, **kw):
    ts = ts or datetime.now(timezone.utc)
    return {
        "id": "evt_123",
        "title": f"{exc_type}: division by zero",
        "level": "error",
        "timestamp": ts.isoformat(),
        "exception": {"values": [{
            "type": exc_type, "value": "division by zero",
            "stacktrace": {"frames": [
                {"filename": "orders/pricing.py", "function": function, "lineno": lineno,
                 "context_line": "return total / quantity", "pre_context": ["def f():"], "in_app": True},
            ]},
        }]},
        "tags": {"environment": "production", "release": "1.4.2"},
        **kw,
    }


def _post(client, payload, project=PROJECT):
    resp = client.post(f"/api/0/projects/{ORG}/{project}/events/", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_spec_payload_is_ingested_and_grouped(client):
    a = _post(client, _event(lineno=42))
    b = _post(client, _event(lineno=43))  # same type+function -> same issue
    c = _post(client, _event(exc_type="TypeError"))
    assert a["issue_id"] == b["issue_id"] != c["issue_id"]

    issues = client.get(f"/api/0/projects/{ORG}/{PROJECT}/issues/",
                        params={"statsPeriod": "24h", "query": "is:unresolved", "sort": "freq"}).json()
    assert [i["count"] for i in issues] == ["2", "1"]
    top = issues[0]
    assert top["shortId"] == "ORDERS-SERVICE-1"
    assert top["culprit"] == "orders/pricing.py in apply_discount"
    assert top["metadata"]["function"] == "apply_discount"
    assert top["project"]["slug"] == PROJECT


def test_latest_event_has_sentry_and_spec_shapes(client):
    issue_id = _post(client, _event())["issue_id"]
    event = client.get(f"/api/0/issues/{issue_id}/events/latest/").json()

    frame = event["entries"][0]["data"]["values"][0]["stacktrace"]["frames"][0]
    assert frame["lineNo"] == 42 and frame["inApp"] is True
    assert frame["context"] == [[41, "def f():"], [42, "return total / quantity"]]
    assert {"key": "release", "value": "1.4.2"} in event["tags"]

    flat = event["exception"]["values"][0]["stacktrace"]["frames"][0]
    assert flat["lineno"] == 42 and flat["context_line"] == "return total / quantity"
    assert event["issue_id"] == issue_id and event["project"] == PROJECT
    assert len(event["id"]) == 32  # non-hex "evt_123" replaced with a real event id


def test_stats_period_and_status_filters(client):
    old = datetime.now(timezone.utc) - timedelta(days=3)
    old_issue = _post(client, _event(function="old_fn", ts=old))["issue_id"]
    new_issue = _post(client, _event(function="new_fn"))["issue_id"]

    url = f"/api/0/projects/{ORG}/{PROJECT}/issues/"
    ids = [i["id"] for i in client.get(url, params={"statsPeriod": "24h"}).json()]
    assert ids == [new_issue]
    ids = {i["id"] for i in client.get(url, params={"statsPeriod": "7d"}).json()}
    assert ids == {old_issue, new_issue}

    resp = client.put(f"/api/0/issues/{new_issue}/",
                      json={"status": "resolved", "statusDetails": {"pendingPR": "https://example/pr/1"}})
    assert resp.status_code == 200
    assert resp.json()["statusDetails"]["pendingPR"].endswith("/pr/1")
    assert client.get(url, params={"query": "is:unresolved"}).json() == []
    assert [i["id"] for i in client.get(url, params={"query": "is:resolved"}).json()] == [new_issue]

    # A new event reopens a resolved issue (regression).
    _post(client, _event(function="new_fn"))
    assert client.get(f"/api/0/issues/{new_issue}/").json()["status"] == "unresolved"


def test_pagination_link_header(client):
    for i in range(3):
        _post(client, _event(function=f"fn_{i}"))
    resp = client.get(f"/api/0/projects/{ORG}/{PROJECT}/issues/", params={"limit": 2})
    assert len(resp.json()) == 2
    assert 'rel="next"; results="true"' in resp.headers["Link"]
    nxt = client.get(f"/api/0/projects/{ORG}/{PROJECT}/issues/", params={"limit": 2, "cursor": "0:2:0"})
    assert len(nxt.json()) == 1
    assert 'rel="next"; results="false"' in nxt.headers["Link"]


def test_errors(client):
    assert client.get(f"/api/0/projects/{ORG}/nope/issues/").status_code == 404
    assert client.get("/api/0/issues/999/").status_code == 404
    assert client.get(f"/api/0/projects/{ORG}/{PROJECT}/issues/", params={"statsPeriod": "x"}).status_code in (400, 404)
    bad = client.post(f"/api/0/projects/{ORG}/{PROJECT}/events/", json={"exception": {"values": []}})
    assert bad.status_code == 422


def test_auth_enforced_when_token_set(client, monkeypatch):
    from app.core import config

    config.get_settings.cache_clear()
    monkeypatch.setenv("SENTRY_AUTH_TOKEN", "s3cret")
    try:
        assert client.get("/api/0/organizations/acme/projects/").status_code == 401
        ok = client.get("/api/0/organizations/acme/projects/", headers={"Authorization": "Bearer s3cret"})
        assert ok.status_code == 200
    finally:
        monkeypatch.delenv("SENTRY_AUTH_TOKEN")
        config.get_settings.cache_clear()
