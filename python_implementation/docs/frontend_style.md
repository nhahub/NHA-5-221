# Frontend visual style

The website follows the look of the Supabase Studio project home page (dark theme), reconstructed from the saved `supabase.html` page.

## What was taken from the saved page

| Element | Treatment in this site |
|---|---|
| Header | 48 px bar, bottom border, logo, slash breadcrumb, pill controls on the right |
| Navigation | 48 px icon rail with 32 px items, active item on a raised surface, label tooltip on hover |
| Page | content on the `dash-sidebar` surface, container up to 1600 px with 24 px (40 px from 1280 px) side padding, 48 px top spacing |
| Page title | 30 px, regular weight |
| Status tiles | 64 px bordered icon square, mono uppercase label, 16 px value (used for the dashboard KPIs) |
| Meta labels and table headers | mono, 11 px, uppercase, 0.06 em tracking |
| Buttons | 26 px, 12 px text, pill for the primary action, 6 px radius raised surface for secondary actions, press scale 0.97, easing `cubic-bezier(0.22, 1, 0.36, 1)` over 200 ms |
| Badge | mono, 11 px, uppercase, 2 px radius, strong border |
| Charts | brand green bars, mono 10 px axis labels, column hover overlay |
| Surfaces | `surface-75` for wells, `surface-100` for cards, `surface-300` for chips and inline code |

## Values that are not in the saved page

The saved page links its compiled stylesheet but does not contain it. Colour values, the font file and the exact primary button colour therefore come from Supabase's published dark design tokens and from memory of the product, not from the file:

- Greys, borders and the brand green (`#3ecf8e`, with `#006239` as the dark brand fill) use Supabase's dark token values.
- The font stack is the system stack that appears in the saved page. Supabase's own font is not bundled.
- `primary-solid` is rendered as a light solid pill with dark text. The class names show it is a solid primary button, not which colour it is.
- `heading-meta` is rendered as mono uppercase. The class name appears in the page, its definition does not.

To make these exact, open the Supabase page in a browser, save it with "Webpage, Complete" or copy the three stylesheet files named in the `<link>` tags (`index-*.css`, `popover-*.css`, `AppBannerWrapper-*.css`), and adjust the custom properties at the top of `src/styles.css`.

## Where the tokens live

All colours, fonts, easing and sizes are custom properties in the `:root` block at the top of `website/frontend/src/styles.css`. Colours are stored as `H S% L%` triplets so they can take an alpha value, for example `hsl(var(--brand-default) / 0.3)`.

## Scope

Dark theme only, matching the saved page. The previous light theme was removed.
