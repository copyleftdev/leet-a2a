"""Scope matcher for recon runs: a target is probed only if a program rule allows it.

Rules (in_scope / out_of_scope), each one of:
  app.example.com   exact hostname
  *.example.com     any subdomain at any depth, never the apex example.com
  203.0.113.5       one IPv4 address
  203.0.113.0/28    IPv4 block, /16 or narrower

out_of_scope always wins. A hostname must also resolve only to addresses the scope allows:
private, loopback, link-local and other non-public addresses count only when an in_scope IP rule
names them explicitly.
"""
import ipaddress
import re
import socket

KEYS = {"program", "authorized", "in_scope", "out_of_scope", "targets", "ports", "rate", "portscan", "headers"}
MAX_TARGETS = 16
MAX_RULES = 64
MAX_PORTS_SCAN = 32
MAX_PORTS_WEB = 4
MAX_RATE = 50  # requests per second per tool
DEFAULT_RATE = 5
MIN_PREFIX = 16
WEB_PORTS = [80, 443]
SCAN_PORTS = [22, 23, 53, 80, 443, 1900, 5000, 5555, 8008, 8009, 8080, 8443, 9000]
MAX_HEADERS = 4
LABEL = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")
HEADER_NAME = re.compile(r"^[A-Za-z0-9-]{1,64}$")


class ScopeError(ValueError):
    pass


def host(value, what="hostname"):
    if not isinstance(value, str):
        raise ScopeError(f"{what} {value!r} is not a string")
    name = value.strip().lower().rstrip(".")
    if (name != value.lower().rstrip(".") or not name or not name.isascii()
            or not all(LABEL.match(label) for label in name.split("."))):
        raise ScopeError(f"{value!r} is not a plain ASCII hostname (use punycode, no ports, paths or spaces)")
    return name


def ipv4(value):
    try:
        return ipaddress.IPv4Address(value)
    except ValueError:
        return None


def rule(text):
    """Parse one rule into (kind, value)."""
    if not isinstance(text, str):
        raise ScopeError(f"rule {text!r} is not a string")
    if "/" in text:
        try:
            net = ipaddress.IPv4Network(text, strict=True)
        except ValueError:
            raise ScopeError(f"{text!r} is not an IPv4 block") from None
        if net.prefixlen < MIN_PREFIX:
            raise ScopeError(f"{text} is broader than /{MIN_PREFIX}")
        return ("net", net)
    if ipv4(text) is not None:
        return ("net", ipaddress.IPv4Network(text + "/32"))
    if text.startswith("*."):
        suffix = host(text[2:], "wildcard base")
        if "." not in suffix:
            raise ScopeError(f"{text!r} is too broad; name a registered domain such as *.example.com")
        return ("wild", suffix)
    if "*" in text:
        raise ScopeError(f"{text!r}: wildcards are allowed only as a leading '*.'")
    return ("exact", host(text))


def matches(parsed, kind, value):
    """Does a parsed rule cover a target of kind 'host' (str) or 'ip' (IPv4Address)?"""
    rkind, rvalue = parsed
    if kind == "ip":
        return rkind == "net" and value in rvalue
    if rkind == "exact":
        return value == rvalue
    if rkind == "wild":
        return value.endswith("." + rvalue)
    return False


def rules(raw, key, required):
    items = raw.get(key, [])
    if not isinstance(items, list) or (required and not items) or len(items) > MAX_RULES:
        raise ScopeError(f"{key} must be a list of 1 to {MAX_RULES} rules" if required
                         else f"{key} must be a list of at most {MAX_RULES} rules")
    return [(text, rule(text)) for text in items]


def first_match(parsed, kind, value):
    return next((text for text, p in parsed if matches(p, kind, value)), None)


def resolve(name):
    try:
        info = socket.getaddrinfo(name, None, family=socket.AF_INET, type=socket.SOCK_STREAM)
    except OSError:
        raise ScopeError(f"{name} does not resolve") from None
    return sorted({ipaddress.IPv4Address(item[4][0]) for item in info})


def headers(raw):
    value = raw.get("headers", {})
    if not isinstance(value, dict) or len(value) > MAX_HEADERS:
        raise ScopeError(f"headers must be an object with at most {MAX_HEADERS} entries")
    for name, text in value.items():
        if not HEADER_NAME.match(name) or not isinstance(text, str) or not 0 < len(text) <= 200 \
                or any(ord(c) < 32 or ord(c) == 127 for c in text):
            raise ScopeError(f"header {name!r} is malformed")
    return dict(value)


def load(raw, resolver=resolve):
    """Validate a scope document. Returns the plan, or raises ScopeError and nothing runs."""
    if not isinstance(raw, dict):
        raise ScopeError("scope must be a JSON object")
    extra = set(raw) - KEYS
    if extra:
        raise ScopeError(f"unknown scope keys: {sorted(extra)}")
    if raw.get("authorized") is not True:
        raise ScopeError('set "authorized": true to attest the program or owner permits this testing')
    program = raw.get("program", "")
    if not isinstance(program, str) or len(program) > 80:
        raise ScopeError("program must be a short string")
    allow, deny = rules(raw, "in_scope", True), rules(raw, "out_of_scope", False)
    targets = raw.get("targets")
    if not isinstance(targets, list) or not targets or len(targets) > MAX_TARGETS:
        raise ScopeError(f"targets must be a list of 1 to {MAX_TARGETS} hostnames or IPv4 addresses")

    plan, seen = [], set()
    for target in targets:
        address = ipv4(target) if isinstance(target, str) else None
        kind, value = ("ip", address) if address is not None else ("host", host(target, "target"))
        key = str(value)
        if key in seen:
            continue
        seen.add(key)
        allowed_by = first_match(allow, kind, value)
        if allowed_by is None:
            raise ScopeError(f"{key} is not covered by any in_scope rule")
        blocked = first_match(deny, kind, value)
        if blocked:
            raise ScopeError(f"{key} is excluded by out_of_scope rule {blocked}")
        resolved = [address] if kind == "ip" else resolver(value)
        if not resolved:
            raise ScopeError(f"{key} resolves to no addresses")
        if kind == "host":
            for addr in resolved:
                blocked = first_match(deny, "ip", addr)
                if blocked:
                    raise ScopeError(f"{key} resolves to {addr}, excluded by out_of_scope rule {blocked}")
                if not addr.is_global and first_match(allow, "ip", addr) is None:
                    raise ScopeError(f"{key} resolves to non-public {addr}, which no in_scope IP rule names")
        plan.append({"target": key, "kind": kind, "resolved": [str(a) for a in resolved],
                     "allowed_by": allowed_by})

    portscan = raw.get("portscan", False)
    if type(portscan) is not bool:
        raise ScopeError("portscan must be true or false")
    ports = raw.get("ports", SCAN_PORTS if portscan else WEB_PORTS)
    limit = MAX_PORTS_SCAN if portscan else MAX_PORTS_WEB
    if (not isinstance(ports, list) or not ports or len(ports) > limit
            or any(type(p) is not int or not 1 <= p <= 65535 for p in ports)):
        raise ScopeError(f"ports must be 1 to {limit} integers in 1-65535 (portscan is {'on' if portscan else 'off'})")
    rate = raw.get("rate", DEFAULT_RATE)
    if type(rate) is not int or not 1 <= rate <= MAX_RATE:
        raise ScopeError(f"rate must be an integer from 1 to {MAX_RATE}")
    return {"program": program, "targets": plan, "ports": sorted(set(ports)), "rate": rate,
            "portscan": portscan, "headers": headers(raw)}
