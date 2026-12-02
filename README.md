# GhostCheck

GhostCheck checks a webpage for broken links, missing images, and a missing title. Filter its findings by status and export the evidence as Markdown. The Moonfall example lets you try the report with a fictional site and deterministic responses.

## Run locally

Use Python 3.9 or later. The app has no external Python dependencies.

```sh
python -m ghostcheck.server
```

Open [GhostCheck on port 8410](http://127.0.0.1:8410). The example loads automatically. To run a live audit, enter the URL of a public webpage.

```sh
python -m unittest discover -s tests -v
```

## Audit scope

GhostCheck reads the original HTML and checks up to 30 unique same-origin links and image URLs. It resolves relative URLs against the page that actually responded and uses a valid HTML base URL when the document provides one. The report includes missing titles and image sources, missing resources with the observed HTTP status, and warnings for redirects or restricted requests. It also shows how many references were skipped because they were off site or over the limit. Rendering JavaScript, authenticating, decoding returned images and probing individual `srcset` candidates are outside the audit scope.

## Deploy

### Vercel

Import the repository using the Hobby plan and keep the default project root.
The static dashboard is served from `public/`, and Python functions use the
same audit implementation as the local server. The repository contains the
deployment configuration in `vercel.json`.

```sh
python scripts/smoke.py https://YOUR-APP.vercel.app --live-url https://example.com/
```

### Docker

The Docker image exposes port 8410. On a container host, route HTTPS to the application port and set the health check to `/health`. The live audit needs outbound DNS and public HTTP/HTTPS access.

```sh
docker build -t ghostcheck .
docker run --rm -p 127.0.0.1:8410:8410 ghostcheck
```

The root `render.yaml` declares a free Docker web service with the same health route. After deploying the Blueprint from GitHub, verify the service, example report, and a live page from outside the deployment environment.

```sh
python scripts/smoke.py https://YOUR-APP.onrender.com --live-url https://example.com/
```

Free instances can take time to wake. The smoke check allows up to 75 seconds for the first response. For a judge walkthrough and the Kiro implementation write-up, see [Kiroween submission](docs/kiroween.md).

The project uses the [MIT License](./LICENSE).
