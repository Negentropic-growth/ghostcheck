import importlib.util
import ipaddress
import unittest


BASE = "https://site.example/"


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec("ghostcheck.audit"), "Audit engine must exist")
        self.audit = importlib.import_module("ghostcheck.audit")

    def test_checks_missing_title_and_broken_same_origin_resources(self):
        html = """
        <a href="/broken#intro">Broken</a><a href="/broken">Same URL</a>
        <img src="/missing.png" alt="Poster"><a href="https://other.example/">Other</a>
        """
        statuses = {"/broken": 404, "/missing.png": 410}
        result = self.audit.audit_page(BASE, lambda _: (BASE, html), lambda url: (statuses[url.removeprefix(BASE.rstrip("/"))], url))
        self.assertEqual(result["counts"], {"checked": 3, "issues": 3, "warnings": 0, "healthy": 0})
        self.assertEqual([row["status"] for row in result["checks"]], ["issue", "issue", "issue"])
        self.assertEqual(result["skipped"]["external"], 1)

    def test_ignores_unsupported_links_and_distinguishes_unverified_results(self):
        html = '<title>Example &amp; Co.</title><a href="mailto:a@example.com">Email</a><a href="/gated">Member area</a>'
        result = self.audit.audit_page(BASE, lambda _: (BASE, html), lambda url: (403, url))
        self.assertEqual(result["title"], "Example & Co.")
        self.assertEqual(result["checks"][1]["status"], "warning")
        self.assertEqual(result["checks"][1]["code"], 403)
        self.assertEqual(result["counts"]["issues"], 0)

    def test_resolves_relative_urls_against_final_page_and_report_redirects(self):
        final_url = BASE + "docs/index.html"
        html = '<title>Docs</title><a href="old.html">Old guide</a>'
        result = self.audit.audit_page(
            BASE, lambda _: (final_url, html),
            lambda url: (200, url.replace("old.html", "new.html")),
        )
        link = result["checks"][1]
        self.assertEqual(link["url"], BASE + "docs/old.html")
        self.assertEqual(link["finalUrl"], BASE + "docs/new.html")
        self.assertEqual(link["status"], "warning")

    def test_groups_images_with_missing_sources_without_probing_them(self):
        final_url = BASE + "catalog"
        html = """
        <title>Catalog</title>
        <img alt="Missing attributes">
        <img src=" " srcset="\t" alt="Blank attributes">
        <img srcset="/responsive.png 2x" alt="Responsive">
        <img src="/poster.png" alt="Working poster">
        <img src="/gone.png" alt="Broken poster">
        """
        probed = []

        def probe(url):
            probed.append(url)
            return (404 if url.endswith("gone.png") else 200), url

        result = self.audit.audit_page(BASE, lambda _: (final_url, html), probe)
        self.assertCountEqual(probed, [BASE + "poster.png", BASE + "gone.png"])
        image_checks = [row for row in result["checks"] if row["kind"] == "Image"]
        self.assertEqual(len(image_checks), 3)
        self.assertEqual(image_checks[0], {
            "kind": "Image", "url": final_url, "status": "issue", "code": None,
            "detail": "2 images are missing a source (src or srcset).",
        })
        self.assertEqual([row["code"] for row in image_checks[1:]], [200, 404])

    def test_malformed_base_falls_back_to_the_final_page_url(self):
        final_url = BASE + "docs/index.html"
        html = '<base href="https://[broken"><title>Docs</title><a href="guide.html">Guide</a>'
        result = self.audit.audit_page(BASE, lambda _: (final_url, html), lambda url: (200, url))
        self.assertEqual(result["title"], "Docs")
        self.assertEqual(result["checks"][1]["url"], BASE + "docs/guide.html")


class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec("ghostcheck.network"), "Public request boundary must exist")
        self.network = importlib.import_module("ghostcheck.network")

    def test_blocks_non_web_urls_credentials_and_nonstandard_ports(self):
        for url in ("file:///etc/hosts", "https://user:pass@example.com", "https://example.com:8080/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.network.normalize_url(url)

    def test_disallows_nonpublic_address_ranges(self):
        for address in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "::1", "::ffff:127.0.0.1", "224.0.0.1"):
            with self.subTest(address=address):
                self.assertFalse(self.network.is_public_ip(ipaddress.ip_address(address)))
        self.assertTrue(self.network.is_public_ip(ipaddress.ip_address("1.1.1.1")))

    def test_accepts_host_without_scheme_and_removes_fragment(self):
        self.assertEqual(self.network.normalize_url("example.com/docs#start"), "https://example.com/docs")
