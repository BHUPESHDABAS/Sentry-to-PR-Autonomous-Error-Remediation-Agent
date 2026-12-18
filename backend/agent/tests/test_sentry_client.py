"""The client must parse real Sentry payloads (no mock-only fields)."""
import json

import httpx
import pytest

from agent.clients.sentry_client import SentryClient, SentryError, parse_event

REAL_SENTRY_EVENT = {
    "id": "a" * 32, "eventID": "a" * 32, "groupID": "42", "title": "KeyError: 'tax'",
    "dateCreated": "2026-12-19T09:12:00Z",
    "tags": [{"key": "environment", "value": "production"}, {"key": "release", "value": "2.0.1"}],
    "entries": [
        {"type": "breadcrumbs", "data": {"values": []}},
        {"type": "exception", "data": {"values": [{
            "type": "KeyError", "value": "'tax'",
            "stacktrace": {"frames": [
                {"filename": "billing/api.py", "function": "post_invoice", "lineNo": 7, "inApp": True,
                 "context": [[6, "def post_invoice(lines):"], [7, "    return invoice_summary(lines)"]]},
                {"filename": "billing/invoices.py", "function": "invoice_summary", "lineNo": 19, "inApp": True,
                 "context": [[18, "        subtotal += amount"], [19, "        tax += amount * line[\"tax\"]"],
                             [20, "    return {"]]},
            ]},
        }]}},
    ],
}


def test_parse_real_sentry_event():
    event = parse_event(REAL_SENTRY_EVENT)
    assert event.issue_id == "42"
    assert event.tags == {"environment": "production", "release": "2.0.1"}
    frame = event.primary.frames[-1]
    assert (frame.filename, frame.function, frame.lineno, frame.in_app) == ("billing/invoices.py", "invoice_summary", 19, True)
    assert frame.context_line == '        tax += amount * line["tax"]'
    assert frame.pre_context == ["        subtotal += amount"] and frame.post_context == ["    return {"]


def test_parse_flat_spec_event():
    event = parse_event({
        "id": "evt_123", "issue_id": "iss_45", "title": "ZeroDivisionError: division by zero",
        "timestamp": "2026-12-19T09:12:00Z", "tags": {"environment": "production"},
        "exception": {"values": [{"type": "ZeroDivisionError", "value": "division by zero",
                                  "stacktrace": {"frames": [{"filename": "orders/pricing.py",
                                                             "function": "apply_discount", "lineno": 42,
                                                             "context_line": "return total / quantity",
                                                             "in_app": True}]}}]},
    })
    assert event.issue_id == "iss_45"
    assert event.primary.frames[0].location() == "orders/pricing.py:42 in apply_discount"


def _issue(i):
    return {"id": str(i), "shortId": f"P-{i}", "title": f"Err {i}", "culprit": "x in y",
            "project": {"slug": "orders-service"}, "status": "unresolved", "count": str(10 - i),
            "firstSeen": "", "lastSeen": "", "permalink": "", "metadata": {}}


def test_list_issues_follows_link_pagination_and_sends_token():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        assert request.headers["Authorization"] == "Bearer tok"
        if "cursor" not in request.url.params:
            assert request.url.params["statsPeriod"] == "24h"
            assert request.url.params["query"] == "is:unresolved"
            nxt = str(request.url.copy_merge_params({"cursor": "0:2:0"}))
            return httpx.Response(200, json=[_issue(1), _issue(2)],
                                  headers={"Link": f'<{nxt}>; rel="next"; results="true"; cursor="0:2:0"'})
        return httpx.Response(200, json=[_issue(3)],
                              headers={"Link": '<http://x>; rel="next"; results="false"; cursor="0:4:0"'})

    client = SentryClient("http://sentry.test", "tok", "acme", transport=httpx.MockTransport(handler))
    issues = client.list_issues("orders-service")
    assert [i.id for i in issues] == ["1", "2", "3"]
    assert issues[0].count == 9 and issues[0].project == "orders-service"
    assert seen[0].url.path == "/api/0/projects/acme/orders-service/issues/"


def test_retries_transient_errors_then_fails(monkeypatch):
    monkeypatch.setattr("agent.clients.sentry_client.time.sleep", lambda s: None)
    calls = {"n": 0}

    def flaky(request):
        calls["n"] += 1
        return httpx.Response(503) if calls["n"] < 3 else httpx.Response(200, json=_issue(5))

    client = SentryClient("http://s", "", "acme", transport=httpx.MockTransport(flaky))
    assert client.get_issue("5").id == "5" and calls["n"] == 3

    client = SentryClient("http://s", "", "acme", transport=httpx.MockTransport(lambda r: httpx.Response(404, text="nope")))
    with pytest.raises(SentryError, match="404"):
        client.get_issue("9")


def test_update_status_body():
    def handler(request):
        body = json.loads(request.content)
        assert request.method == "PUT" and body == {"status": "resolved", "statusDetails": {"pendingPR": "u"}}
        return httpx.Response(200, json={**_issue(1), "status": "resolved"})

    client = SentryClient("http://s", "", "acme", transport=httpx.MockTransport(handler))
    assert client.update_status("1", "resolved", {"pendingPR": "u"}).status == "resolved"
