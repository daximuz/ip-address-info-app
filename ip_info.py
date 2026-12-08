"""
IP Address Info App (Project Activity 4 version)

Shows the public IPv4 and IPv6 address, ISP, ASN, country and location.

New features in this version (taken from the Activity 3 backlog):
  1. Look up ANY IPv4 or IPv6 address, not only your own.
  2. Export the result to a JSON and/or CSV file.
  3. Automatic retry with backoff when an API call fails.
  4. A simple desktop window (gui.py) so no command line is needed.

APIs used: ipify (own public IPv4/IPv6) and ipapi.co (details).

Usage:
  python ip_info.py                         your own public IP
  python ip_info.py 8.8.8.8                 look up any IP address
  python ip_info.py --json out.json         also save a JSON report
  python ip_info.py 8.8.8.8 --csv out.csv   look up an IP and save a CSV
  python gui.py                             open the desktop window

How to continue this project:
  - Network calls go through get_json(), so retry rules live in one place.
  - build_report() returns a plain dict, so new output formats only need
    a new export_*() function.
  - lookup() is the single entry point used by both the command line
    and the window (gui.py), so both behave the same way.
  - Add a test for every new function in test_ip_info.py. The GitHub
    Actions pipeline blocks merges when any test or lint check fails.
"""
import argparse
import csv
import ipaddress
import json
import time

import requests

IPV4_URL = "https://api.ipify.org?format=json"
IPV6_URL = "https://api6.ipify.org?format=json"
OWN_DETAILS_URL = "https://ipapi.co/json/"
LOOKUP_DETAILS_URL = "https://ipapi.co/{ip}/json/"

TIMEOUT = 5
# ipapi.co often rejects or rate-limits the default python-requests agent.
HEADERS = {"User-Agent": "ip-address-info-app/1.0 (student project)"}
MAX_RETRIES = 3
RETRY_DELAY = 1
RETRY_STATUS_CODES = {429, 500, 502, 503, 504}
NOT_AVAILABLE = "Not available"
FIELDS = [
    "ipv4", "ipv6", "isp", "asn", "country",
    "country_code", "city", "region", "timezone",
]


def get_json(url, retries=MAX_RETRIES, delay=RETRY_DELAY, sleep=time.sleep):
    """Fetch JSON from a URL, retrying when the call fails.

    Retries on connection errors and on HTTP 429/500/502/503/504, waiting
    delay, then 2 x delay, and so on between attempts. Returns None when
    all attempts fail, on other HTTP errors (such as 404), or when the
    reply is not valid JSON.
    """
    for attempt in range(1, retries + 1):
        try:
            response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        except requests.RequestException:
            response = None

        if response is not None:
            if response.status_code == 200:
                try:
                    return response.json()
                except ValueError:
                    return None
            if response.status_code not in RETRY_STATUS_CODES:
                return None

        if attempt < retries:
            sleep(delay * attempt)
    return None


def get_ip(url):
    """Return the public IP from an ipify endpoint, or 'Not available'."""
    data = get_json(url)
    if data and "ip" in data:
        return data["ip"]
    return NOT_AVAILABLE


def get_details(ip=None):
    """Return ISP, ASN and location data from ipapi.co ({} on failure).

    With ip=None the details of the caller's own public IP are returned.
    """
    if ip is None:
        url = OWN_DETAILS_URL
    else:
        url = LOOKUP_DETAILS_URL.format(ip=ip)
    data = get_json(url)
    if not data or data.get("error"):
        return {}
    return data


def build_report(ip=None):
    """Collect everything into one dict (keys are listed in FIELDS).

    Raises ValueError when ip is given but is not a valid IPv4/IPv6 address.
    """
    if ip is None:
        ipv4 = get_ip(IPV4_URL)
        ipv6 = get_ip(IPV6_URL)
    else:
        parsed = ipaddress.ip_address(ip)
        ipv4 = str(parsed) if parsed.version == 4 else NOT_AVAILABLE
        ipv6 = str(parsed) if parsed.version == 6 else NOT_AVAILABLE

    details = get_details(ip)
    return {
        "ipv4": ipv4,
        "ipv6": ipv6,
        "isp": details.get("org", "N/A"),
        "asn": details.get("asn", "N/A"),
        "country": details.get("country_name", "N/A"),
        "country_code": details.get("country_code", "N/A"),
        "city": details.get("city", "N/A"),
        "region": details.get("region", "N/A"),
        "timezone": details.get("timezone", "N/A"),
    }


def lookup(text=""):
    """Look up an IP for a user interface. Returns (report, error_message).

    Blank text means the caller's own public IP. Exactly one of the two
    values returned is None.
    """
    text = (text or "").strip()
    try:
        return build_report(text or None), None
    except ValueError:
        return None, f"'{text}' is not a valid IPv4 or IPv6 address."


def format_report(report):
    """Return the report as a printable table."""
    line = "=" * 45
    rows = [
        line,
        "        PUBLIC IP INFORMATION",
        line,
        f"IPv4 Address : {report['ipv4']}",
        f"IPv6 Address : {report['ipv6']}",
        f"ISP / Org    : {report['isp']}",
        f"ASN          : {report['asn']}",
        f"Country      : {report['country']} ({report['country_code']})",
        f"City, Region : {report['city']}, {report['region']}",
        f"Timezone     : {report['timezone']}",
        line,
    ]
    return "\n".join(rows)


def export_json(report, path):
    """Save the report to a JSON file."""
    with open(path, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=2)


def export_csv(report, path):
    """Save the report to a CSV file (header row plus one data row)."""
    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerow(report)


def parse_args(argv=None):
    """Read the command-line options."""
    parser = argparse.ArgumentParser(
        description="Show public IP information for you or any IP address.")
    parser.add_argument(
        "ip", nargs="?", default=None,
        help="IPv4 or IPv6 address to look up (default: your own public IP)")
    parser.add_argument("--json", metavar="FILE",
                        help="save the result to a JSON file")
    parser.add_argument("--csv", metavar="FILE",
                        help="save the result to a CSV file")
    return parser.parse_args(argv)


def main(argv=None):
    """Run the app. Returns 0 on success and 1 on invalid input."""
    args = parse_args(argv)
    report, error = lookup(args.ip)
    if error:
        print(f"Error: {error}")
        return 1

    print(format_report(report))
    if args.json:
        export_json(report, args.json)
        print(f"Saved JSON report to {args.json}")
    if args.csv:
        export_csv(report, args.csv)
        print(f"Saved CSV report to {args.csv}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
