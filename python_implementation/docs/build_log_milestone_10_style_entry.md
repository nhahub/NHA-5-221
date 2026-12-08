
## Milestone 10 update: Supabase-style website theme

- Replaced `website/frontend/src/styles.css` with a dark design system modelled on the Supabase Studio project home page.
- New app shell: header with breadcrumb and live API health pill, icon rail navigation, mobile tab navigation.
- KPI cards became status tiles with icons (`lucide-react` added to `package.json`).
- Cards have a bordered header and body. Bar charts have a column hover overlay.
- Added `fetchHealth` to the API client with a unit test (23 tests).
- Fixed the skip link, which previously changed the page hash to `#main` and switched to the Dashboard.
- Added `docs/frontend_style.md`.
