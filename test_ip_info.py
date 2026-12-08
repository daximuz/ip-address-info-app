"""
Automated tests for ip_info.py.

No real network calls are made: requests.get and get_json are replaced
with fakes, so the tests run in well under a second, need no internet
and give the same result on every machine (and in GitHub Actions).
"""
import csv
import json

import pytest
import requests

import ip_info

DETAILS = {
    "org": "Example ISP",
    "asn": "AS64500",
    "country_name": "Philippines",
    "country_code": "PH",
    "city": "Manila",
    "region": "Metro Manila",
    "timezone": "Asia/Manila",
}


class FakeResponse:
    """Minimal stand-in for requests.Response."""

    def __init__(self, status_code=200, data=None, bad_json=False):
        self.status_code = status_code
        self._data = data
        self._bad_json = bad_json

    def json(self):
        if self._bad_json:
            raise ValueError("not json")
        return self._data


def patch_get(monkeypatch, responses):
    """Make requests.get return (or raise) the given items in order."""
    calls = []
    queue = list(responses)

    def fake_get(url, headers=None, timeout=None):
        calls.append(url)
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(ip_info.requests, "get", fake_get)
    return calls


def patch_get_json(monkeypatch, table):
    """Make get_json answer from a {url: data} table (None if missing)."""
    def fake_get_json(url, *args, **kwargs):
        return table.get(url)

    monkeypatch.setattr(ip_info, "get_json", fake_get_json)


# ---------- Feature 3: retry ----------

def test_get_json_returns_data_on_success(monkeypatch):
    calls = patch_get(monkeypatch, [FakeResponse(200, {"ip": "1.2.3.4"})])
    assert ip_info.get_json("http://x") == {"ip": "1.2.3.4"}
    assert len(calls) == 1


def test_get_json_sends_a_user_agent_header(monkeypatch):
    seen = {}

    def fake_get(url, headers=None, timeout=None):
        seen.update(headers or {})
        return FakeResponse(200, {"ok": 1})

    monkeypatch.setattr(ip_info.requests, "get", fake_get)
    ip_info.get_json("http://x")
    assert "User-Agent" in seen
    assert "python-requests" not in seen["User-Agent"]


def test_get_json_retries_after_server_error(monkeypatch):
    calls = patch_get(monkeypatch,
                      [FakeResponse(500), FakeResponse(200, {"ok": 1})])
    assert ip_info.get_json("http://x", sleep=lambda s: None) == {"ok": 1}
    assert len(calls) == 2


def test_get_json_retries_after_rate_limit(monkeypatch):
    calls = patch_get(monkeypatch,
                      [FakeResponse(429), FakeResponse(200, {"ok": 1})])
    assert ip_info.get_json("http://x", sleep=lambda s: None) == {"ok": 1}
    assert len(calls) == 2


def test_get_json_retries_after_connection_error(monkeypatch):
    calls = patch_get(monkeypatch, [requests.ConnectionError("down"),
                                    FakeResponse(200, {"ok": 1})])
    assert ip_info.get_json("http://x", sleep=lambda s: None) == {"ok": 1}
    assert len(calls) == 2


def test_get_json_gives_up_after_max_retries(monkeypatch):
    calls = patch_get(monkeypatch, [FakeResponse(503)] * 3)
    assert ip_info.get_json("http://x", sleep=lambda s: None) is None
    assert len(calls) == ip_info.MAX_RETRIES


def test_get_json_waits_longer_between_attempts(monkeypatch):
    patch_get(monkeypatch, [FakeResponse(500)] * 3)
    waits = []
    ip_info.get_json("http://x", sleep=waits.append)
    assert waits == [1, 2]


def test_get_json_does_not_retry_client_errors(monkeypatch):
    calls = patch_get(monkeypatch, [FakeResponse(404)])
    assert ip_info.get_json("http://x", sleep=lambda s: None) is None
    assert len(calls) == 1


def test_get_json_handles_invalid_json(monkeypatch):
    patch_get(monkeypatch, [FakeResponse(200, bad_json=True)])
    assert ip_info.get_json("http://x") is None


# ---------- helpers ----------

def test_get_ip_returns_address(monkeypatch):
    patch_get_json(monkeypatch, {"u": {"ip": "9.9.9.9"}})
    assert ip_info.get_ip("u") == "9.9.9.9"


def test_get_ip_not_available_on_failure(monkeypatch):
    patch_get_json(monkeypatch, {})
    assert ip_info.get_ip("u") == ip_info.NOT_AVAILABLE


def test_get_details_ignores_api_error_reply(monkeypatch):
    patch_get_json(monkeypatch,
                   {ip_info.OWN_DETAILS_URL: {"error": True,
                                              "reason": "RateLimited"}})
    assert ip_info.get_details() == {}


# ---------- Feature 1: look up any IP ----------

def test_build_report_for_own_ip(monkeypatch):
    patch_get_json(monkeypatch, {
        ip_info.IPV4_URL: {"ip": "203.0.113.5"},
        ip_info.IPV6_URL: {"ip": "2001:db8::5"},
        ip_info.OWN_DETAILS_URL: DETAILS,
    })
    report = ip_info.build_report()
    assert report["ipv4"] == "203.0.113.5"
    assert report["ipv6"] == "2001:db8::5"
    assert report["isp"] == "Example ISP"
    assert report["asn"] == "AS64500"


def test_build_report_for_given_ipv4(monkeypatch):
    url = ip_info.LOOKUP_DETAILS_URL.format(ip="8.8.8.8")
    patch_get_json(monkeypatch, {url: DETAILS})
    report = ip_info.build_report("8.8.8.8")
    assert report["ipv4"] == "8.8.8.8"
    assert report["ipv6"] == ip_info.NOT_AVAILABLE
    assert report["country_code"] == "PH"


def test_build_report_for_given_ipv6(monkeypatch):
    url = ip_info.LOOKUP_DETAILS_URL.format(ip="2001:db8::1")
    patch_get_json(monkeypatch, {url: DETAILS})
    report = ip_info.build_report("2001:db8::1")
    assert report["ipv6"] == "2001:db8::1"
    assert report["ipv4"] == ip_info.NOT_AVAILABLE


def test_build_report_rejects_invalid_ip():
    with pytest.raises(ValueError):
        ip_info.build_report("999.1.1.1")


def test_build_report_uses_na_when_details_missing(monkeypatch):
    patch_get_json(monkeypatch, {})
    report = ip_info.build_report("8.8.8.8")
    assert report["isp"] == "N/A"
    assert report["city"] == "N/A"


def test_format_report_shows_every_field():
    report = dict.fromkeys(ip_info.FIELDS, "X")
    text = ip_info.format_report(report)
    for label in ("IPv4 Address", "IPv6 Address", "ISP / Org", "ASN",
                  "Country", "City, Region", "Timezone"):
        assert label in text


# ---------- Feature 2: export ----------

def sample_report():
    return {
        "ipv4": "8.8.8.8", "ipv6": ip_info.NOT_AVAILABLE,
        "isp": "Example ISP", "asn": "AS64500", "country": "Philippines",
        "country_code": "PH", "city": "Manila", "region": "Metro Manila",
        "timezone": "Asia/Manila",
    }


def test_export_json_round_trip(tmp_path):
    path = tmp_path / "report.json"
    ip_info.export_json(sample_report(), str(path))
    assert json.loads(path.read_text(encoding="utf-8")) == sample_report()


def test_export_csv_has_header_and_one_row(tmp_path):
    path = tmp_path / "report.csv"
    ip_info.export_csv(sample_report(), str(path))
    with open(path, encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert list(rows[0].keys()) == ip_info.FIELDS
    assert len(rows) == 1
    assert rows[0]["ipv4"] == "8.8.8.8"


# ---------- lookup() used by the window ----------

def test_lookup_blank_means_own_ip(monkeypatch):
    patch_get_json(monkeypatch, {
        ip_info.IPV4_URL: {"ip": "203.0.113.5"},
        ip_info.OWN_DETAILS_URL: DETAILS,
    })
    report, error = ip_info.lookup("   ")
    assert error is None
    assert report["ipv4"] == "203.0.113.5"


def test_lookup_valid_ip_strips_spaces(monkeypatch):
    patch_get_json(monkeypatch, {})
    report, error = ip_info.lookup("  8.8.8.8 ")
    assert error is None
    assert report["ipv4"] == "8.8.8.8"


def test_lookup_invalid_ip_returns_error_message():
    report, error = ip_info.lookup("hello")
    assert report is None
    assert "not a valid" in error


# ---------- command line ----------

def test_main_rejects_invalid_ip(capsys):
    assert ip_info.main(["not-an-ip"]) == 1
    assert "not a valid" in capsys.readouterr().out


def test_main_prints_report(monkeypatch, capsys):
    patch_get_json(monkeypatch, {})
    assert ip_info.main(["8.8.8.8"]) == 0
    assert "PUBLIC IP INFORMATION" in capsys.readouterr().out


def test_main_exports_files(monkeypatch, tmp_path, capsys):
    patch_get_json(monkeypatch, {})
    json_path = tmp_path / "out.json"
    csv_path = tmp_path / "out.csv"
    code = ip_info.main(["8.8.8.8", "--json", str(json_path),
                         "--csv", str(csv_path)])
    assert code == 0
    assert json_path.exists()
    assert csv_path.exists()
    assert "Saved JSON report" in capsys.readouterr().out
