# Missing image source

An image can appear broken even when there is no URL to request. GhostCheck should report a structural issue when an HTML `img` element lacks a nonblank `src` and a nonblank `srcset`. An image with `srcset` should be exempt from the missing-source check. This feature does not add `srcset` parsing or additional HTTP requests.

Report a page-level image issue with the number of affected elements. Its URL should be the final audited page. Distinguish a missing source from the existing HTTP check for an image whose URL is broken. Keep the existing Moonfall counts and the report schema stable. Cover missing and whitespace-only sources, a `srcset`-only image, and a normal `src` image in the regression test.
