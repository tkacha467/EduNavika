# Accessibility & Responsive Design Standard (`ED-UI-01`)

- **Keyboard & Screen-Reader Controls:** `.skip-link` (`#main`, `tabindex="-1"`), `:focus-visible` `2px` `--indigo` outlines, `aria-current="page"` on active navigation items, `role="alert"` / `aria-label` on interactive controls.
- **Motion:** `@media (prefers-reduced-motion: reduce)` disables non-essential animations and transitions.
- **Verified Responsive Viewports (`scripts/ed_ui_01_browser_e2e.py`):** `360x800`, `390x844`, `768x1024`, `1024x768`, and `1440x900` all verified with `scrollWidth <= innerWidth` (`0` horizontal overflow).
