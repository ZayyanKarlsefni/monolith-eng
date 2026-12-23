# Web Identity Design System (`DESIGN.md`)

Dokumentasi panduan identitas visual dan sistem desain antarmuka web **Monolith Eng** bergaya **Editorial Monokrom Berkontras Tinggi** dengan sentuhan elemen organik (*organic wave & hand-drawn ink accents*).

---

## 1. Design Principles

1. **Editorial Clarity:** Tata letak berbasis *grid* lapang dengan ruang kosong (*whitespace*) yang disengaja agar konten bernapas dan mudah dipindai.
2. **High-Contrast Monochrome:** Menggunakan variasi *off-white* dan *soft charcoal* (menghindari `#000000` dan `#FFFFFF` murni) untuk kenyamanan visual, ditambah satu warna aksen mikro untuk interaksi.
3. **Organic Meets Structured:** Memadukan tipografi geometris dan *grid* asimetris yang rapi dengan aksen ilustrasi gelombang serta coretan tangan (*hand-drawn*).
4. **Intentional Motion:** Animasi bersifat halus, fungsional, dan responsif terhadap interaksi pengguna (*scroll* & *hover*).

---

## 2. Color System (Tokens)

### Primary & Surface Palette

| Role | Token Name | HEX | RGB | Usage |
| :--- | :--- | :--- | :--- | :--- |
| **Primary Canvas** | `--bg-light` | `#F2F2F2` | `242, 242, 242` | Latar belakang utama pada *light section*. |
| **Surface Secondary** | `--bg-surface` | `#E6E5E1` | `230, 229, 225` | *Card* modul/portofolio, *tag*, dan pemisah blok halus. |
| **Dark Canvas** | `--bg-dark` | `#1A1A1A` | `26, 26, 26` | *Dark showcase*, *footer*, dan transisi *dark section*. |
| **Mid-Layer Accent** | `--bg-wave-mid` | `#363636` | `54, 54, 54` | Lapisan ilustrasi organik/gelombang, *border* sekunder. |

### Typography & Accent Palette

| Role | Token Name | HEX | RGB | Usage |
| :--- | :--- | :--- | :--- | :--- |
| **Primary Text** | `--text-primary` | `#121212` | `18, 18, 18` | Judul (*headline*) dan teks bodi di atas *canvas* terang. |
| **Inverse Text** | `--text-inverse` | `#F2F2F2` | `242, 242, 242` | Teks utama di atas *canvas* gelap. |
| **Muted Text** | `--text-muted` | `#6E6E6E` | `110, 110, 110` | *Caption*, metadata tahun, kategori proyek, dan label kecil. |
| **Interactive Accent** | `--accent-pop` | `#FF4D2D` | `255, 77, 45` | *Hover state* tombol, titik indikator aktif, atau *cursor follower*. |

---

## 3. Typography Hierarchy

| Category | Font Family | Weight | Desktop Size | Line Height | Letter Spacing | Usage |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Signature / Logo** | `Caveat Brush` | 400 | Variable | `1.0` | `0.02em` | Logotype, anotasi coretan tangan (*all-caps*, `rotate(-2deg)`). |
| **Hero Display (H1)** | `Zilla Slab` | 700 | `64px – 84px` | `1.04` | `-0.02em` | Judul utama pada *hero section*. |
| **Section Heading (H2)** | `Zilla Slab` / `Plus Jakarta Sans` | 600–700 | `40px – 56px` | `1.05` | `-0.02em` | Judul tiap bagian halaman. |
| **Subheading (H3)** | `Plus Jakarta Sans` | 600 | `24px – 32px` | `1.2` | `-0.01em` | Judul *card* modul atau fitur. |
| **Body Copy** | `Plus Jakarta Sans` | 400–500 | `16px – 18px` | `1.6` | `0` | Paragraf utama dan deskripsi modul. |
| **Metadata / Label** | `Space Mono` | 400 | `12px – 13px` | `1.4` | `0.08em` | Navigasi, kode modul, kategori (*uppercase*, misal: `[ 01 / SIZING ]`). |

---

## 4. Layout & Grid System

- **Max Container Width:** `1440px`
- **Grid Structure:** 12-kolom (Desktop), 8-kolom (Tablet), 4-kolom (Mobile)
- **Gutter:** `clamp(1.25rem, 3vw, 2.5rem)` (`20px – 40px`)
- **Asymmetrical Pattern:** Untuk galeri modul unggulan, gunakan pasangan asimetris (kartu pertama 7 kolom, kartu kedua 5 kolom dengan *vertical offset* ke bawah sebesar `64px – 96px`).
- **Border Radius:**
  - Card / Media: `12px` (`--radius-card`)
  - Button / Tag / Pill: `999px` (`--radius-pill`)
- **Workspace Density:** Form dan tabel kalkulasi engineering di `/app/*` mempertahankan kepadatan tinggi agar nyaman dipakai bekerja.

---

## 5. Signature Visual Elements

- **Organic Wave / Ink Horizon Divider:** Pemisah antar-bagian menggunakan siluet gelombang organik berlapis (`#1A1A1A` dan `#363636` bertemu dengan `#F2F2F2`) dalam format SVG responsif (`preserveAspectRatio="none"`).
- **Hand-Drawn Micro Annotations:** Elemen vektor tipis (`stroke-width: 1.5px`) seperti panah melengkung dan garis bawah bergelombang di sekitar tombol CTA utama.
- **Buttons & Tags:** Primary button `#121212` / teks `#F2F2F2` berbentuk *pill* (`999px`) berubah menjadi `#FF4D2D` saat hover; Ghost button berborder `1px solid currentColor` dengan `Space Mono`; Tag metadata `#E6E5E1` / teks `#121212`.

---

## 6. Motion & Interaction Guidelines

- **Easing Curve:** `cubic-bezier(0.16, 1, 0.3, 1)` (`--ease-editorial`)
- **Custom Cursor (Desktop):** Titik indikator `12px` yang membesar menjadi `64px` bertuliskan `"VIEW"` saat diarahkan ke *card* modul.
- **Parallax Wave:** Lapisan gelombang `#363636` bergerak dengan kecepatan `0.15x` lebih lambat dibanding lapisan `#1A1A1A` saat scroll.
- **Reveal Animation:** Elemen masuk dengan `clip-path: inset(100% 0 0 0)` menuju `inset(0 0 0 0)` saat memasuki viewport (menghormati `prefers-reduced-motion: reduce`).
