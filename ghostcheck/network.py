"""HTTP requests for single-page quality checks."""

import http.client
import ipaddress
import re
import socket
import ssl
import time
from urllib.parse import quote, urljoin, urlsplit, urlunsplit


MAX_HTML = 1024 * 1024
REDIRECTS = {301, 302, 303, 307, 308}
USER_AGENT = "GhostCheck/1.0 (single-page link checker)"
TLS = ssl.create_default_context()


def normalize_url(raw):
    url = raw.strip()
    if not url or len(url) > 2048 or re.search(r"[\x00-\x20\x7f\\]", url):
        raise ValueError("Enter a valid public webpage URL.")
    if "://" not in url and not re.match(r"^(?:file|data|javascript|mailto|ftp):", url, re.I):
        url = "https://" + url
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None:
        raise ValueError("Use an HTTP or HTTPS URL without account credentials.")
    port = 443 if parts.scheme == "https" else 80
    if parts.port not in (None, port):
        raise ValueError("Use the default HTTP or HTTPS port.")
    hostname = parts.hostname.rstrip(".").encode("idna").decode("ascii")
    if "%" in hostname or not hostname or ("." not in hostname and ":" not in hostname):
        raise ValueError("Enter a public hostname or public IP address.")
    if ":" in hostname:
        hostname = "[" + hostname + "]"
    return urlunsplit((parts.scheme, hostname.lower(), quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~"), quote(parts.query, safe="/?:@!$&'()*+,;=%-._~"), ""))


def origin(url):
    parts = urlsplit(url)
    return parts.scheme, parts.netloc


def is_public_ip(address):
    if not address.is_global or address.is_multicast or address.is_reserved:
        return False
    if address.version == 6:
        return (
            address in ipaddress.ip_network("2000::/3")
            and address not in ipaddress.ip_network("2001::/23")
            and address not in ipaddress.ip_network("2002::/16")
        )
    return True


def public_addresses(host, port):
    records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    addresses = list(dict.fromkeys(row[4][0] for row in records))
    if not addresses or any(not is_public_ip(ipaddress.ip_address(ip)) for ip in addresses):
        raise ValueError("Only publicly reachable web addresses can be checked.")
    return addresses


def connect(url, timeout):
    parts = urlsplit(url)
    use_tls = parts.scheme == "https"
    port = 443 if use_tls else 80
    addresses = public_addresses(parts.hostname, port)
    deadline = time.monotonic() + timeout
    for address in addresses:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        sock = None
        try:
            sock = socket.create_connection((address, port), min(remaining, 1.8))
            if use_tls:
                sock = TLS.wrap_socket(sock, server_hostname=parts.hostname)
            sock.settimeout(max(0.1, deadline - time.monotonic()))
            connection = http.client.HTTPConnection(parts.hostname, port, timeout=timeout)
            connection.sock = sock
            return connection
        except OSError:
            if sock is not None:
                sock.close()
    raise OSError("Could not connect to the website.")


def request(url, method, *, with_html=False, same_origin=None):
    current = normalize_url(url)
    deadline = time.monotonic() + 5
    for _ in range(4):
        if same_origin is not None and origin(current) != same_origin:
            raise ValueError("The resource redirects to another site.")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("The website took too long to respond.")
        connection = connect(current, remaining)
        try:
            parts = urlsplit(current)
            target = parts.path + ("?" + parts.query if parts.query else "")
            connection.request(method, target, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity", "Connection": "close"})
            with connection.getresponse() as response:
                code = response.status
                location = response.getheader("Location")
                if code in REDIRECTS and location:
                    current = normalize_url(urljoin(current, location))
                    continue
                if not with_html:
                    return code, current
                if code != 200:
                    raise ValueError(f"The page returned HTTP {code}.")
                if response.headers.get_content_type() not in {"text/html", "application/xhtml+xml"}:
                    raise ValueError("Choose a webpage with an HTML document.")
                raw = bytearray()
                while len(raw) <= MAX_HTML:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("The website took too long to respond.")
                    chunk = response.read1(min(65536, MAX_HTML + 1 - len(raw)))
                    if not chunk:
                        break
                    raw.extend(chunk)
                if len(raw) > MAX_HTML:
                    raise ValueError("This page exceeds the 1 MB HTML limit.")
                charset = response.headers.get_content_charset() or "utf-8"
                try:
                    return current, raw.decode(charset, errors="replace")
                except LookupError:
                    return current, raw.decode("utf-8", errors="replace")
        finally:
            connection.close()
    raise ValueError("The website redirected too many times.")


def fetch_page(url):
    return request(url, "GET", with_html=True)


def probe_resource(url):
    host_origin = origin(url)
    code, final = request(url, "HEAD", same_origin=host_origin)
    if code in {400, 403, 405, 501}:
        return request(url, "GET", same_origin=host_origin)
    return code, final
