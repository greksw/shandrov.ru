# shandrov.ru

Source repository for [shandrov.ru](https://shandrov.ru/) — Tudor Shandrov's technical portfolio and resume site focused on infrastructure engineering, Linux, virtualization, storage, monitoring, and networking.

## What the site contains

- technical portfolio and infrastructure project case studies;
- resume pages;
- Russian and English content;
- project pages covering production-oriented infrastructure work;
- privacy and supporting informational pages.

The site is intentionally kept separate from the individual tooling repositories in this GitHub profile. Those repositories contain focused examples of deployment, migration, backup, monitoring, and administration utilities; this site provides the higher-level professional context around them.

## Stack

- [Astro](https://astro.build/) 7;
- Node.js 24;
- static site generation;
- `@astrojs/sitemap`;
- Caddy deployment configuration under `infra/caddy/`.

## Local development

Use the Node.js version declared by `.nvmrc` / `package.json`.

```bash
npm ci
npm run dev
```

Create a production build:

```bash
npm run build
```

Preview the generated site locally:

```bash
npm run preview
```

## Repository structure

```text
.
├── src/          # Astro pages, layouts and components
├── public/       # static assets
├── infra/caddy/  # web-server/deployment configuration
├── astro.config.mjs
├── package.json
└── README.md
```

## Production site

https://shandrov.ru/

## Scope

This repository is the source for a personal technical portfolio, not a reusable website template or framework.

No open-source license has been selected for this repository.

## Static SEO checks

Run `npm ci` and `npm run build` with Node 24 and Python 3.10+.
The final step checks generated HTML against the Astro sitemap, validates
canonical URLs, H1, robots and reciprocal language links, and rejects broken local
directory links. It publishes a direct `/sitemap.xml`
while preserving `/sitemap-index.xml` and `/sitemap-0.xml`.
Only content with a documented modification date gets a lastmod value.

## Content dates

When adding a page or materially changing its content, links or structured
data, update the corresponding path in `scripts/content-dates.json` with
the actual ISO date (YYYY-MM-DD). Initial values come from the page commits
through 3c114c35. Review both languages separately. Do not refresh dates
for rebuilds or styling alone. Remove retired routes from the map.
The build also validates JSON-LD entity references, PNG dimensions,
social tags, unique titles and descriptions, and internal directory links.
