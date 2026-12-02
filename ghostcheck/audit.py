"""Extract page references and turn observations into a report."""

from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from html.parser import HTMLParser
from urllib.parse import urljoin

from .network import normalize_url, origin


RESOURCE_LIMIT = 30


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = []
        self.in_title = False
        self.base = None
        self.resources = []
        self.images_without_source = 0

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "title":
            self.in_title = True
        if tag == "base" and self.base is None:
            self.base = values.get("href")
        if tag == "a":
            self.resources.append(("Link", values.get("href")))
        if tag == "img":
            src = (values.get("src") or "").strip()
            srcset = (values.get("srcset") or "").strip()
            if src:
                self.resources.append(("Image", src))
            elif not srcset:
                self.images_without_source += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title.append(data)


def check_resource(resource, probe):
    kind, url = resource
    try:
        code, final_url = probe(url)
    except (OSError, ValueError, HTTPException) as error:
        evidence = str(error) if isinstance(error, ValueError) else "The request could not be verified."
        return {"kind": kind, "url": url, "status": "warning", "code": None, "detail": evidence}
    if code in (404, 410):
        status, detail = "issue", "Resource was not found."
    elif code in (401, 403, 429):
        status, detail = "warning", "The website restricted the check."
    elif code >= 400:
        status, detail = "issue", "The server returned an error."
    elif final_url != url:
        status, detail = "warning", "Resource redirects to a different URL."
    elif 200 <= code < 300:
        status, detail = "healthy", "Resource is reachable."
    else:
        status, detail = "warning", "The response did not confirm availability."
    return {"kind": kind, "url": url, "status": status, "code": code, "detail": detail, "finalUrl": final_url}


def audit_page(url, fetch_page, probe, *, example=False):
    url = normalize_url(url)
    final_url, html = fetch_page(url)
    parser = PageParser()
    parser.feed(html)
    parser.close()
    title = " ".join("".join(parser.title).split())[:300]
    checks = [{
        "kind": "Title", "url": final_url, "status": "healthy" if title else "issue",
        "code": None, "detail": title or "The page is missing a title.",
    }]
    missing = parser.images_without_source
    if missing:
        subject = "1 image is" if missing == 1 else f"{missing} images are"
        checks.append({
            "kind": "Image", "url": final_url, "status": "issue", "code": None,
            "detail": f"{subject} missing a source (src or srcset).",
        })
    skipped = {"external": 0, "overLimit": 0}
    try:
        base = normalize_url(urljoin(final_url, (parser.base or "").strip()))
    except ValueError:
        base = final_url
    seen = set()
    candidates = []
    for kind, reference in parser.resources:
        if not reference or not reference.strip() or reference.lstrip().startswith("#"):
            continue
        try:
            resolved = normalize_url(urljoin(base, reference.strip()))
        except ValueError:
            continue
        key = (kind, resolved)
        if key in seen or resolved == final_url:
            continue
        seen.add(key)
        if origin(resolved) != origin(final_url):
            skipped["external"] += 1
        else:
            candidates.append(key)

    skipped["overLimit"] = max(0, len(candidates) - RESOURCE_LIMIT)
    with ThreadPoolExecutor(max_workers=6) as workers:
        checks.extend(workers.map(lambda item: check_resource(item, probe), candidates[:RESOURCE_LIMIT]))
    counts = {
        "checked": len(checks),
        "issues": sum(row["status"] == "issue" for row in checks),
        "warnings": sum(row["status"] == "warning" for row in checks),
        "healthy": sum(row["status"] == "healthy" for row in checks),
    }
    return {"url": url, "finalUrl": final_url, "title": title, "example": example, "checks": checks, "counts": counts, "skipped": skipped}
