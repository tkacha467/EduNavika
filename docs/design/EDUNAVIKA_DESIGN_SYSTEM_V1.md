# EduNavika Design System V1

**Status:** Active Foundation (`UI-01`)  
**Architecture:** Vanilla TypeScript + Vite 6.4.6 SPA (`frontend/src/styles/main.css`)  
**Stitch / NotebookLM Export Status:** **Unavailable** — repository search confirmed no Stitch HTML/React exports or NotebookLM design instructions exist (only `docs/KI08_STITCH_UI_INTEGRATION_CONTRACT.md`). All tokens and layout foundations are consolidated directly in `frontend/src/styles/main.css`.

---

## 1. Color & Surface Tokens

Defined in `:root` (`frontend/src/styles/main.css`):

| Token Group | Tokens | Role |
|---|---|---|
| Brand Accents | `--indigo`, `--teal` | Primary actions, active navigation, student focus highlights |
| Surfaces & Canvas | `--bg`, `--surface`, `--s1` .. `--s9` | Layered neutral canvas, cards, elevated panels, subtle borders |
| Radii | `--r-xs` .. `--r-xl` | Consistent corner rounding across chips, inputs, buttons, cards, and modals |

---

## 2. Layout & Z-Index Tokens

| Token | Value | Purpose |
|---|---|---|
| `--bnav-h` | `60px` | Reserved height for `.mobile-bottom-nav` so content & FAB clear the bottom bar |
| `--z-topbar` | `60` | Sticky `.topbar` above scrolling page content |
| `--z-sidebar` | `70` | Slide-over / fixed navigation sidebar |
| `--z-fab` | `80` | Floating action controls |
| `--z-bnav` | `90` | Mobile bottom navigation bar |
| `--z-modal` | `1000` | Modal dialogs and overlays |

---

## 3. Responsive Flex & Container Primitives

- **Wrapping Headers & Banners:** `.card-h`, `.flex-b`, `.exam-scope-banner`, and `.exam-scope-banner > div` enforce `flex-wrap: wrap; gap: 8px; min-width: 0;` to prevent text or pill clipping on `320px`–`375px` screens.
- **Topbar Controls:** `.tb-ai { white-space: nowrap; }` prevents button label wrapping; `.crumb` uses ellipsis truncation (`text-overflow: ellipsis`) so breadcrumbs never push actions off-screen.
- **Overflow-Safe Tables:** `.table-wrap` provides `overflow-x: auto` around wide tabular data without introducing document-level horizontal scroll.
- **Motion Accessibility:** `@media (prefers-reduced-motion: reduce)` disables non-essential transitions and animations.

---

## 4. Navigation & Information Architecture

- **Desktop Sidebar (`NAV` in `AppShell.ts`):**
  - Student sections grouped into plain-language task buckets: **Home**, **Learn**, **Practice**, **Revise**, **Exams**, **Progress & Profile**.
- **Mobile Bottom Navigation (`.mobile-bottom-nav`):**
  - Fixed 5-slot bar: `Home | Learn | Practice | Revise | More` with `>=44px` touch targets and `env(safe-area-inset-bottom)` support.
- **Academic Showcase Isolation:**
  - `Review 1 Showcase` (`#/review1`) is preserved for evaluation/reviewer access via the landing footer link only; removed from student sidebar, landing header/hero, and login form header.
