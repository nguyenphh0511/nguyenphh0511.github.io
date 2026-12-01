# Portfolio

Personal site of Phạm Hoàng Hải Nguyên, final-year Information Assurance
student at FPT University HCMC, focused on offensive security.

Live: <https://nguyenphh0511.github.io/>

## Stack

- Vite 6, React 18, TypeScript, React Router 7
- One plain CSS file, system fonts, no third-party requests
- Animated wireframe backgrounds (Canvas 2D, no 3D library): polyhedra,
  cubes, terrain, plexus; dark/light theme; both remembered locally
- Page transitions via the View Transitions API (progressive; off under
  `prefers-reduced-motion`)
- Hosted on GitHub Pages, built and deployed by GitHub Actions

All page content lives in [`src/content/data.ts`](src/content/data.ts) and
mirrors the CV. Everything else is layout.

## Deployment

Every push to `main` runs [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml):
it installs with `npm ci`, runs `npm run build`, copies `dist/index.html` to
`dist/404.html`, and publishes `dist/` to GitHub Pages. The workflow can also
be started by hand from the Actions tab.

The repository is named `nguyenphh0511.github.io`, so Pages serves the site
at the domain root and Vite's `base` is `/`. GitHub Pages has no rewrite
rules; the `404.html` copy is what lets a direct visit or a refresh on a deep
link such as `/projects` load the app instead of a 404.

## Layout

```text
.github/workflows/
└── deploy.yml           build and publish to GitHub Pages
public/                  favicon and certificate PDFs, served as-is
src/
├── main.tsx             entry point, router
├── App.tsx              routes: / and one per entry in content.pages
├── content/data.ts      all text, links and lists
├── navigation.ts        sets the slide direction before a navigation
├── pages/Home.tsx       landing page with the table of contents
├── background/          canvas backgrounds: geometry, scenes, component
├── components/          Layout, Header, Footer, Controls, SectionPage, Entry, RiseText
├── hooks/               useReveal, useArrowNav, useChoice
├── sections/            About, Labs, Competitions, Projects, Certs, Contact
└── styles.css
```

## Development

```bash
npm ci
npm run dev        # http://localhost:3000
npm run build      # typecheck + production build into dist/
npm run preview    # serve dist/
```
