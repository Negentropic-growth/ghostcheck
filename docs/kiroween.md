# GhostCheck on Devpost

## Project overview

**Project name** GhostCheck

**Category** Costume Contest

**Elevator pitch** GhostCheck finds broken links, missing images, and missing page titles before launch. Filter the evidence and share it with your team as Markdown.

**Built with** Python, HTML, CSS, JavaScript, Kiro CLI

## Project story

### Inspiration

A broken checkout link or a missing product image can survive a redesign because reviewing a page by hand takes time. GhostCheck gives a designer or maintainer a quick QA pass before sharing a page.

### What it does

Enter a public page URL to check its title and same-origin links and images. The report groups findings by severity and shows the HTTP result or the structural issue behind each entry. An export turns the report into a Markdown file ready to share with the person fixing the page. The built-in Moonfall example lets judges try the report immediately.

### How we built it

A dependency-free Python service reads the page HTML, resolves relative references, and checks a bounded set of resources in parallel. The frontend uses HTML, CSS and JavaScript. The haunted design ties the theme to the work with an illustrated ghost, a 404 motif, and status colors paired with text labels.

### Challenges

A crawler can be blocked even when the page works for visitors. GhostCheck puts restricted or uncertain results under warnings and shows the response code when available. The live audit is bounded to a single HTML page and distinguishes skipped off-site references from completed checks.

### How Kiro was used

Kiro CLI reviewed the audit parser and drafted the logic and regression case for images with missing source attributes. The shipped implementation groups those elements into one finding for the page, exempts images that provide `srcset`, and keeps HTTP checks for ordinary image URLs. The regression case exercises missing and blank attributes, a responsive image, a reachable image, and one that returns HTTP 404. The requirements are included in `.kiro/specs/image-source/requirements.md`.

## Testing instructions for judges

1. Open the GhostCheck app. The Moonfall example loads immediately after the service wakes up and needs no account.
2. Select **Issues**. The example contains a missing title, an HTTP 404 link, and an HTTP 410 image. Select **Warnings** to see a redirect and a restricted request.
3. Select **Export Markdown**. The full report is available to read, copy, or download, even when a filter is active.
4. Enter `https://example.com/` or another publicly reachable HTML page and select **Run audit**. The resulting heading changes to **Audit report**. A basic public page may have only one same-origin check.

## YouTube metadata

**Title** GhostCheck | Kiroween 2026 Demo

**Description** GhostCheck finds broken links, missing images, and missing page titles. This walkthrough shows the Moonfall example, issue filters, Markdown evidence, and the image-source feature developed with Kiro CLI for the Costume Contest category.
