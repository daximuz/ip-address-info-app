# IP Address Info App

A Python command-line app that shows the public IPv4 and IPv6 address, ISP,
ASN, country, city and timezone for your computer or for any IP address.

## Features
- Look up your own public IP or any IPv4/IPv6 address
- Export the result to JSON and/or CSV
- Automatic retry with backoff when an API call fails (HTTP 429, 5xx, timeouts)
- Simple desktop window (`gui.py`) so no command line is needed
- Automated tests and CI/CD with GitHub Actions

## How to run
1. Install Python 3.10 or newer
2. `pip install -r requirements.txt`
3. Run it:

```
python ip_info.py                          your own public IP
python ip_info.py 8.8.8.8                  look up any IP
python ip_info.py --json out.json          save a JSON report
python ip_info.py 8.8.8.8 --csv out.csv    look up an IP and save a CSV
python gui.py                              open the desktop window
```

The window uses tkinter, which comes with Python on Windows.

## How to run the tests
```
pip install -r requirements-dev.txt
flake8 ip_info.py gui.py test_ip_info.py --max-line-length=100
python -m pytest --cov=ip_info --cov-fail-under=80 -v
```
The tests use fakes instead of the real APIs, so they need no internet.

## CI/CD pipeline
`.github/workflows/ci.yml` runs on every push and pull request: install
dependencies, lint with flake8, run pytest on Python 3.10, 3.11 and 3.12,
and fail if coverage is below 80%. Branch protection on `main` requires
these checks to pass before a pull request can be merged.

## APIs used
- ipify (public IPv4 and IPv6)
- ipapi.co (ISP, ASN, location, timezone)

## Backlog for the next revision
- Web version
- Colored table output in the command line
- Reverse DNS and VPN detection
- Look up many IPs from a file
- Cache results to reduce API calls

## Team 101 Algorithm
- John R. Sancho: scrum leader, CI/CD and Git
- Ralph Jerold D.V. Geralde: recorder, test cases and documentation
- Jasper Lewis P. Enierga: developer, application features and window

## Decisions
- Chose GitHub Actions over Jenkins and CircleCI because the code is already
  on GitHub, it needs no server, and it is free for public repositories.
- Network calls are isolated in `get_json()` so they can be replaced by fakes
  in tests.
