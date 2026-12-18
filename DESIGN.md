# DESIGN.md — Nordic Monolith Ligne Claire Web System

> **Core Philosophy:** Estetika komik Eropa (*Ligne Claire*) bertemu disiplin antarmuka editorial-teknis. Tidak ada ilusi kedalaman palsu, tidak ada gradasi lembut, tidak ada efek neon. Seluruh antarmuka web dibangun dengan bidang datar (*flat planar*), garis batas tinta arang tegas (`1px`–`1.5px`), ruang putih yang lapang (≥ 35% di area *hero*), serta tipografi **Open Mono** (`400 Regular` dan `500 Medium`) yang presisi.

## 1. Visual Foundation & Anti-AI Slop Rules

Untuk menjaga kesatuan visual antara ilustrasi *warehouse* dan elemen UI website, **semua aturan ini wajib dipatuhi tanpa pengecualian**:

| Dilarang Keras (AI Slop / Generic UI) | Wajib Digunakan (Nordic Monolith Ligne Claire) | 
| :--- | :--- | 
| `box-shadow` buram (soft blur / elevation) | `box-shadow` solid offset tajam (mis. `3px 3px 0px #111415`) atau tanpa bayangan sama sekali (`none`). | 
| `linear-gradient` / `radial-gradient` / *glow* | Warna blok datar (*solid hex*) murni. | 
| `backdrop-filter: blur()` (*glassmorphism*) | Latar belakang solid opak (`#F7F8F6` atau `#CFD4D2`). | 
| Sudut membulat berlebihan (`border-radius: 12px`–`999px`) | Sudut siku tajam (`border-radius: 0px`) atau mikro (`2px`) untuk kesan arsitektural. | 
| Warna neon, ungu/biru AI generik, atau saturasi tinggi | Palet monokrom batu tulis dingin (90%–95%) + aksen hangat mikro ber-saturasi rendah (maks. 5%). | 
| Ikon 3D, ilustrasi campur aduk, atau emoji | Ikon vektor garis tipis (*stroke-only* `1.25px`–`1.5px`, warna `#111415`). | 

## 2. Color Tokens (Exact Palette Mapping)

Seluruh kode warna UI diambil langsung dari spektrum warna ilustrasi agar elemen web menyatu sempurna dengan gambar *hero*.

```css
:root {
  /* === BASE & CANVAS (90% - 95% Visual Weight) === */
  --nm-canvas-white:   #F7F8F6; /* Latar langit putih & background halaman utama */
  --nm-surface-light:  #D8DCD9; /* Bidang pelataran beton terang / card surface */
  --nm-surface-putty:  #CFD4D2; /* Bidang alternatif, hover state ringan, tabel header */
  --nm-midtone-slate:  #9AA2A4; /* Garis pemisah sekunder, teks non-aktif, border halus */
  --nm-shadow-slate:   #586163; /* Teks sekunder, label metadata, footer surface gelap */
  --nm-void-ink:       #111415; /* Warna utama garis kontur (outline), teks utama, solid shadow */

  /* === SECONDARY COOL (Elemen Air / Status Teknis) === */
  --nm-river-sage:     #7C9694; /* Indikator pasif, link sekunder, badge status netral */
  --nm-river-light:    #8DA6A3; /* Hover state untuk elemen sage-teal */

  /* === MICRO FOCAL ACCENTS (Maksimal 3% - 5% Luas Layar) === */
  --nm-accent-rust:    #A84A44; /* Primary CTA, indikator kritis, penekanan aktif */
  --nm-accent-umber:   #6E4E43; /* Aksen sekunder, border aktif hangat */
  --nm-accent-teal:    #528B9E; /* Aksen fokus interaktif (focus ring / link aktif) */
}
```

### Aturan Distribusi Warna:
* **Canvas & Typography:** Gunakan `--nm-canvas-white` (`#F7F8F6`) sebagai latar belakang halaman agar menyatu tanpa batas (*seamless*) dengan 35%+ ruang putih langit pada ilustrasi.
* **Primary Ink:** Gunakan `--nm-void-ink` (`#111415`) untuk seluruh teks utama, garis batas kartu, dan batas tombol. Rasio kontras `#111415` di atas `#F7F8F6` adalah **~17:1 (AAA)**.
* **Strict Accent Budget:** Warna `--nm-accent-rust` (`#A84A44`) **hanya** boleh muncul pada 1 tombol utama per *viewport*, titik status (*status dot*), atau penanda nomor indeks. Jangan pernah menggunakannya sebagai latar belakang seluruh *section*.

## 3. Typography System — Open Mono (Regular & Medium Only)

Seluruh sistem teks menggunakan **`Open Mono`** yang dibatasi secara disiplin hanya pada dua bobot: **`400` (Regular)** dan **`500` (Medium)**. Hierarki dibangun melalui **skala ukuran, warna, dan spasi huruf (*letter-spacing*)**, bukan ketebalan *bold* yang berat.

```css
:root {
  --font-mono: 'Open Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  --weight-regular: 400;
  --weight-medium: 500;
}
```

### Hierarki & Skala Tipografi

| Token | Ukuran (`Desktop` / `Mobile`) | Weight | Line Height | Letter Spacing | Penggunaan | 
| :--- | :--- | :--- | :--- | :--- | :--- | 
| `--text-hero` | `clamp(2rem, 4vw, 3.25rem)` | `500` (Medium) | `1.1` | `-0.03em` | Judul utama di dalam *white space* langit hero | 
| `--text-h2` | `clamp(1.5rem, 2.5vw, 2rem)` | `500` (Medium) | `1.2` | `-0.02em` | Judul section (`01 // INFRASTRUCTURE`) | 
| `--text-h3` | `1.125rem` (`18px`) | `500` (Medium) | `1.3` | `-0.01em` | Judul kartu, sub-header modul | 
| `--text-body` | `0.9375rem` (`15px`) | `400` (Regular) | `1.65` | `0em` | Paragraf utama (maks. lebar `65ch`) | 
| `--text-ui` | `0.8125rem` (`13px`) | `500` (Medium) | `1.2` | `0.04em` | Tombol, tautan navigasi (UPPERCASE opsional) | 
| `--text-meta` | `0.75rem` (`12px`) | `400` (Regular) | `1.4` | `0.06em` | Koordinat, indeks tabel, footer, caption | 

## 4. Hero Section Composition (Mapping ke Gambar Warehouse)

Ilustrasi gudang memiliki **≥ 35% ruang putih langit bersih (`#F7F8F6`) di bagian atas**. Ruang ini dirancang khusus sebagai *container* teks utama tanpa perlu menumpuk *overlay* gelap di atas bangunan.

```text
┌──────────────────────────────────────────────────────────────────┐
│ [NAVBAR: Minimalis, 1px solid #111415 bottom border, transparan] │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│   [H1: OPEN MONO MEDIUM, #111415]        (Area White Space 35%+) │
│   [Subcopy singkat maks 2 baris]         (Tidak menyentuh gunung)│
│   [CTA Primary: #A84A44]  [CTA Secondary: Outline #111415]       │
│                                                                  │
│      /\        /\              /\      /\                        │
│   __/  \______/  \____/\______/  \____/  \___   (Pegunungan)     │
│        [      ILLUSTRATION: WAREHOUSE      ]                     │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

### Aturan Penempatan Hero:
* **Posisi Teks:** Rata kiri (*left-aligned*) dengan `padding-left` mengikuti *container* utama (`max-width: 1280px`), atau rata tengah (*center-aligned*) tepat di zona 0%–32% dari tepi atas *container* gambar.
* **Zero Overlay:** Jangan menambahkan `rgba(0,0,0,0.4)` atau gradasi putih di atas gambar. Pastikan `background-color` halaman sama persis dengan warna langit gambar (`#F7F8F6`).
* **Mobile Breakpoint (`< 768px`):** Pisahkan teks dan gambar secara vertikal (*stack*). Teks berada di blok atas dengan latar `#F7F8F6`, diikuti gambar ilustrasi dengan rasio aspek utuh `16:9` tepat di bawahnya agar detail gudang tetap terbaca jelas.

## 5. Layout Grid, Borders & Spacing

* **Container Maksimal:** `1280px` dengan *padding* horizontal `1.5rem` (mobile) / `3rem` (desktop).
* **Border System:**
  * *Primary Divider & Card Frame:* `1px solid #111415`
  * *Secondary Grid Line:* `1px solid #9AA2A4` (terinspirasi garis sambungan beton pada pelataran gudang)
  * *Accent Rule:* `2px solid #A84A44` (hanya untuk *active tab* atau garis penanda kiri)
* **Spacing Scale (Basis `8px`):** `4px`, `8px`, `16px`, `24px`, `32px`, `48px`, `64px`, `96px`.
* **Corner Radius:** `0px` pada kartu, panel, input, dan tabel; mikro-radius `3px` khusus pada tombol (`.btn`).

## 6. Component Specifications

### A. Primary Button (Hard-Edge Tactile)
* **Default:** Background `#A84A44`, Teks `#F7F8F6`, Font `Open Mono Medium (500)`, Border `1.5px solid #111415`, Shadow `3px 3px 0px #111415`, Radius `3px`.
* **Hover:** Transform `translate(-1px, -1px)`, Shadow `4px 4px 0px #111415`.
* **Active:** Transform `translate(2px, 2px)`, Shadow `1px 1px 0px #111415`.

### B. Secondary Button (Outline)
* **Default:** Background `#F7F8F6`, Teks `#111415`, Font `Open Mono Medium (500)`, Border `1.5px solid #111415`, Shadow `none`.
* **Hover:** Background `#D8DCD9`, Shadow `3px 3px 0px #111415`.

### C. Editorial Card / Data Block
* **Structure:** Background `#F7F8F6` (atau `#D8DCD9` untuk variasi planar), Border `1px solid #111415`, Padding `24px`.
* **Header Indeks:** Gunakan pola `[01] // JUDUL` dengan font `--text-meta` (`400`) warna `#586163` dan titik indikator `6px x 6px` warna `#A84A44` atau `#7C9694`.

### D. Navigation Bar
* **Height:** `64px` fixed atau sticky.
* **Style:** Background `#F7F8F6`, Border bawah `1px solid #111415`.
* **Content:** Logo teks `Open Mono Medium (500)` di kiri + maks. 4 tautan menu datar + 1 tombol aksi kecil di kanan.

## 7. Pre-Release Checklist (Wajib Lulus)
1. **Tipografi:** Apakah seluruh teks hanya menggunakan `Open Mono` dengan bobot `400` (Regular) atau `500` (Medium)?
2. **Zero Blur Shadow:** Apakah semua `box-shadow` memiliki *blur radius* `0px` (hanya *offset* solid seperti `3px 3px 0px #111415` atau `none`)?
3. **Seamless Hero Sky:** Apakah warna latar halaman menyatu mulus dengan `--nm-canvas-white` (`#F7F8F6`)?
4. **Strict Accent Budget:** Apakah penggunaan warna `#A84A44` tetap di bawah 5% dari total luas layar?