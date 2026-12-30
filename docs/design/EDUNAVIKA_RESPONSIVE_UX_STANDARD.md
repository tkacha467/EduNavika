# EduNavika Responsive UX Standard

**Benchmark Persona:** Standard 10-equivalent smartphone user with no technical background (curriculum scope remains strictly Standard 11–12).  
**Primary Principle:** *Complex Intelligence. Simple Experience.*

---

## 1. Supported Viewport Matrix

Every primary route must render with **zero document horizontal overflow** (`scrollWidth <= innerWidth`) and **zero topbar overflow** across:
- **Compact Mobile:** `320x568`, `360x800`, `375x667`
- **Modern Mobile:** `390x844`, `430x932`
- **Small Tablet / Phablet:** `600x960`
- **Tablet:** `768x1024`, `820x1180`, `1024x768`
- **Laptop / Desktop:** `1280x800`, `1440x900`, `1920x1080`, `2560x1440`

---

## 2. Mobile-First Shell Rules (`<= 640px`)

1. **Topbar Decluttering:** Secondary controls (`.tb-exam-wrap`, `.tb-lang-wrap`, `.tb-offline-pill`) are hidden in the mobile topbar (`<= 640px`) so the menu trigger, truncated breadcrumb, and primary AI Tutor CTA fit on a single row (`topbarHeight <= 64px`).
2. **Bottom Navigation:** `.mobile-bottom-nav` is pinned at `--z-bnav: 90` with `--bnav-h: 60px`, `env(safe-area-inset-bottom)` clearance, and `>= 44px` minimum interactive target height.
3. **No Floating Showcase Overlaps:** `.side-r1-link` is hidden at `<= 640px` and removed from student navigation so it never obscures cards or bottom navigation.
4. **Wide Tables & Banners:** Tables must sit inside `.table-wrap` (`overflow-x: auto`); flex banners (`.exam-scope-banner`, `.card-h`, `.flex-b`) must wrap cleanly (`flex-wrap: wrap; min-width: 0`).

---

## 3. Accessibility & Motion

- **Touch Targets:** Minimum `44x44px` on mobile bottom navigation and primary interactive controls.
- **Reduced Motion:** Respect `@media (prefers-reduced-motion: reduce)` across all transitions.
- **Visual Hierarchy:** One primary CTA per section/screen (`Sign In` / `Get Started` on landing; `Today's Study Focus` on student home rail).

---

## 4. Student-First Terminology Mapping

| Internal / Engineering Term | Student-Facing Copy |
|---|---|
| `Grounded Intelligence Status` / `MODEL_UNAVAILABLE` | `Today's Study Focus` (plain-language study guidance) |
| `Review 1 Showcase` (in student chrome) | Removed from student chrome; accessible from landing footer (`#/review1`) |
| Technical workflow/pipeline labels on Landing | `Simple Daily Study Flow` |
| Complex multi-bucket sidebar | `Home`, `Learn`, `Practice`, `Revise`, `Exams`, `Progress & Profile` |
