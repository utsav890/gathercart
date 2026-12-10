# GatherCart Smart Product Link Intelligence

## Overview

GatherCart's Smart Product Link Intelligence Engine helps users share product links faster by safely detecting store identity, structured product metadata, images, categories, and duplicate entries — while always allowing full manual editing and never bypassing website protections.

## Architecture (`backend/app/services/link_intelligence/`)

- `url_validator.py` — Validates `http://`/`https://` schemes, blocks `javascript:`/`file:`/`data:`, rejects `localhost`, private/reserved IPv4 & IPv6 ranges, cloud metadata endpoints (`169.254.169.254`, `metadata.google.internal`), and guards against DNS rebinding.
- `store_detector.py` — Maps verified domains to store identities and explicit `extraction_support_status` (`permitted_public_metadata`, `best_effort_public`, `restricted_manual_fallback`).
- `metadata_extractor.py` — Safely fetches public HTML (`follow_redirects=False`, re-validating every redirect hop, max 3 hops, 1.5 MB response cap, 6s timeout, `text/html` content-type check, no cookies/JS execution).
- `jsonld_parser.py` — Extracts `schema.org/Product` fields (`name`, `description`, `brand`, `category`, `sku`, `gtin`, `variant`, `image`, `offers`).
- `price_extractor.py` — Extracts prices strictly from structured `offers` or Open Graph price meta tags; never guesses prices from arbitrary page text or EMI/MRP strings.
- `image_extractor.py` — Validates extracted image URLs and filters unsafe schemes.
- `category_classifier.py` — Classifies products into GatherCart's 14 standard categories with method & confidence.
- `product_normalizer.py` — Sanitizes HTML/text and extracts pack sizes.
- `duplicate_detector.py` — Detects duplicates by canonicalized URL, original URL, GTIN, and brand+title (without merging distinct variants).
- `link_preview_service.py` — Orchestrates the preview pipeline (`POST /api/v1/link-preview`).

## Supported vs. Restricted Providers & Limitations

- **Restricted / Manual Fallback (`restricted_manual_fallback`)**: Major marketplaces with bot protection, dynamic location-gated pricing, or login walls (`amazon.in`, `amazon.com`, `flipkart.com`, `myntra.com`, `ajio.com`, `meesho.com`, `nykaa.com`, `zeptonow.com`, `swiggy.com`, `blinkit.com`) are recognized for store branding and URL canonicalization, **not** scraped. Users complete or edit fields manually.
- **Permitted / Best-Effort Public Metadata**: Public storefronts exposing standard `JSON-LD` Product schema or `Open Graph` tags (`ikea.com`, `croma.com`, `reliancedigital.in`, and general `Other Store` HTTPS sites) are queried safely without cookies or JS execution.
- **Pricing Trust**: Structured metadata prices are always labeled `"Structured metadata price — not independently verified."` and are never represented as live checkout prices.
