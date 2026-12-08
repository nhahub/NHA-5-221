# Website (React, TypeScript, Vite)

## Overview

The website has four pages, reached through hash links in the header.

| Page | Hash | Content |
|---|---|---|
| Dashboard | `#dashboard` | KPI cards, year trend, severity distribution, hour-of-day chart, top states, state choropleth map (with a density-grid alternative), year and state filters |
| Prediction | `#predict` | Form built from `GET /predict/options`, result with class probabilities, reliability text and disclaimer |
| Assistant | `#assistant` | Chat panel connected to the n8n workflow |
| Methodology | `#methodology` | Dataset, target definition, model metrics from `GET /model/info`, limitations, licence note |

Every number on the dashboard, in the model tables and in prediction results comes from the API. The only fixed values in the code are the list of years in the filter (2016 to 2023), the suggested chat questions and explanatory text.

## Visual design

The interface follows the layout and component language of the Supabase Studio dashboard, using a dark theme only.

| Element | Implementation |
|---|---|
| Top bar | 48 px bar with logo mark, breadcrumb separated by slashes, mono uppercase badge, pill primary action, pill search field with a Ctrl K hint, circular assistant button |
| Navigation | 48 px icon rail with a 32 px active item (rail at the top on narrow screens) |
| Command menu | Ctrl K (or Cmd K) opens a searchable page switcher |
| Content | Scrolling main area, 1600 px maximum width, 24 px side padding (40 px on wide screens), 48 px section spacing |
| Status tiles | 64 px bordered icon tiles with a small label and a value, like the project status grid |
| Cards | Bordered 8 px radius surface with a mono uppercase title and a 20 px value for charts |
| Buttons | 26 px raised secondary, brand-green primary, ghost; pill variants in the top bar |
| Inputs | 34 px, 6 px radius, translucent fill, grey focus ring |
| Empty state and quick actions | Dashed borders |
| Notice card | Stacked floating card at the bottom right, dismissible |
| Charts | Brand green bars, faint grid lines, muted axis text |

The stylesheet of the original page was not part of the supplied HTML, so colour values are reconstructed from the Supabase dark theme. All values are CSS variables at the top of `src/styles.css`. Inter and Source Code Pro are loaded from Google Fonts and fall back to system fonts when offline.

## State map

The state map is a choropleth built the way D3 and Observable choropleths are built.

1. `us-atlas/states-albers-10m.json` supplies state boundaries (US Census cartographic boundaries) already projected to a 975 by 610 canvas.
2. `topojson-client` decodes them into one GeoJSON feature per state. Each feature carries a FIPS id, which `src/lib/choropleth.ts` maps to the state abbreviation used by the API.
3. Each polygon becomes an SVG path. Its fill comes from `GET /analytics/counts?group_by=state` for the selected year.
4. Colours use a four-stop green ramp on a square-root scale between the smallest and largest state, because counts are very skewed. The legend shows the exact minimum and maximum.
5. Hovering shows a tooltip with the state name, records and share. Clicking a state sets the dashboard state filter. A table of all states is available under the map for keyboard and screen-reader use.

## Data flow

```
Browser --/api/*--> Vite proxy --> FastAPI (http://127.0.0.1:8000)
Browser --/chat---> Vite proxy --> n8n Chat Trigger (http://localhost:5678/webhook/us-accidents-chat/chat)
```

The proxy removes the need for CORS changes on the API and keeps the n8n address out of browser code. No API keys exist in the frontend. The Groq key stays in n8n.

## Run (development)

Prerequisites: Node.js 20 or newer, the API running (`python -m us_accidents.api serve`), and, for the Assistant page, n8n running with the workflow published.

```powershell
cd "D:\Depi\Final Project\python implementation\website\frontend"
npm install
npm run dev
```

Open http://localhost:5173.

## Quality checks

```powershell
npm run typecheck
npm test
npm run build
```

`npm test` runs 31 unit tests for formatting, severity totals, the prediction request builder and its validation, the API client error handling, the chat response parser and the Markdown renderer the command menu search and the map helpers.

## Configuration

Proxy targets are read from environment variables when the dev server starts.

| Variable | Default |
|---|---|
| `API_TARGET` | `http://127.0.0.1:8000` |
| `CHAT_TARGET` | `http://localhost:5678` |
| `CHAT_PATH` | `/webhook/us-accidents-chat/chat` |

```powershell
$env:API_TARGET = "http://127.0.0.1:8000"
npm run dev
```

## Production build

`npm run build` writes static files to `website/frontend/dist`. The proxy exists only in the dev and preview servers. A deployment must forward `/api/*` to the FastAPI service (removing the `/api` prefix) and `/chat` to the n8n chat webhook, for example with a reverse proxy. See `docs/deployment.md` once Milestone 11 is complete.

## Accessibility

- Skip link, landmark regions, visible keyboard focus, labelled form fields with inline errors.
- Charts are SVG with an accessible name and a hidden text list of values. The map has a table of the busiest grid cells.
- Colours follow the light or dark system setting. Severity is never conveyed by colour alone.
- Chat messages are announced through a polite live region.

## Known limits

- The dashboard filters are year and state. The API offers no severity filter.
- The state map has no Alaska or Hawaii records in the dataset, so those two states are drawn as “No records”. The density grid view is a 1 degree grid without a base map.
- The chat answer quality depends on the language model configured in n8n and its provider's rate limits.
