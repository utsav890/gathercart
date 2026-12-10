from dataclasses import dataclass
import ipaddress
import re
import socket
from typing import Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

ALLOWED_SCHEMES = {"http", "https"}
BLOCKED_SCHEMES = {"javascript", "file", "data", "vbscript", "about", "blob", "ftp", "gopher"}

CLOUD_METADATA_HOSTS = {
    "169.254.169.254",
    "metadata.google.internal",
    "metadata.goog",
    "100.100.100.200",
    "fd00:ec2::254",
}

LOCAL_HOSTS = {"localhost", "localhost.localdomain", "127.0.0.1", "0.0.0.0", "::1"}

TRACKING_QUERY_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "ref",
    "ref_",
    "tag",
    "affid",
    "mc_cid",
    "mc_eid",
    "srsltid",
}

SHORTENER_DOMAINS = {
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "goo.gl",
    "ow.ly",
    "is.gd",
    "buff.ly",
    "rb.gy",
    "shorturl.at",
    "amzn.to",
    "fkrt.it",
}


class UnsafeUrlError(ValueError):
    """Raised when a URL fails format or SSRF safety validation."""


@dataclass
class ValidatedLink:
    original_url: str
    canonical_url: str
    domain: str
    scheme: str
    is_suspicious: bool
    warning_reason: Optional[str]


def is_ip_disallowed(ip_str: str) -> bool:
    """Return True if the IP is private, loopback, link-local, reserved, multicast, or unspecified."""
    try:
        ip = ipaddress.ip_address(ip_str.strip("[]"))
    except ValueError:
        return True

    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
        return True

    # Carrier-grade NAT 100.64.0.0/10
    if isinstance(ip, ipaddress.IPv4Address) and ip in ipaddress.ip_network("100.64.0.0/10"):
        return True

    return False


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
        return True
    except ValueError:
        return False


def validate_dns_safe(hostname: str) -> None:
    """Resolve hostname via DNS and block any private/reserved/metadata IP (DNS rebinding guard)."""
    if _is_ip_literal(hostname):
        if is_ip_disallowed(hostname):
            raise UnsafeUrlError("Direct private, loopback, or reserved IP addresses are not permitted.")
        return

    try:
        addr_infos = socket.getaddrinfo(hostname, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise UnsafeUrlError("Domain could not be resolved.") from exc

    if not addr_infos:
        raise UnsafeUrlError("Domain resolved to no addresses.")

    for info in addr_infos:
        resolved_ip = info[4][0]
        if is_ip_disallowed(resolved_ip):
            raise UnsafeUrlError("Domain resolves to a private or restricted network address.")


def validate_product_url(
    raw_url: str,
    *,
    require_https: bool = False,
    resolve_dns: bool = False,
) -> ValidatedLink:
    """Validate URL format, scheme, SSRF safety, and return canonicalized URL."""
    candidate = (raw_url or "").strip()
    if not candidate:
        raise UnsafeUrlError("Product URL is required.")
    if len(candidate) > 2048:
        raise UnsafeUrlError("Product URL is too long (max 2048 characters).")

    lower = candidate.lower()
    for scheme in BLOCKED_SCHEMES:
        if lower.startswith(f"{scheme}:"):
            raise UnsafeUrlError(f"Blocked URL scheme '{scheme}:' is not permitted.")

    parsed = urlparse(candidate)
    scheme = parsed.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise UnsafeUrlError("Only http:// and https:// URLs are permitted.")
    if require_https and scheme != "https":
        raise UnsafeUrlError("Only HTTPS URLs are permitted for automated retrieval.")

    if not parsed.netloc or not parsed.hostname:
        raise UnsafeUrlError("Product URL must include a valid domain name.")
    if parsed.username or parsed.password:
        raise UnsafeUrlError("URLs with embedded credentials are not permitted.")

    hostname = parsed.hostname.lower().strip(".")
    if hostname in LOCAL_HOSTS or hostname in CLOUD_METADATA_HOSTS or hostname.endswith(".local") or hostname.endswith(".internal"):
        raise UnsafeUrlError("Local, internal, or cloud metadata URLs are not permitted.")

    if _is_ip_literal(hostname):
        if is_ip_disallowed(hostname):
            raise UnsafeUrlError("Private, loopback, or reserved IP addresses are not permitted.")
    elif not re.match(r"^[a-z0-9.-]+\.[a-z]{2,}$", hostname):
        raise UnsafeUrlError("Product URL domain appears invalid.")

    if resolve_dns:
        validate_dns_safe(hostname)

    warnings = []
    if scheme != "https":
        warnings.append("Uses unencrypted HTTP instead of HTTPS.")
    if _is_ip_literal(hostname):
        warnings.append("Points directly to an IP address instead of a store domain.")

    clean_domain = hostname[4:] if hostname.startswith("www.") else hostname
    if clean_domain in SHORTENER_DOMAINS:
        warnings.append("Uses a URL shortener; automated extraction is skipped for safety.")
    if "xn--" in hostname:
        warnings.append("Contains punycode characters; verify the destination domain carefully.")

    filtered_query = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in TRACKING_QUERY_PARAMS
    ]
    filtered_query.sort()
    normalized_path = parsed.path.rstrip("/") or "/"
    canonical_url = urlunparse(
        ("https", clean_domain, normalized_path, "", urlencode(filtered_query), "")
    )

    return ValidatedLink(
        original_url=candidate,
        canonical_url=canonical_url,
        domain=clean_domain,
        scheme=scheme,
        is_suspicious=len(warnings) > 0,
        warning_reason=" ".join(warnings) if warnings else None,
    )
