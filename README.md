# Pipe Engineering Toolkit

Aplikasi web untuk mengautomasi perhitungan piping engineering.

Modul yang sudah jalan:

1. **Pipe Sizing** — liquid, gas, steam, two-phase
2. **Line hydraulic multi-segmen** — satu line, banyak diameter dan elevasi
3. **Pump hydraulics** — kurva sistem, TDH, titik operasi, daya
4. **Control valve sizing** — IEC 60534-2-1
5. **PSV sizing & flare** — API STD 520 Part I & II, API STD 521
6. **Sanitary tube sizing** — ASME BPE, termasuk evaluasi dead-leg
7. **Wall Thickness / Pressure Design ASME B31.3** + rating flange B16.5
8. **Jarak antar support** — dari teori balok, diverifikasi numerik
9. **Insulasi & rugi panas** — konduksi radial, radiasi, proteksi personel, CUI

Modul 1–5 dan 7 menangani **process piping** (NPS + schedule, ASME B31.3).
Modul 6 menangani kategori yang berbeda, **sanitary/hygienic tubing** (OD tube
+ wall gauge, ASME BPE) untuk pabrik farmasi, bioproses, dan makanan.

## Menjalankan

```bash
pip install -r requirements.txt
python run.py
```

Buka <http://127.0.0.1:8000>. Dokumentasi API otomatis ada di `/docs`.

Uji regresi (785 pemeriksaan, 10 suite):

```bash
python -m tests.run_all
```

## Kemampuan modul Pipe Sizing

| | |
|---|---|
| **Fasa** | Liquid, gas/vapour, steam, two-phase gas-liquid |
| **Mode** | Auto-select ukuran minimum, check ukuran tertentu, tabel banding, batch dari line list |
| **Satuan** | SI dan US customary, bisa di-toggle; engine internal selalu SI |
| **Properti fluida** | CoolProp otomatis dari P & T, dengan opsi override manual |
| **Ekspor** | XLSX berwarna per verdict, atau CSV |

### Yang dicek

- Batas kecepatan minimum & maksimum per service
- Pressure drop per 100 m dan dP total line
- Kecepatan erosional API RP 14E (`Ve = C/√ρ`)
- Mach number (gas/steam), termasuk deteksi *choked flow*
- NPSH available vs required, dengan margin praktik Hydraulic Institute / API 610
- Rezim aliran: laminar / kritis / turbulen, dan flow regime dua-fasa

## Kemampuan modul Line multi-segmen

Sebuah line adalah rangkaian segmen seri dari titik A ke titik B. Tiap segmen
punya diameter, panjang, elevasi, kekasaran, fitting, dan ΔP peralatan
sendiri.

Perhitungannya *marching*: tekanan keluar satu segmen menjadi tekanan masuk
segmen berikutnya. Untuk gas ini penting — densitas ikut turun sepanjang line,
sehingga kecepatan di hilir lebih tinggi daripada di hulu. Contoh nyata:
metana 20 t/h dalam 7,5 km pipa 6″ Sch 40 dari 40 bar-a — kecepatan naik dari
11,2 m/s menjadi 18,0 m/s dan densitas turun 38%. Menghitungnya sebagai satu
segmen seragam akan meremehkan kecepatan ujung hilir.

Tiap segmen dinilai terhadap kriteria service secara terpisah, sehingga
aplikasi bisa menunjuk **segmen mana** yang menjadi penentu. Segmen yang
ukurannya dikosongkan akan dipilihkan otomatis.

## Kemampuan modul Pump hydraulics

| | |
|---|---|
| **Total dynamic head** | `TDH = (P_tujuan − P_sumber)/(ρg) + (z_tujuan − z_sumber) + h_f,suction + h_f,discharge` |
| **Kurva sistem** | Dihitung ulang penuh di tiap laju — bukan diasumsikan `H = a + bQ²` — sehingga perubahan friction factor terhadap Reynolds ikut terwakili |
| **Titik operasi** | Perpotongan kurva pompa dengan kurva sistem, dicari dengan bisection; efisiensi dan NPSHr diinterpolasi di titik itu |
| **Daya** | Hidraulik → poros → motor, dengan margin motor API STD 610 (125/115/110% menurut rentang daya) |
| **NPSH** | NPSHa vs NPSHr dengan margin minimum maks(1,0 m; 10% NPSHr) |
| **BEP** | Preferred operating region 80–110% BEP per API 610 |

**Soal elevasi:** head statik seluruhnya diambil dari level permukaan cairan
sumber dan tujuan relatif terhadap centreline pompa. Elevasi per segmen
sengaja **tidak** dipakai untuk head — kalau ikut dihitung, head statiknya
terhitung dua kali. Aplikasi memberi peringatan bila Anda mengisinya.

## Kemampuan modul PSV dua-fasa / flashing (HEM numerik)

Menu fasa "Dua-fasa / flashing" di tab PSV & Flare. Untuk cairan yang
flashing saat dilepas lewat valve (blocked outlet pada cairan mendidih,
ekspansi termal cairan terkurung, dsb) — kasus yang sangat umum tapi tidak
tercakup oleh sizing gas/uap maupun cairan biasa.

### Kenapa bukan metode omega Leung/DIERS

Metode standar industri (Leung, AIChE J. 32(10):1622-1634, 1986,
doi:[10.1002/aic.690321006](https://doi.org/10.1002/aic.690321006), basis
API RP 520 Part I Annex C) TIDAK diimplementasikan — bentuk tertutupnya
(definisi omega dari flash dua-titik, persamaan rasio tekanan kritis untuk
inlet saturated vs subcooled) ada di paper berbayar tersebut dan laporan
proyek DIERS (eksklusif anggota AIChE/CCPS), tidak dapat diverifikasi dari
sumber terbuka. Menulis rumus safety-critical dari ingatan tanpa bisa
memeriksanya terhadap sumber primer bukan risiko yang pantas diambil.

### Yang dipakai sebagai gantinya

Homogeneous Equilibrium Model (HEM) **murni**, diselesaikan **numerik**
langsung dari properti CoolProp — bukan aproksimasi tertutup:

```
G(Pt) = ρ(Pt) · √( -2 · ∫[P1 to Pt] dP'/ρ(P') )
```

dengan ρ(P') diambil dari CoolProp di sepanjang lintasan **isentropik**
dari kondisi stagnasi, termasuk di dalam dome dua-fasa. Titik tercekik
dicari dengan memaksimumkan G(Pt) — metode ini tidak memerlukan
pendekatan omega yang aslinya dirancang tahun 1986 sebagai jalan pintas
untuk hitungan tangan, karena toolkit ini sudah terhubung ke CoolProp.

**Validasi**: pada batas cairan murni (tanpa flashing), hasil numerik
cocok dengan Bernoulli `√(2ρΔP)` — rumus yang sama dipakai modul PSV
cairan — dalam **0,017%**. Tren fisik lain (subcooling lebih besar →
fluks kritis lebih tinggi) terkonfirmasi monoton sesuai literatur.

### Soal arah konservatisme (sempat salah saya sampaikan ke user)

Literatur melaporkan HEM murni **meremehkan** fluks massa kritis dekat
saturasi (efek non-equilibrium). Untuk **sizing luas orifice**
(`A = W/G*`), G\* yang diremehkan menghasilkan **A yang dihitung lebih
besar** — valve jadi lebih besar dari kebutuhan nyata. Itu **konservatif**
(aman untuk soal kapasitas), bukan berbahaya. Risiko nyata dari potensi
oversizing ini adalah **chatter** (valve oversized bisa membuka-menutup
cepat, merusak seat) — beda jenis masalah, bukan valve gagal melindungi
vessel.

### Batasan

- Fluida harus dikenal CoolProp (mode manual tidak didukung — HEM
  butuh properti di sepanjang lintasan tekanan, bukan satu titik).
- Tidak ada koreksi non-equilibrium — hasilnya baseline aman, mungkin
  sedikit oversized dekat saturasi (lihat di atas).
- **Tidak terhubung ke iterasi backpressure discharge line** seperti PSV
  vapour/liquid — backpressure diperlakukan sebagai nilai tetap dari
  `superimposed_backpressure` saja.
- **Skenario kebakaran belum didukung** untuk fasa ini (fire case
  mengasumsikan boil-off uap jenuh, beda dari relief campuran).
- Kd = 0,85 default konservatif untuk HEM dua-fasa; verifikasi ke
  datasheet vendor untuk desain akhir.

## Kemampuan modul Control valve (IEC 60534-2-1)

| | |
|---|---|
| **Kasus ganda** | Minimum, normal, maksimum sekaligus — seperti datasheet sebenarnya |
| **Cairan** | Deteksi choked (`ΔP ≥ FL²(P1 − Ff·Pv)`), kavitasi bertingkat, dan flashing; indeks kavitasi σ |
| **Gas/uap** | Faktor ekspansi `Y = 1 − x/(3·Fγ·xT)`, dibatasi 2/3; deteksi choked dari xT |
| **Fp** | Faktor geometri perpipaan bila valve lebih kecil daripada pipa, diselesaikan iteratif |
| **Bukaan** | Persen travel per kasus untuk karakteristik linear / equal-percentage / quick-opening, dengan penilaian terhadap praktik 20–80% |
| **Saran ukuran** | Bila Kv rated belum diisi, aplikasi menyarankan nilai agar kasus maksimum jatuh di ~80% bukaan |
| **Kecepatan keluar** | Penyaringan ≤10 m/s cairan (≤5 m/s bila flashing), Mach ≤0,3 gas |

### Soal perhitungan Kv

Sama seperti modul PSV, Kv dihitung dari **definisinya sendiri** — laju air
dalam m³/h pada ΔP 1 bar — bukan dari konstanta bersatuan `N1`/`N2`/`N6` di
teks standar. Dalam SI murni itu menjadi satu konstanta tunggal:

```
Q[m³/s] = (Kv/36000)·√(ΔP[Pa]/ρ)          cairan
W[kg/s] = (Kv/36000)·Y·√(ΔP[Pa]·ρ₁)       gas
```

Faktor geometri `Fp` juga diturunkan, bukan dihafal: rugi reducer/expander
dipasang seri terhadap rugi valve, menghasilkan konstanta
`625,44 = 8·10¹²/(π²·36000²)`. Uji regresi memverifikasinya terhadap
hitungan tangan penuh, bukan terhadap rumus itu sendiri.

### Fluida kental: faktor `FR`, dan kenapa nilainya tidak dihitung sendiri

Untuk fluida kental, aliran di valve bisa belum turbulen penuh. IEC 60534-2-1
menuntut koreksi bilangan Reynolds:

```
Kv_dibutuhkan = Kv_turbulen / FR        (FR ≤ 1)
```

Karena FR ≤ 1, Kv yang dibutuhkan **naik** — valve harus lebih besar. Artinya
melaporkan nilai turbulen begitu saja bersifat **tidak konservatif**: valvenya
jadi kekecilan. Contoh nyata dari modul: oli 500 cP, 20 m³/h, ΔP 3 bar →
Reynolds valve hanya **354**, dan dengan FR = 0,7 Kv yang dibutuhkan melonjak
dari 10,95 ke 15,65 (**+43%**).

**Nilai FR-nya sendiri tidak dihitung modul ini, dan itu disengaja.** FR dibaca
dari kurva empiris IEC 60534-2-1 (Gambar B.1, berbeda untuk trim penuh dan trim
kecil), dan bentuk persis bilangan Reynolds valve `Rev` di standar itu memakai
konstanta bersatuan N2/N4 yang tidak dapat diverifikasi dari sumber terbuka —
standarnya berbayar. Mendigitasi kurva dari ingatan untuk perhitungan sizing
bukan risiko yang pantas diambil. Ini sikap yang sama dengan penolakan metode
omega Leung/DIERS di modul PSV.

Yang dilakukan modul sebagai gantinya:

1. **Menerima FR dari Anda** (kurva vendor atau salinan standar Anda sendiri),
   per kasus aliran, lalu mengerjakan aritmetikanya dengan benar.
2. **Menolak diam-diam.** Bila Reynolds valve < 10.000 dan FR belum diisi,
   kasus itu ditandai `perlu` dengan badge merah, disertai peringatan bahwa Kv
   yang tampil terlalu kecil.
3. **Menjaga saran ukuran.** Saran Kv rated otomatis ditandai
   `reliable: false` dan tidak boleh dipakai selama masih ada kasus yang
   membutuhkan FR tapi belum diisi — supaya angka yang tidak konservatif tidak
   menjalar menjadi pemilihan valve.

FR > 1 ditolak: efek kekentalan hanya bisa mengurangi kapasitas, tidak menambah.

### Contoh yang menunjukkan gunanya

Air 150 °C (Pv = 4,76 bar-a), globe valve, P1 = 12 bar-a:

| P2 | σ | Kondisi |
|---|---|---|
| 10,0 bar-a | 3,62 | aman |
| 7,0 bar-a | 1,45 | kavitasi awal |
| 5,2 bar-a | 1,06 | choked → kavitasi berat |
| 3,0 bar-a | 0,80 | **flashing** |

Metana, service identik, x = 0,60 — globe (xT 0,75) belum choked, tetapi
butterfly 90° (xT 0,20) sudah choked. Perbedaan xT antar jenis valve inilah
yang membuat butterfly sering keliru dipakai untuk dP besar.

## Kemampuan modul PSV & Flare (API STD 520 / 521)

| | |
|---|---|
| **Gas/uap** | Aliran tercekik dan tidak tercekik, dengan deteksi otomatis rasio kritis |
| **Cairan** | Termasuk koreksi viskositas Kv yang diselesaikan iteratif |
| **Kebakaran** | API 521: `Q = 43200·F·A^0,82` (drainase memadai) atau `70900`, delapan pilihan faktor lingkungan; laju uap dari panas laten CoolProp |
| **Skenario** | Blocked outlet, control valve gagal, kegagalan listrik, kegagalan pendinginan, tube rupture, ekspansi termal, kebakaran, custom |
| **Orifice** | Pemilihan dari daftar standar API STD 526 (D sampai T) dengan tabel utilisasi |
| **Aturan 3% inlet** | API 520 Part II, dihitung dari inlet line yang Anda definisikan pada kapasitas **rated** valve |
| **Backpressure** | Built-up dihitung dari discharge line, dengan batas per jenis valve (conventional 10%, balanced 30%, pilot 50%) |
| **Flare header** | Batas Mach 0,5 per API STD 521 |

### Soal perhitungan luas orifice

Luas dihitung dari **fisika nozzle secara langsung**, bukan dari konstanta
bersatuan di teks kode:

```
G = Kd·P1·√( M·k/(Z·R·T) · (2/(k+1))^((k+1)/(k−1)) )      tercekik
A = W / (G·Kb·Kc)
```

Keuntungannya: tidak ada konstanta bersatuan yang bisa salah dipakai, dan
Z serta k diambil dari properti fluida sebenarnya lewat CoolProp, bukan dari
asumsi gas ideal. Modul tetap menghitung ulang koefisien `C` milik API
(`C = 520·√(k(2/(k+1))^((k+1)/(k−1)))`) dan menampilkannya, supaya Anda bisa
memeriksa silang terhadap tabel API.

Hasilnya cocok dengan persamaan API 520 versi SI dalam **0,083%**. Selisih
itu bukan galat: persamaan API memakai dua konstanta yang sudah dibulatkan
(13160 dan 520), sedangkan nilai eksaknya adalah 519,5667. Uji regresi
mengunci angka ini secara eksplisit.

### Iterasi backpressure ↔ orifice

Ada lingkaran sebab-akibat yang nyata: backpressure menentukan Kb, Kb
menentukan luas, luas menentukan orifice, orifice menentukan kapasitas
rated, dan kapasitas rated menentukan backpressure yang terbentuk di
discharge line. Modul menyelesaikannya dengan iterasi sampai orifice
berhenti berubah, dan menampilkan riwayat putarannya.

Contoh nyata dari pengujian — metana 25 t/h, set 20 barg, discharge 60 m:

| Discharge | Built-up | % set | Kb | Orifice | Mach |
|---|---|---|---|---|---|
| 12″ | 0,40 barg | 2,0% | 1,000 | M | 0,42 ✅ |
| 10″ | 0,88 barg | 4,4% | 1,000 | M | 0,60 ⚠ |
| 8″ | 2,10 barg | 10,5% | 0,999 | M | 0,87 ❌ |
| 6″ | 4,74 barg | 23,7% | 0,961 | M | 0,88 ❌ |
| 4″ | 13,50 barg | 67,5% ❌ | 0,750 | **N** | 0,88 ❌ |

Baris terakhir menunjukkan seluruh rantainya: discharge line terlalu kecil →
backpressure tinggi → Kb turun → orifice naik satu tingkat → dan aliran
melalui valve menjadi tidak tercekik.

## Kemampuan modul Insulasi & rugi panas

Centang *"Hitung rugi panas dan suhu permukaan"* di tab Sizing. Modelnya
tahanan termal seri radial pada silinder:

```
R_pipa      = ln(r₂/r₁) / (2πk_pipa)
R_insulasi  = ln(r₃/r₂) / (2πk_ins)
R_permukaan = 1 / (2πr₃(h_konveksi + h_radiasi))

q' = (T_fluida − T_ambien) / ΣR        T_permukaan = T_ambien + q'·R_permukaan
```

Karena suhu permukaan menentukan h dan h balik menentukan suhu permukaan,
penyelesaiannya **iteratif** — tidak ada bentuk tertutup.

### Yang diverifikasi sendiri, dan yang tidak

| Bagian | Status |
|---|---|
| `ln(r₂/r₁)/(2πk)` | **Diturunkan sendiri.** Tes memverifikasinya dengan integrasi numerik hukum Fourier, bukan mempercayai rumus hafalan |
| `h_rad = εσ(Ts²+Ta²)(Ts+Ta)` | **Diturunkan sendiri.** Tes memeriksa identitasnya terhadap bentuk Stefan-Boltzmann penuh `εσ(Ts⁴−Ta⁴)/(Ts−Ta)` |
| Keseimbangan energi antar lapisan | **Diperiksa.** q lewat tiap lapisan dan permukaan harus sama |
| Properti udara (ρ, ν, k, Pr) | Dari **CoolProp**, bukan fit polinomial hardcoded |
| Korelasi konveksi Churchill-Chu | **`indicative`** — lihat bawah |

Korelasi konveksi alami mengacu *Churchill & Chu (1975), Int. J. Heat Mass
Transfer 18(9):1049-1053,
doi:[10.1016/0017-9310(75)90222-7](https://doi.org/10.1016/0017-9310(75)90222-7)*.
Papernya berbayar dan salinan open-access yang membandingkannya menolak
diakses, sehingga **koefisien 0,60/0,387/0,559 tidak dapat diverifikasi ke
sumber primer**. Yang diperiksa tes hanyalah perilaku batasnya — Nu berskala
Ra^(1/3) di rezim turbulen, Nu → 0,36 saat Ra → 0, dan Nu monoton naik. Itu
menunjukkan bentuknya masuk akal, **bukan** memverifikasi angkanya.

Menulis tes batas itu sendiri berguna: dua ekspektasi awal saya ternyata salah
(saya mengira asimtot turbulennya 0,15 — itu angka untuk geometri lain; untuk
silinder pada Pr = 0,7 asimtotnya 0,103), dan tesnya memaksa saya memeriksa
asimtotnya sungguhan alih-alih menebak.

### Kenapa ketidakpastian itu ditangani, bukan disembunyikan

Pengaruh h **kecil untuk rugi panas** (~11% pada rentang h yang wajar) tetapi
**besar untuk suhu permukaan** — dan suhu permukaan itulah kriteria proteksi
personel. Karena itu hasil selalu menyertakan **pita sensitivitas** terhadap h,
dan h boleh diisi manual dari nilai proyek Anda.

### Temuan yang berlawanan intuisi

Pada permukaan terinsulasi bersuhu sedang, **radiasi biasanya melebihi
konveksi** (contoh: 5,73 vs 3,41 W/m²K). Akibatnya emisivitas cladding lebih
menentukan daripada korelasi konveksi — dan **cladding aluminium mengilap
justru membuat permukaan lebih PANAS** (47,7 °C vs 37,6 °C untuk cat/galvanis),
karena kehilangan jalur pembuangan panas radiasi. Modul memberi peringatan
eksplisit saat radiasi mendominasi.

### Yang dicek

- **Rugi panas** per meter, dan suhu di tiap batas lapisan
- **Proteksi personel**: suhu permukaan terhadap batas sentuh (default 60 °C)
- **Risiko CUI** (corrosion under insulation), dinilai pada **suhu logam pipa**
  bukan suhu permukaan luar — zona −4 sampai 175 °C, tempat air yang masuk
  tidak menguap dan terperangkap di bawah insulasi
- Line dingin ditangani (rugi panas negatif = panas masuk)
- Konveksi paksa bila ada angin (Churchill-Bernstein, status sama)

Konduktivitas bahan insulasi berstatus `indicative`: nilai representatif yang
dipublikasi luas, bukan data produk. **k bahan insulasi naik terhadap suhu** —
untuk desain, ambil kurva k(T) dari datasheet pabrikan dan isi k manual.

## Kemampuan modul Jarak support

Centang *"Hitung jarak support"* di tab Sizing. Ukuran pipa diambil dari yang
terpilih hidraulik dan densitas isi dari fluida yang sudah didefinisikan, jadi
tinggal menjawab: **ukuran ini perlu ditopang tiap berapa meter?**

**Modul ini satu-satunya di toolkit yang seluruh isinya dapat diturunkan
sendiri** — tidak ada satu pun konstanta dari standar berbayar. Dua kriteria,
yang menentukan adalah yang menghasilkan bentang lebih pendek:

```
tegangan bending    M = wL²/Cm    →   L = √(Cm·S·Z / w)
defleksi (sag)      y = wL⁴/(Cd·E·I)  →   L = (Cd·E·I·y / w)^¼
```

### Koefisien balok tidak dihafal, tapi dihitung

Suite `tests/test_support.py` **menyelesaikan sendiri** persamaan
Euler-Bernoulli `EI·y'''' = w` dengan beda hingga, lalu mencocokkan hasilnya
terhadap koefisien yang dipakai modul:

| Kondisi tumpuan | Cm | Cd |
|---|---|---|
| Satu bentang, sendi-sendi | 8,0 | 76,8 *(= 384/5)* |
| Menerus, 3 bentang **(default)** | 10,0 | 145,8 |
| Menerus, banyak bentang | 9,5 | 152,7 |
| Satu bentang, jepit-jepit | 12,0 | 384,0 |

Baris sendi-sendi dan jepit-jepit adalah nilai klasik yang diketahui pasti dari
teori balok — solver mereproduksinya persis, dan **itulah yang memvalidasi
solvernya** sebelum dipakai untuk kasus menerus. Hasilnya: angka praktik
perpipaan yang lazim beredar (wL²/10 dan wL⁴/145EI) ternyata setara balok
menerus tiga bentang — bukan angka yang muncul entah dari mana.

Validasi silang lain: berat pipa 6″ Sch 40 yang dihitung modul = 28,26 kg/m,
cocok dengan nilai baku; dan bentang 6″ berisi air = 6,59 m, masuk rentang
praktik industri — semuanya tanpa memakai satu pun tabel berbayar.

### Yang ditolak, bukan ditebak

Tegangan izin **tidak** ditebak. Urutannya: nilai yang Anda isi, lalu S dari
pemeriksaan pressure design bila fiturnya aktif. Kalau dua-duanya tidak ada,
modul **melewati perhitungan dan menjelaskan alasannya** — bentang yang
dilaporkan dari tegangan izin karangan tidak akan berarti apa-apa.

### Batasan yang melekat pada teorinya

- Beban dianggap **terbagi rata**. Valve, flange besar, atau fitting berat
  adalah beban terpusat yang membuat rumus ini tidak berlaku — taruh support
  di dekatnya.
- Hanya beban berat (pipa + isi + insulasi). **Beban angin, gempa, ekspansi
  termal, dan water hammer tidak diperhitungkan**, dan modul ini bukan
  pengganti analisis fleksibilitas B31.3 bagian 319.
- Pipa horizontal lurus.
- Pipa kosong diperingatkan: line gas pun terisi air saat uji hidrostatik, dan
  ada opsi menghitung ulang dengan isi air.

## Kemampuan modul Sanitary tube (ASME BPE)

Modul ini menangani kategori piping yang **berbeda** dari semua modul lain di
toolkit ini. Perbedaannya bukan sekadar angka:

| | Process piping (modul lain) | Sanitary tubing (modul ini) |
|---|---|---|
| **Sizing** | NPS + Schedule (B36.10M/B36.19M) | OD tube + wall gauge (BPE/A270) |
| **Yang menentukan ukuran** | Kekuatan menahan tekanan (B31.3) | Kebersihan: CIP/SIP, drainabilitas, dead-leg |
| **Sambungan** | Butt-weld, socket-weld, flange, ulir | Tri-clamp bore-matched, las orbital |
| **Permukaan** | Tidak diatur | Ra dibatasi, sering dipoles/elektropolis |

Yang dihitung: pemilihan ukuran tube dari jendela kecepatan service, hidraulik
(Darcy–Weisbach, K-factor fitting, wall shear stress), evaluasi tiap dead-leg,
rezim kekasaran dinding, hold-up volume, cek drainabilitas, dan cek suhu
sanitasi.

### Hold-up volume

Isi internal line — berapa liter produk tertinggal di dalam pipa. Ini menentukan
produk yang hilang saat changeover, volume bilas, dan charge larutan CIP.
Perhitungannya geometri murni (`V = A × L`), ditambah volume tiap dead-leg.
Volume fitting tidak dihitung terpisah karena fitting higienis bore-matched
punya bore yang sama dengan tube, jadi sudah terwakili panjang lurusnya.

Yang membedakannya dari sekadar `A × L`: modul juga melaporkan **volume diam** —
bagian dead-leg yang berada di luar zona sirkulasi menurut korelasi Austen.
Itulah isi yang **tidak ikut tergantikan** saat line dibilas. Plus **waktu
turnover** (`V/Q`), yaitu berapa lama satu penggantian isi line.

Angka nol pada volume diam **bukan** cap aman: yang dihitung adalah penetrasi
sirkulasi, bukan kebersihan. Corcoran (2003) tetap menemukan air diam di semua
konfigurasi, dan modul menyatakan itu apa adanya di hasilnya.

### Kriteria dead-leg: kenapa 2D, bukan 6D

Ini bagian yang paling penting dan paling sering salah dipakai di lapangan.
Aturan lama "6D" masih beredar luas, padahal **dua studi independen di Dublin
City University sama-sama menyimpulkan aturan itu tidak memadai**:

- **Corcoran, B.G. (2003)**, *Pharmaceutical Water Systems and the 6D-Rule: A
  Computational Fluid Dynamics Analysis*, MEng thesis, Dublin City University.
  [doras.dcu.ie/17235](http://doras.dcu.ie/17235/)
  CFD + visualisasi dye dan hydrogen-bubble, tee 50 mm, loop 0,5–2,0 m/s,
  dead-leg 1D–6D. Kesimpulannya: *"The 6D-rule was found to be industrially
  irrelevant. 1 to 2D configurations should be used to avoid stagnation."*
- **Austen, B.L. (2005)**, *Pharmaceutical Water Systems: A Thermal-Fluid
  Analysis of Pipe Dead-Legs*, MEng thesis, Dublin City University.
  [doras.dcu.ie/17237](http://doras.dcu.ie/17237/)
  Rig eksperimen, dead-leg 2D/4D/6D. Kesimpulannya: *"The 6d rule was shown to
  be inadequate for both fluid mixing and loop temperature penetration."*

Tiga temuan lain dari kedua studi itu ikut dipakai sebagai peringatan aktif di
modul, karena ketiganya berlawanan dengan intuisi umum:

1. **Dead-leg tidak pernah dibersihkan oleh aliran.** Corcoran menemukan tidak
   ada satu pun konfigurasi yang menghasilkan wall shear stress tinggi di dalam
   branch. Yang membersihkan dead-leg adalah aksi kimia dan panas — menaikkan
   kecepatan loop tidak menolong.
2. **Mengecilkan diameter branch justru MENAMBAH stagnasi**, bukan menguranginya.
3. **Dead-leg panjang tidak ikut tersanitasi panas.** Austen mengukur: dengan
   loop pada 80 °C, dasar dead-leg 6D masih 45 °C setelah dua jam — bukan
   mensterilkan, justru menahan suhu di zona pertumbuhan bakteri.

Bahkan konfigurasi 2D yang lolos pun tetap menyisakan air diam: Corcoran mencatat
*"all configurations had some quiescent water"*. Modul melaporkan ini apa adanya,
bukan memberi cap "aman".

### Korelasi penetrasi dead-leg

Selain verdict L/d, modul memprediksi seberapa dalam fluida loop benar-benar
bersirkulasi ke dalam branch, memakai korelasi Austen (2005) pers. 4:

```
lp/d = 0,0456 × (L/d)^0,72 × Re^0,29        R² = 0,91
```

**Koefisiennya sengaja tidak diambil mentah dari teks tesis.** Tesisnya mencetak
`0,05`, tetapi angka itu tidak mereproduksi tabel prediksi tesis itu sendiri
(Tabel 3.13–3.15) — melesetnya sistematis ~9,6%. Regresi ulang terhadap ke-19
titik data di tabel-tabel tersebut memberi `0,0456`, yang cocok dengan galat
maksimum 0,69%. Eksponen 0,72 dan 0,29 terkonfirmasi persis. Test
`tests/test_sanitary.py` mengunci reproduksi ini terhadap angka tesisnya.

Rentang validitas data asal: Re 2,5×10⁴–2,0×10⁵, L/d 2–6, air panas, loop 50 mm.
Di luar itu hasil ditandai sebagai ekstrapolasi.

### Kecepatan BUKAN pengendali biofilm

Modul memberi batas kecepatan per service, tetapi selalu disertai peringatan ini,
karena keliru memahaminya adalah kesalahan desain yang mahal. Austen (2005) s.1.10.3
menelusuri bahwa aturan jempol **0,3 m/s** aslinya adalah pedoman CIP yang
kemudian **salah diterapkan** ke loop resirkulasi sebagai alat kendali biofilm,
dan menyimpulkan tidak ada satu kecepatan pun yang bisa dipakai untuk itu.
Alasannya fisis: di sublapisan laminar dekat dinding, shear-nya tetap tidak cukup
melepas sel bakteri berapa pun kecepatan rata-ratanya. Jadi batas kecepatan di
modul ini mencegah stagnasi dan mendukung CIP — bukan menghapus biofilm.

### Ra bukan kekasaran hidraulik: konversi ke kₛ

Colebrook/Moody membutuhkan **kekasaran ekivalen sand-grain (kₛ)** ala Nikuradse,
sedangkan yang dikeluarkan profilometer dan dipakai spesifikasi ASME BPE adalah
**Ra** (rata-rata aritmetik simpangan profil). Keduanya besaran berbeda, dan Ra
selalu lebih kecil — memakai Ra mentah meremehkan gesekan. Modul memakai:

```
kₛ = 5,683 × Ra        (Adams, Grant & Watson 2012, doi:10.11159/ijmem.2012.008)
```

**Status konstanta ini: `indicative`.** Teks lengkap makalahnya tidak dapat
diakses (berbayar, dan mirror-nya menolak permintaan), dan rekonstruksi geometri
susunan bola heksagonal yang saya coba sendiri **tidak** mereproduksi 5,683 —
beberapa varian memberi rasio 11–21. Jadi angka ini diambil dari laporan
sekunder, belum terverifikasi mandiri, dan ditandai demikian di kode.

Kenapa tetap dipakai meski belum terverifikasi: arahnya konservatif (kₛ > Ra →
f lebih besar → dP lebih besar), dan **dampak praktisnya kecil**. Modul
menghitung bilangan kekasaran dinding kₛ⁺ = (kₛ/D)·Re·√(f/8) dan melaporkannya:

| Finish | Ra (µm) | kₛ (µm) | kₛ⁺ | Rezim |
|---|---|---|---|---|
| SF6 elektropolis | 0,38 | 2,16 | 0,47 | smooth |
| SF4 mech. polish | 0,51 | 2,90 | 0,64 | smooth |
| SF2 mech. polish | 0,64 | 3,64 | 0,80 | smooth |
| mill finish | 1,60 | 9,09 | 2,06 | smooth |

*(tube 1½", air 80 °C, v = 1,75 m/s, Re = 1,67×10⁵)*

Semuanya **kₛ⁺ < 5**, artinya kekasaran tenggelam di sublapisan viskos dan
alirannya *hydraulically smooth*: faktor gesekannya sama dengan tube mulus
sempurna. Selisih f antara memakai Ra mentah dan kₛ hanya **2,9%**. Jadi
ketidakpastian konstanta 5,683 tidak menggerakkan hasil selama tube-nya dipoles
— dan kalau suatu saat kₛ⁺ naik ke rezim transisi, modul akan memberi tahu.

### Dimensi tube: file data yang Anda kendalikan

Semua standar yang mengatur dimensi tube higienis berbayar dan tidak satu pun
teksnya dapat diverifikasi: **ASME BPE Tabel DT-3**, **ASTM A270** (seri inci),
**ISO 2037**, **DIN 11850**, **BS 4825** (seri metrik). Penelusuran sumber
alternatif buntu untuk semuanya.

Karena itu tabelnya **tidak di-hardcode**, melainkan ditaruh di
`data/sanitary_tubes.json` yang bisa Anda edit — pola yang sama dengan
`data/allowable_stress.json`:

- Cocokkan angkanya dengan salinan standar proyek Anda, lalu ubah `status` seri
  itu menjadi `"verified"`. Peringatan `indicative` untuk seri tersebut berhenti.
- **Seri metrik sengaja tidak diisi angka tebakan.** Dimensinya berbeda dari
  seri inci dan salah pakai menghasilkan ID yang keliru. Tambahkan sendiri dari
  standar Anda — formatnya dicontohkan di dalam file.
- Perubahan file langsung terbaca **tanpa restart server** (cache berbasis mtime).

Untuk satu-dua ukuran di luar tabel, ada mode **Tube kustom**: masukkan OD dan
tebal dinding langsung. Hasilnya ditandai berasal dari Anda, bukan dari tabel.

### Batasan modul sanitary
- K-factor fitting memakai **Crane TP-410**, yang disusun untuk fitting industri
  (berulir/flange), bukan fitting higienis tri-clamp bore-matched yang jauh lebih
  mulus. Rugi minor yang dilaporkan cenderung **terlalu besar** untuk sistem
  sanitary. Penelusuran literatur tidak menemukan set K-factor khusus higienis
  yang terpublikasi terbuka. Dua kompensasinya: sambungan tri-clamp bore-matched
  praktis mulus (K ≈ 0) sehingga tidak perlu dimasukkan, dan tiap fitting punya
  kolom **K override** untuk data vendor. Yang paling terpengaruh adalah
  **diaphragm valve** — Crane memberi L/D = 149, dan pada contoh loop 1½" nilai
  itu menyumbang K = 6,26 dari total 10,6. Kalau punya Kv/K vendor, override.
- Kelas surface finish dipakai untuk kekasaran hidraulik, **bukan** untuk menilai
  cleanability — batas Ra untuk cleanability adalah urusan spesifikasi fabrikasi,
  bukan perhitungan di sini.
- Hanya **cairan**. Untuk uap SIP gunakan tab Pipe Sizing.
- Tidak menghitung tebal dinding untuk tekanan. Tube dinding tipis hampir selalu
  dibatasi kebersihan, bukan tekanan — tapi bila sistem Anda bertekanan tinggi,
  verifikasi terpisah.

## Kemampuan modul Wall Thickness (ASME B31.3)

| | |
|---|---|
| **Pipa lurus** | para. 304.1.2(a): `t = PD / (2(SEW + PY))`, `tm = t + c`, `T = tm/(1−mill tol)` |
| **Dinding tebal** | para. 304.1.2(b): deteksi `t ≥ D/6` dan `P/(SE) > 0,385`, koefisien Y geometrik |
| **Bend** | para. 304.2.1: faktor I untuk intrados / extrados / sidewall |
| **Hydrotest** | para. 345.4.2: `P_test = 1,5 × P_design × (S_test/S_design)`, rasio dibatasi 6,5 |
| **MAWP** | Kebalikan 304.1.2(a) untuk tiap schedule di NPS tersebut |
| **Pemilihan schedule** | Schedule paling tipis yang memenuhi, dengan lantai dari piping spec |

Modul ini juga menempel pada modul sizing: centang *"Cek pressure design"* di
tab sizing, dan aplikasi akan memeriksa apakah ukuran yang lolos hidraulik juga
kuat menahan tekanan — lengkap dengan saran schedule pengganti bila gagal.

### Rating flange ASME B16.5

Centang *"Cek rating flange ASME B16.5"* di tab Wall thickness, dan aplikasi
memilih **kelas flange paling rendah** yang ratingnya memenuhi tekanan desain
pada suhu desain yang sama dengan pipanya. Ini pemeriksaan terpisah: pipa bisa
lolos 304.1.2 sementara flange di line yang sama tidak punya kelas yang
memadai — dan sebaliknya.

Yang dikerjakan modul adalah **logikanya, bukan angkanya**:

- Interpolasi **linear** antar titik suhu tabel (praktik yang diizinkan B16.5)
- Pemilihan kelas terendah yang memadai, dengan margin per kelas
- **Ekstrapolasi ditolak.** Di luar rentang tabel aplikasi menolak menghitung,
  bukan menarik garis lurus — di ujung atas rating turun cepat karena masuk
  daerah creep, sehingga ekstrapolasi linear memberi rating yang terlalu besar.

Angkanya sendiri ada di `data/flange_ratings.json` yang dapat Anda edit, dengan
status `indicative` karena B16.5 berbayar dan tidak dapat diverifikasi — pola
yang sama dengan `allowable_stress.json` dan `sanitary_tubes.json`. Cocokkan ke
salinan edisi proyek Anda lalu tandai `verified`, dan tambahkan grup material
lain (1.2, 2.1, 2.2, …) dengan bentuk yang sama.

Karena tabelnya Anda yang mengedit, aplikasi menjalankan **validator
konsistensi** sebelum memakainya, dan menolak tabel yang mustahil secara fisis:

| Salah ketik | Yang ditangkap |
|---|---|
| Rating naik saat suhu naik | Kekuatan material tidak bertambah saat dipanaskan |
| Kelas tinggi lebih lemah dari kelas rendah | Class 300 harus di atas Class 150 di tiap suhu |
| Jumlah rating ≠ jumlah titik suhu | Baris tabel tidak sejajar |
| Rating ≤ 0, atau suhu tidak urut menaik | Tabel rusak |

### Soal allowable stress

Perhitungan B31.3 membutuhkan nilai S dari Table A-1, yang merupakan tabel
milik ASME dan **berbeda antar edisi**. Aplikasi ini menyediakannya sebagai
file data yang dapat Anda edit: `data/allowable_stress.json`, berisi 25
material umum (carbon steel, alloy, stainless, duplex, nickel, API 5L).

Setiap material membawa field `status`. Semua nilai bawaan berstatus
`indicative` — artinya **belum diverifikasi** terhadap edisi B31.3 proyek Anda.
Aplikasi menampilkan peringatan pada setiap hasil yang memakainya. Setelah
Anda mencocokkan dengan Table A-1, ubah `status` menjadi `verified` dan isi
`edition`; peringatannya akan hilang.

Cara paling aman: masukkan S secara **manual** di UI. Nilai manual selalu
mengalahkan database dan tidak pernah diberi peringatan verifikasi.

## Dasar perhitungan

| Aspek | Acuan |
|---|---|
| Dimensi pipa | ASME B36.10M (carbon/alloy), ASME B36.19M (stainless, schedule "S") |
| Friction factor | Colebrook-White; 64/Re untuk laminar; interpolasi di Re 2000–4000 |
| Pressure drop pipa lurus | Darcy-Weisbach |
| Fitting & valve | Crane TP-410, `K = (L/D)·f_T`; reducer/expander pakai rumus geometrik Crane |
| Gas & steam | Persamaan aliran isotermal, dengan deteksi choked flow |
| Two-phase | Beggs & Brill (1973) + koreksi Payne (1979); alternatif Lockhart-Martinelli/Chisholm dan homogeneous no-slip |
| Kecepatan erosional | API RP 14E |
| Properti fluida | CoolProp (air/steam via IAPWS-95) |
| Batas kecepatan & dP | Ludwig Vol. 1, GPSA Section 17, Perry's Section 6 |
| Line multi-segmen | Marching per segmen; densitas gas diperbarui dari tekanan lokal secara isotermal |
| Pump hydraulics | API STD 610 (margin motor, preferred operating region), Hydraulic Institute (margin NPSH), Ludwig Vol. 1 Bab 3 |
| Control valve | IEC 60534-2-1 — Kv dari definisinya, faktor Y, Fp, FL, xT, Ff |
| PSV sizing | API STD 520 Part I (luas orifice), Part II (aturan 3% inlet), API STD 526 (orifice standar) |
| PSV dua-fasa/flashing | HEM numerik dari properti CoolProp (bukan metode omega Leung/DIERS — sumber primer tidak dapat diverifikasi); tervalidasi 0,017% terhadap Bernoulli di batas cairan murni |
| Kebakaran & flare | API STD 521 (masukan panas kebakaran, batas backpressure, Mach header) |
| Wall thickness / pressure design | ASME B31.3 para. 304.1.2, Table 304.1.1, para. 304.2.1, para. 345.4.2 |
| Quality factor Ej | ASME B31.3 Table A-1B |
| Allowable stress | `data/allowable_stress.json` — wajib diverifikasi ke Table A-1 edisi proyek |

### Soal ASME

ASME B31.1 dan B31.3 **tidak** mengatur pemilihan ukuran pipa berdasarkan
hidraulik. Kode tersebut mengatur *pressure design*: ketebalan dinding,
rating, dan tegangan. Batas kecepatan serta pressure drop yang dipakai alat
ini berasal dari praktik industri dan **harus diverifikasi terhadap piping
specification proyek**, karena setiap perusahaan menetapkan angkanya sendiri.
Semua nilai default dapat di-override lewat UI, API, maupun kolom line list.

## Batasan yang harus disadari

- Modul B31.3 hanya mencakup **tekanan dalam pada pipa lurus dan bend**.
  Yang belum ada: tekanan luar/vakum (304.1.3 → BPVC VIII-1 UG-28),
  reinforcement percabangan (304.3), miter bend (304.2.3), blank & closure,
  flange rating (B16.5), serta beban sustained/occasional dan analisis
  fleksibilitas (bagian 319).
- Faktor W di rentang creep memakai **pendekatan konservatif**, bukan
  Table 302.3.5 yang sebenarnya. Untuk las memanjang di atas 510 °C,
  verifikasi W terhadap tabelnya sendiri.
- Modul line dan pompa hanya menangani **jalur seri tunggal** — tidak ada
  percabangan, tidak ada loop, dan laju massa dianggap konstan sepanjang line.
  Untuk jaringan bercabang, hitung tiap cabang sebagai line terpisah.
- Modul **Pipe Sizing** (tab pertama) tetap memakai satu segmen seragam. Untuk
  line yang berganti diameter atau berelevasi rumit, gunakan tab **Line
  multi-segmen**.
- Modul pompa berlaku untuk **cairan** saja, dan hanya pompa sentrifugal
  (kurva head-flow). Pompa positive displacement tidak tercakup.
- Modul PSV menghasilkan luas orifice **yang dibutuhkan** dan pemilihan awal
  API 526. Yang mengikat tetap **kapasitas bersertifikat** (National Board)
  dari valve yang dibeli — selalu verifikasi ke datasheet vendor. Kd 0,975
  (uap) dan 0,65 (cairan) adalah nilai praperkiraan yang diizinkan API 520
  ketika Kd bersertifikat belum diketahui.
- Kurva Kb dan Kw (API 520 Fig. 30 dan 31) adalah **digitasi kasar**. Untuk
  desain, pakai kurva vendor valve yang sebenarnya.
- Relief **vakum** belum ada.
- PSV dua-fasa/flashing (HEM): tidak ada koreksi non-equilibrium,
  tidak terhubung ke iterasi backpressure discharge line, dan skenario
  kebakaran belum didukung untuk fasa ini. Lihat bagian di atas untuk
  penjelasan arah konservatismenya.
- Modul control valve **tidak** memprediksi kebisingan (IEC 60534-8-3 untuk
  aerodinamik, 8-4 untuk hidrodinamik). Penyaringannya hanya lewat kecepatan
  dan Mach di keluaran valve — untuk service choked atau dP besar, minta
  perhitungan kebisingan dari vendor.
- Nilai `FR` **tidak dihitung sendiri** oleh aplikasi — hanya diterapkan bila
  Anda mengisinya. Lihat bagian di bawah.
- `FL`, `xT`, dan `Fd` adalah nilai **tipikal per jenis valve**, bukan data
  merek tertentu. Selisihnya bisa besar, terutama `xT` pada butterfly dan
  ball valve.
- Skenario kebakaran memakai panas laten pada kondisi relieving. Mendekati
  titik kritis panas laten menuju nol dan metode API 521 tidak berlaku —
  modul akan menolak dengan pesan yang jelas.
- ID yang dipakai untuk **hidraulik** adalah nominal, tanpa mengurangkan
  corrosion allowance. Bila corrosion allowance besar, ID akhir masa pakai
  lebih kecil dan dP-nya lebih tinggi — hitung ulang hidraulik dengan ID
  terkorosi bila itu menentukan.
- Korelasi dua-fasa bersifat empiris dengan ketidakpastian tipikal ±20–50%
  pada dP. Hasilnya screening, bukan pengganti simulator multiphase.
- Aliran gas diasumsikan **isotermal**. Untuk ekspansi cepat atau line
  terisolasi penuh, aliran mendekati adiabatik dan hasilnya akan berbeda.
- Kriteria PSV inlet 3% (API 520) dan backpressure flare belum menjadi check
  otomatis; service `psv_inlet` dan `flare_header` baru membatasi Mach.

## Struktur

```
backend/
  core/
    units.py       konversi satuan (batas SI ↔ user)
    pipe_data.py   tabel ASME B36.10M / B36.19M + kekasaran
    fluid.py       wrapper CoolProp + input manual
    fittings.py    K-factor Crane TP-410
    hydraulics.py  Darcy-Weisbach, Colebrook, aliran gas isotermal
    twophase.py    Beggs & Brill, Lockhart-Martinelli, homogeneous
    criteria.py    tabel service, evaluator PASS/FAIL, NPSH
    sizing.py      orkestrator ketiga mode
    batch.py       line list CSV/XLSX masuk dan keluar
    materials.py   database allowable stress, koefisien Y, faktor E & W
    flange.py      rating tekanan-suhu flange B16.5 + validator tabel
    support.py     jarak antar support dari teori balok Euler-Bernoulli
    insulation.py  rugi panas, suhu permukaan, proteksi personel, CUI
    thickness.py   engine ASME B31.3 (murni mm/MPa)
    pressure_design.py  orkestrator B31.3 (satuan, material, hasil)
    network.py     marching line multi-segmen
    pump.py        TDH, kurva sistem, titik operasi, daya
    line_service.py     orkestrator line & pompa (satuan, auto-size)
    relief.py      engine API 520/521 + orifice API 526 (murni SI)
    relief_twophase.py  engine HEM numerik untuk PSV dua-fasa/flashing
    relief_service.py   orkestrator PSV (skenario, iterasi backpressure)
    control_valve.py    engine IEC 60534 (murni SI)
    cv_service.py       orkestrator control valve (kasus ganda, bukaan)
    sanitary.py         engine tube higienis BPE + korelasi dead-leg (murni SI)
    sanitary_service.py orkestrator sanitary (satuan, pemilihan tube)
  models/schemas.py  skema request pydantic
  api/routes.py      endpoint HTTP
data/
  allowable_stress.json  tabel S yang dapat diedit user
  sanitary_tubes.json    tabel dimensi tube higienis yang dapat diedit user
  flange_ratings.json    rating flange B16.5 yang dapat diedit user
frontend/            HTML + CSS + JS vanilla, tanpa build step
  app.js             tab sizing + batch
  thickness.js       tab wall thickness B31.3
  lines.js           tab line multi-segmen + pompa (termasuk grafik SVG)
  psv.js             tab PSV & flare
  cv.js              tab control valve
  sanitary.js        tab sanitary tube (BPE)
tests/
  test_engine.py      73 uji hidraulik
  test_thickness.py  114 uji B31.3 & rating flange B16.5
  test_batch.py       31 uji line list
  test_line_pump.py   73 uji multi-segmen & pompa
  test_relief.py     109 uji PSV & flare
  test_control_valve.py 108 uji control valve, FR, & satuan standar
  test_relief_twophase.py  37 uji HEM dua-fasa (termasuk validasi Bernoulli)
  test_support.py     49 uji jarak support (koefisien balok diverifikasi numerik)
  test_insulation.py  62 uji insulasi (tahanan silinder diverifikasi numerik)
  test_sanitary.py   118 uji sanitary BPE (termasuk reproduksi tabel tesis Austen)
  run_all.py          jalankan semuanya
```

## API

| Endpoint | Guna |
|---|---|
| `GET /api/meta` | Semua data referensi: fluida, service, schedule, fitting, satuan |
| `GET /api/pipe/{nps}/{schedule}` | Dimensi satu ukuran pipa |
| `GET /api/fluid?name=…&pressure=…` | Pratinjau properti fluida |
| `POST /api/size` | Perhitungan sizing satu line |
| `POST /api/line` | Hidraulik line multi-segmen |
| `POST /api/pump` | Kurva sistem, TDH, titik operasi, daya, NPSH |
| `GET /api/psv/meta` | Skenario relief, orifice API 526, faktor lingkungan kebakaran |
| `POST /api/psv` | Sizing PSV + cek 3% inlet, backpressure, dan Mach flare |
| `GET /api/cv/meta` | Jenis valve (FL, xT, Fd) dan karakteristik |
| `POST /api/cv` | Sizing control valve IEC 60534 untuk beberapa kasus aliran |
| `POST /api/sanitary` | Sizing tube higienis BPE + evaluasi dead-leg, drainabilitas, sanitasi |
| `GET /api/materials` | Katalog material, faktor E, kelas Y, status verifikasi |
| `POST /api/thickness` | Perhitungan wall thickness ASME B31.3 |
| `GET /api/batch/template.csv` | Template line list |
| `POST /api/batch` | Sizing massal dari CSV/XLSX |
| `POST /api/batch/export` | Ubah hasil batch jadi XLSX atau CSV |

Contoh:

```bash
curl -X POST http://127.0.0.1:8000/api/size \
  -H "Content-Type: application/json" -d '{
  "unit_system":"SI","mode":"compare","phase":"liquid","tag":"P-1001",
  "fluid":{"source":"coolprop","name":"Water / Steam",
           "pressure":{"value":8,"unit":"barg"},
           "temperature":{"value":40,"unit":"C"}},
  "flow":{"basis":"volumetric","value":120,"unit":"m3/h"},
  "line":{"length":{"value":250,"unit":"m"},
          "elevation_change":{"value":12,"unit":"m"},
          "fittings":[{"key":"elbow_90_lr","quantity":10},
                      {"key":"gate_valve","quantity":4}]},
  "selection":{"schedule":"40","nps_max":"16"},
  "criteria":{"service":"pump_discharge"}}'
```

## Batch / line list

Unduh template, isi satu baris per line, unggah kembali. Kolom yang
dikosongkan memakai default yang dipilih di UI. Kolom fitting memakai awalan
`fit_`, misalnya `fit_elbow_90_lr = 12`. Daftar key fitting dan service yang
sah ada di `GET /api/meta`.

## Batch / line list

Line list sekarang menghasilkan ukuran **dan** pressure design B31.3 dalam
satu jalan. Kolom `material`, `design_pressure`, `design_temperature`,
`corrosion_allowance`, dan `min_schedule` bersifat opsional per baris —
baris yang mengisinya akan diperiksa B31.3, baris yang mengosongkannya
tidak. Jadi satu file boleh memuat campuran keduanya. Hasil ekspor Excel
mewarnai kolom verdict hidraulik dan verdict B31.3 secara terpisah.

## Satuan aliran kondisi standar

Gas hampir selalu dikutip dalam satuan kondisi standar, bukan kondisi
operasi. Aplikasi menerima `Nm3/h`, `Nm3/d`, `Sm3/h`, `Sm3/d`, `scfm`,
`scfh`, `MMscfd`, dan `MSCFD` di semua modul.

Satuan ini menyatakan volume pada kondisi **standar**, sehingga konversinya
ke laju massa memakai densitas standar dari massa molar
(`ρ_std = P_std·M/(R·T_std)`), bukan densitas operasi. `Nm3` memakai 0 °C,
`Sm3` memakai 15 °C (ISO 13443), dan `scf` memakai 60 °F & 14,696 psia.
Bila massa molar tidak diketahui (fluida manual), aplikasi menolak dengan
pesan yang menjelaskan apa yang harus diisi — bukan diam-diam memakai
densitas operasi.

## Referensi yang memvalidasi (dan mengoreksi) asumsi toolkit

Beberapa default di toolkit ini ditelusuri ke literatur akademik memakai
`paper-search-mcp`, bukan sekadar dikutip dari buku pegangan tanpa dicek.
Tiga temuan berikut mengubah cara toolkit **melaporkan** default, meski
angka defaultnya sendiri tidak diubah (angkanya tetap yang lazim dipakai
industri — yang berubah adalah kejujuran soal keterbatasannya):

1. **Konstanta C API RP 14E asalnya C=160, bukan C=100.** US Navy
   memakai C=160 untuk pipa baja karbon bebas padatan semasa PD II;
   API menurunkannya ke C=100 saat diadopsi ke RP 14E, dan penurunan
   itu sendiri tidak terdokumentasi dengan baik.
   *Sani, Huizinga, Esaklul & Nesic, "Review of the API RP 14E Erosional
   Velocity Equation: Origin, Applications, Misuses and Limitations",
   Wear 428-429 (2019) 610-628*, doi:[10.1016/j.wear.2019.01.119](https://doi.org/10.1016/j.wear.2019.01.119)

2. **C-factor TIDAK berlaku untuk service berpasir atau erosi-korosi
   gabungan** — bukan soal memilih angka C yang "benar", tapi karena
   variabel yang menentukan (laju padatan, geometri) tidak ada sama
   sekali di rumus API RP 14E. Untuk fluida berpasir, Salama mengusulkan
   bentuk yang sama sekali berbeda: `Ve = S·D·√ρm/√W` (W = laju produksi
   pasir). Toolkit sekarang menandai service `twophase_sand_laden` dan
   `twophase_corrosive` dengan peringatan ini secara eksplisit, alih-alih
   menyarankan "turunkan C" seolah itu solusi yang berdasar.
   *Salama, "An Alternative to API 14E Erosional Velocity Limits for
   Sand-Laden Fluids", ASME J. Energy Resour. Technol. 122(2):71 (2000)*,
   doi:[10.1115/1.483167](https://doi.org/10.1115/1.483167)

3. **Koreksi Payne di modul dua-fasa bukan penyesuaian teoretis** —
   diturunkan dari eksperimen aliran gas/air pada pipa 2 inci sepanjang
   550 kaki dengan profil hilly-terrain (naik-turun berulang), yang
   memvalidasi Beggs & Brill terhadap data lapangan sungguhan. Ini
   mengonfirmasi pemilihan Beggs & Brill sebagai default modul
   [twophase.py](backend/core/twophase.py) bukan pilihan sembarangan.
   *Payne, Palmer, Brill & Beggs, "Evaluation of Inclined-Pipe, Two-Phase
   Liquid Holdup and Pressure-Loss Correlations Using Experimental Data",
   JPT 31(9):1198-1208 (1979)*, doi:[10.2118/6874-PA](https://doi.org/10.2118/6874-PA)

4. **Aturan dead-leg "6D" tidak memadai, dan aturan kecepatan 0,3 m/s
   salah diterapkan** — dua koreksi sekaligus untuk modul sanitary, dari
   dua tesis DCU. Aturan 6D disimpulkan *"industrially irrelevant"* dan
   diganti batas 1–2D. Terpisah dari itu, aturan jempol 0,3 m/s yang luas
   dipakai sebagai kendali biofilm di loop resirkulasi ternyata aslinya
   pedoman CIP yang salah alamat — dan secara fisis memang tidak bisa
   bekerja, karena shear di sublapisan laminar tidak pernah cukup melepas
   sel bakteri berapa pun kecepatan rata-ratanya. Modul
   [sanitary.py](backend/core/sanitary.py) memakai batas 2D dan menyertakan
   peringatan eksplisit bahwa kecepatan bukan pengendali biofilm.
   *Corcoran (2003)*, [doras.dcu.ie/17235](http://doras.dcu.ie/17235/) dan
   *Austen (2005)*, [doras.dcu.ie/17237](http://doras.dcu.ie/17237/)

   Koefisien korelasi penetrasi dead-leg juga **dihitung ulang, bukan
   disalin**: angka yang tercetak di tesis (0,05) meleset ~9,6% terhadap
   tabel prediksi tesis itu sendiri; regresi ulang memberi 0,0456 dengan
   galat maksimum 0,69%. Ini pola yang sama dengan aturan proyek soal
   jangan memakai konstanta mentah tanpa cross-check.

## Rencana modul berikutnya

1. Prediksi kebisingan control valve (IEC 60534-8-3 / 8-4)
2. Branch reinforcement B31.3 para. 304.3
3. Flexibility screening B31.3 bagian 319
4. Sanitary: rouging/derouging dan cek SIP uap

---

Hasil perhitungan alat ini adalah bantuan engineering, bukan pengganti
verifikasi oleh engineer yang kompeten dan piping specification proyek.
