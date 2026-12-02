"""A fictional shop used to demonstrate findings without external requests."""

from .audit import audit_page


EXAMPLE_URL = "https://moonfall.example/"
EXAMPLE_HTML = """
<html lang="en"><head></head><body>
<nav>
  <a href="/shop">Shop</a><a href="/shipping">Shipping</a>
  <a href="/fall-2025">Last year's collection</a><a href="/members">Members</a>
  <a href="/about">About</a><a href="https://external.example/">Partner store</a>
</nav>
<img src="/images/lantern.png" alt="Lantern">
<img src="/images/old-poster.png" alt="Halloween poster">
</body></html>
"""
RESPONSES = {
    "/shop": (200, "/shop"),
    "/shipping": (404, "/shipping"),
    "/fall-2025": (200, "/collections/autumn"),
    "/members": (403, "/members"),
    "/about": (200, "/about"),
    "/images/lantern.png": (200, "/images/lantern.png"),
    "/images/old-poster.png": (410, "/images/old-poster.png"),
}


def example_report():
    def probe(url):
        code, path = RESPONSES[url.removeprefix(EXAMPLE_URL.rstrip("/"))]
        return code, EXAMPLE_URL.rstrip("/") + path

    return audit_page(EXAMPLE_URL, lambda _: (EXAMPLE_URL, EXAMPLE_HTML), probe, example=True)
