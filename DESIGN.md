# Web Identity Design System (`DESIGN.md`)

Dokumentasi panduan identitas visual dan sistem desain antarmuka web **The Reyn** (*Process, Piping & Vessel Engineering Workbench*) bergaya **Editorial Monokrom Berkontras Tinggi** dengan elemen ombak organik dan detail ilustrasi tinta (*hand-drawn ink accents*).

---

## 1. Design Principles

1. **Editorial Clarity:** Tata letak berbasis *grid* lapang dengan ruang kosong (*whitespace*) yang disengaja agar konten bernapas dan mudah dipindai, tanpa dekorasi tak fungsional.
2. **High-Contrast Monochrome:** Menggunakan variasi *off-white* dan *soft charcoal* (`#F2F2F2`, `#E6E5E1`, `#FAF9F6`, `#1A1A1A`, `#121212`) dengan satu aksen interaktif `#FF4D2D` pada titik fokus penting.
3. **Organic Meets Structured:** Memadukan tipografi serif/sans tegas dan *grid* asimetris dengan pembatas ombak `<canvas>` sinusoidal serta maskot vektor *hand-drawn*.
4. **Unified Product Surface:** Landing page, direktori 9 modul (`/modul`), dan lembar kalkulasi engineering (`/app/*`) memakai bahasa visual yang sama tanpa kotak bertumpuk yang kaku.
5. **Engineering Professionalism:** Bebas istilah internal developer/open-source (`FastAPI`, `GitHub`, `/docs`, badge fase) serta bebas simbol dekoratif (`[★]`, `[✓]`, emoji) di antarmuka publik maupun hasil kalkulasi.

---

## 2. Color System (Tokens)

### Primary & Surface Palette

| Role | Token / Value | HEX | RGB | Usage |
| :--- | :--- | :--- | :--- | :--- |
| **Primary Canvas** | `--bg-light` | `#F2F2F2` | `242, 242, 242` | Latar utama landing page, footer terang, kanvas workspace `.ws-shell`, dan sidebar `.ws-sidebar`. |
| **Surface Secondary** | `--bg-surface` | `#E6E5E1` | `230, 229, 225` | *Card* modul landing page, kartu panel workspace `.lc-panel`, item sidebar aktif, header tabel, dan *tag*. |
| **Field / Paper Surface** | `#FAF9F6` | `#FAF9F6` | `250, 249, 246` | Input form, `select`, `.result-headline`, `.empty-state`, `.kpi-card`, `.seg-row`, `.chart-box`, dan isi tabel hasil. |
| **Dark Canvas** | `--bg-dark` | `#1A1A1A` | `26, 26, 26` | *Dark showcase* (`Real-Time Physics`), *footer bridge*, Menu Drawer, dan ombak depan. |
| **Mid-Layer Accent** | `--bg-wave-mid` | `#363636` | `54, 54, 54` | Lapisan ombak belakang (`rgba(54, 54, 54, 0.55–0.65)`), garis pemisah halus pada area gelap. |

### Typography, Border & Accent Palette

| Role | Token / Value | HEX | RGB | Usage |
| :--- | :--- | :--- | :--- | :--- |
| **Primary Text** | `--text-primary` | `#121212` | `18, 18, 18` | Judul, teks bodi utama di atas permukaan terang, tinta kontur maskot, tombol primer. |
| **Inverse Text** | `--text-inverse` | `#F2F2F2` | `242, 242, 242` | Teks utama di atas area gelap (`#1A1A1A` dan `#222222`). |
| **Muted Text** | `--text-muted` | `#6E6E6E` | `110, 110, 110` | Deskripsi sekunder, subjudul halaman, label satuan, dan teks legal footer. |
| **UI Input Border** | `#767570` | `#767570` | `118, 117, 112` | Garis tepi `<input>`, `<select>`, dan `<textarea>` (rasio kontras > 3:1 WCAG UI). |
| **Interactive Accent** | `--accent-pop` | `#FF4D2D` | `255, 77, 45` | Hover CTA, kode nomor aktif, focus ring input, angka utama hasil, bodi maskot gurita. |

---

## 3. Typography Hierarchy

| Category | Font Family | Weight | Desktop Size | Line Height | Letter Spacing | Usage |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Signature / Brand & Card Titles** | `Caveat Brush` | 400 | Variable | `1.05–1.1` | `0.02em` | Logo `THE REYN` (rotasi `-2deg`), H2 section landing, H3 card modul, judul grup sidebar `.ws-group-title`, judul preview/disiplin menu, dan catatan panah `start here`. |
| **Editorial Serif (Headings & Workspace)** | `Zilla Slab` | 600–700 | `15px – 70px` | `1.04–1.28` | `-0.02em` – `0` | Hero H1 (`clamp(2.4rem, 4.8vw, 4.4rem)`), link navigasi utama Menu Drawer, judul halaman modul (`.page-head h1`), `.panel-title`, `.lc-legend`, `.headline-size`, serta headline & judul 4 kolom footer. |
| **Body Copy, Controls & Data** | `Plus Jakarta Sans` | 400–700 | `12px – 18px` | `1.5–1.6` | `0` (`tabular-nums`) | Teks bodi, kicker, tombol (`btn`, CTA, pill), tautan navigasi, form input, tabel, serta angka & readout fisika (`ed-coolprop-val`, `.kpi-value`) memakai `tabular-nums` tanpa font monospace. |

---

## 4. Layout, Grid & Workspace Architecture

- **Max Container Width:** `1440px` (`--container-max`)
- **Gutter:** `clamp(1.25rem, 3vw, 2.5rem)` (`20px – 40px`) dengan dukungan `env(safe-area-inset-left/right)`
- **Asymmetrical Landing Gallery:** 12-kolom dengan pasangan asimetris 7 kolom + 5 kolom (`.is-offset` turun `64px` pada baris ganjil, kembali sejajar di `<= 960px`).
- **Border Radius System:**
  - Card & Panel (`--radius-card`): `12px` (`.ed-module-card`, `.ed-coolprop-card`, `.lc-panel`, `.result-headline`, `.empty-state`)
  - Sub-cards & Tables: `10px` (`.kpi-card`, `.lc-notice`, `.lc-table-wrap`, `.seg-row`, `.chart-box`, `.ws-nav-link`)
  - Form Controls: `8px` (`input`, `select`, `textarea`)
  - Status Badges (`--radius-none`): `6px` (`.lc-badge`)
  - Buttons, Pills & Tags (`--radius-pill`): `999px`
- **Workspace Parity & Anti-Box-in-Box:**
  - `.ws-shell` dan `.ws-sidebar` memakai kanvas terang `--bg-light` (`#F2F2F2`), sedangkan kartu panel `.lc-panel` memakai `--bg-surface` (`#E6E5E1`) selaras dengan *card* di halaman utama, dengan kontrol input, kartu hasil, KPI, dan *empty state* berwarna `#FAF9F6`.
  - `.lc-fieldset` tidak memakai bingkai kotak penuh di dalam panel, melainkan garis pemisah atas `1px solid rgba(18, 18, 18, 0.12)` dan `.lc-legend` serif; grup 4-field memakai `.form-grid-2` (`2 x 2`) agar bebas slot kosong.
  - Panel `Calculation Results` bersifat `sticky` di desktop (`> 1080px`), dilengkapi tombol *Quick Sample* di *empty state* dan auto-scroll ke hasil pada layar mobile.
- **Verdict Badges (`VerdictBadge`):** Label status tipografis murni (`SELECTED`, `PASS`, `WARN`, `FAIL`, `ERROR`, `NA`, `INFO`) tanpa simbol kurung Unicode (`[★]`, `[✓]`, `[!]`, `[✕]`).

---

## 5. Responsive & Mobile Compatibility (Android / iPhone)

- **Viewport & Safe Area (`index.html`):** `viewport-fit=cover`, `theme-color="#F2F2F2"`, serta `env(safe-area-inset-*)` pada header, Menu Drawer, `.ws-mobile-bar`, `.ws-sidebar`, dan footer.
- **Dynamic Height:** Menggunakan fallback `100vh` diikuti `100dvh` / `100svh` pada `.ed-page`, `.ed-hero`, `.ed-wave-curtain`, `.ws-shell`, dan `.ws-sidebar` agar tidak tertutup bar browser mobile.
- **Anti-Zoom iOS Safari:** Di `@media (max-width: 768px)`, seluruh `input`, `select`, dan `textarea` memakai `font-size: 16px` dan `min-height: 44px`.
- **Breakpoints:**
  - `1080px`: `.sizing-layout` beralih ke 1 kolom.
  - `960px`: Grid drawer, dark section, dan footer kolom utama menjadi 1 kolom; galeri kartu asimetris menjadi penuh.
  - `768px`: Sidebar workspace menjadi drawer slide-over dengan backdrop + trigger sticky `.ws-mobile-bar` (`Esc` untuk menutup).
  - `640px`: Target sentuh interaktif minimal `44px`, metrik CoolProp berjajar ke bawah, `minmax(min(100%, 300px), 1fr)` untuk mencegah horizontal overflow.
  - `480px`: Logo header tetap satu baris (`white-space: nowrap`, `1.15rem`) berdampingan dengan tombol `Open Workspace` dan `Menu`.
- **Touch Feedback (`@media (hover: none)`):** Menonaktifkan transformasi hover yang menempel di layar sentuh dan menggantinya dengan umpan balik `:active` (`scale(0.985)`).

---

## 6. Signature Visual Elements

- **Sinusoidal `<canvas>` Ocean Wave Dividers (`WaveDivider.tsx`):** Ombak dua lapis bergerak halus (`#363636` semi-transparan di belakang dan `#1A1A1A` atau `#F2F2F2` di depan) menggunakan kurva kuadratik responsif dengan margin overlap `-2px` agar bebas garis celah subpixel.
- **Hand-Drawn Flanged-Tentacle Octopus Mascot (`EditorialFooter.tsx`):** Ilustrasi vektor inline `<svg>` (`viewBox="0 0 140 120"`) yang mengapung di perbatasan ombak footer: kepala gurita coral (`#FF4D2D`), garis tinta `#121212` tanpa pinggiran stiker, mata setengah terpejam berkedip berkala, serta 6 tentakel berujung flensa pipa industri (`#E6E5E1`).
- **Editorial Light Footer Architecture:** Jembatan gelap singkat (`Explore Workspace ->`) -> pembatas ombak + maskot gurita -> Footer terang (`#F2F2F2`) dengan logo `THE REYN` di kiri, ajakan `Zilla Slab` + 4 kolom seimbang (`Process Modules`, `Mechanical & Batch`, `Engineering Codes`, `Workbench`) di kanan, dan baris copyright 1 baris + tombol `↑ Top`.
- **UI Bahasa Inggris Konsisten:** Seluruh teks antarmuka web (`lang="en"`), navigasi, form, hasil kalkulasi, dan print datasheet berbahasa Inggris standar teknik.

---

## 7. Motion & Interaction Guidelines

- **Easing Curve:** `cubic-bezier(0.16, 1, 0.3, 1)` (`--ease-editorial`).
- **Menu Wave Curtain (`TransitionContext.tsx`):** Tirai gelombang SVG 3 lapis saat membuka/menutup menu overlay penuh dengan morphing ikon ombak ke `X`, animasi stagger, dan live module preview pada desktop (`> 960px`).
- **Page Transitions:** 3 mode navigasi antar halaman (`fade` default, `top-bar` progress bar untuk `/app/*`, dan `curtain` 2-stage sweep untuk tautan `[data-transition="curtain"]`).
- **Scroll Reveal & Hero Title Fill:** Elemen `.ed-reveal` terbuka dengan `clip-path` + `IntersectionObserver`, sementara `#hero-title` memiliki pengisian ombak tinta yang merespons posisi scroll.
- **Custom Cursor (`EditorialCursor.tsx`):** Aktif hanya pada perangkat `(pointer: fine)` saat `prefers-reduced-motion` tidak aktif (`12px` titik coral membesar menjadi `64px` `"VIEW"` pada `[data-cursor="view"]`).
- **Aksesibilitas Gerak:** Semua animasi SVG, canvas wave, curtain, dan reveal berhenti atau langsung ke state akhir di bawah `@media (prefers-reduced-motion: reduce)`.
