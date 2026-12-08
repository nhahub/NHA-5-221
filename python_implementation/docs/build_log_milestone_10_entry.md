
## Milestone 10 - Website

- Added `website/frontend` (React, TypeScript, Vite): dashboard, prediction form and result, assistant chat panel, methodology page.
- Added API client with typed responses and readable error handling, chat client for the n8n webhook, Vite proxy for `/api` and `/chat`.
- Added 31 unit tests and `docs/frontend.md`.
- Sandbox: 22 of 31 unit tests passed using a minimal test runner; TypeScript checked against simplified React type stubs. No `npm install`, `vite build` or browser run was possible in the sandbox.
- Your PC: pending (`npm install`, `npm run typecheck`, `npm test`, `npm run build`, visual check in a browser).
- Restyled to match the Supabase Studio dark dashboard: top bar, icon rail, command menu, status tiles, cards, buttons, inputs, dashed panels, floating notice card.
- Replaced the density-grid map with a US state choropleth (us-atlas, topojson-client): gradient legend with minimum and maximum, tooltips, click-to-filter, table fallback. The density grid stays available as a second view.
- New dependencies: `us-atlas`, `topojson-client`, `@types/topojson-client`, `@types/geojson` (installed by `npm install`).
