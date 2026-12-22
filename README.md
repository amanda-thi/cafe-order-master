# Suji Resto & Cafe — Multi-Tenant Cafe SaaS

Aplikasi untuk **Suji Resto & Cafe**: pelanggan memindai QR meja untuk melihat menu, memesan, membayar, dan melacak pesanan; kasir mengelola antrean pesanan, membuat pesanan manual, menerima pembayaran, dan menyesuaikan stok produk jadi; admin mengelola katalog, meja & QR, staf, pengetahuan AI, pengaturan, dan laporan penjualan; pelanggan bisa bertanya ke asisten AI yang hanya memakai data cafe terkait.

> Nama cafe yang tampil di menu pelanggan diambil dari data cafe di database (bisa diubah di **Admin → Pengaturan → Nama cafe**). Saat membuat cafe baru lewat CLI/seed di bawah, gunakan `--cafe-name "Suji Resto & Cafe"` dan slug `suji-resto-cafe`.

Dokumentasi lengkap ada di [`docs/`](docs/) (salinan identik di [`smart-cafe/docs/`](smart-cafe/docs/)):

- [`PROJECT_CONTEXT.md`](docs/PROJECT_CONTEXT.md) — ruang lingkup, aturan bisnis, keputusan implementasi.
- [`API_CONTRACT.md`](docs/API_CONTRACT.md) — kontrak endpoint `/api/v1` dan bentuk respons yang sudah diimplementasikan.
- [`DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md) — tabel, kolom, constraint, dan status migrasi.
- [`UI_SPECIFICATION.md`](docs/UI_SPECIFICATION.md) — layout, komponen, rute frontend.
- [`INTEGRATION_RULES.md`](docs/INTEGRATION_RULES.md) — aturan integrasi dan kepemilikan kode.
- [`PROGRESS.md`](docs/PROGRESS.md) — status fase dan catatan handoff.

## Status

- [x] Phase 1 — Fondasi & multi-tenancy (auth staf, membership cafe, isolasi tenant, Alembic).
- [x] Phase 2 — Pemesanan QR pelanggan (sesi pelanggan, menu publik, keranjang, order + snapshot harga).
- [x] Phase 3 — POS kasir & pembayaran (antrean pesanan, order manual, adapter pembayaran + webhook idempoten, status). **Gateway yang tersedia baru mock untuk dev/test; provider asli belum dipilih.**
- [x] Phase 4 — Admin & inventaris produk jadi (CRUD produk/kategori/opsi/meja/QR/staf/pengetahuan/pengaturan, stok + riwayat pergerakan, upload gambar).
- [x] Phase 5 — AI pelanggan & laporan (adapter Groq, retrieval khusus cafe, batas laju, laporan harian/mingguan/bulanan/kustom).
- [ ] Phase 6 — Deployment produksi, gateway pembayaran asli, `GROQ_API_KEY` live, dan smoke test end-to-end masih tertunda. Tes, dokumentasi, dan contoh environment sudah lengkap.

## Teknologi

| Bagian | Stack |
|---|---|
| Frontend (`smart-cafe/frontend`) | React 19, Vite, JavaScript/JSX, Tailwind CSS, React Router, Lucide, Recharts, `qrcode.react` |
| Backend (`smart-cafe/backend`) | Python 3.12+ (diuji 3.13), FastAPI, SQLAlchemy 2, Alembic, Pydantic, PostgreSQL |
| Integrasi | Adapter `PaymentGateway` (mock dev/test), adapter `AIProvider` → Groq (OpenAI-compatible) |

## Struktur repositori

```text
.
├── README.md
├── .env.example                 # referensi variabel environment backend
├── docs/                        # salinan dokumen (sama dengan smart-cafe/docs)
└── smart-cafe/
    ├── backend/                 # FastAPI app, Alembic, tests, CLI seed
    ├── frontend/                # aplikasi React/Vite
    └── docs/                    # sumber dokumen proyek
```

## Prasyarat

- Python 3.11+ (disarankan 3.12/3.13) dan PostgreSQL 14+ (diuji 16/17).
- Node.js 20+ dan pnpm.
- Dua database PostgreSQL: `smart_cafe` (aplikasi) dan `smart_cafe_test` (tes; isinya dihapus setiap run dan namanya wajib berakhiran `_test`).

## Menjalankan di lokal

### 1. Backend

```powershell
cd smart-cafe\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

# Buat database (sesuaikan user/password PostgreSQL Anda)
createdb -U postgres smart_cafe
createdb -U postgres smart_cafe_test

Copy-Item .env.example .env
# Edit .env: isi DATABASE_URL, TEST_DATABASE_URL, JWT_SECRET (>= 32 karakter), dll.

.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload
```

- Health check: <http://localhost:8000/api/v1/health>
- Swagger UI: <http://localhost:8000/docs>
- Buat akun admin pertama lewat CLI (password diminta interaktif, minimal 10 karakter):

```powershell
.\.venv\Scripts\python.exe -m app.cli --cafe-slug suji-resto-cafe --cafe-name "Suji Resto & Cafe" --email admin@example.com --name "Ani" --role ADMIN
```

- Isi menu contoh 17 kategori / 87 produk (idempoten) dan opsional buat meja dengan token QR:

```powershell
.\.venv\Scripts\python.exe -m app.seed_menu --cafe-slug suji-resto-cafe --cafe-name "Suji Resto & Cafe"
.\.venv\Scripts\python.exe -m app.seed_menu --cafe-slug suji-resto-cafe --table-token demo-meja-1 --table-name "Meja 1"
```

Perintah kedua mencetak URL `http://localhost:5173/qr/demo-meja-1` untuk membuka sesi pelanggan di meja tersebut.

Seed ini juga menambahkan opsi default pada produk (dan mengisi opsi yang belum ada bila dijalankan ulang): minuman mendapat **Level Gula** (Normal / Less Sugar) dan **Level Es** (Normal / Less Ice; khusus minuman non-hot), makanan mendapat **Level Pedas** (Tidak Pedas / Sedang / Pedas). Dessert, Add On, dan Air Mineral tanpa opsi; permintaan manis lainnya cukup ditulis di catatan item yang tersedia untuk semua produk. Opsi bisa diubah kapan saja lewat Admin → Produk.

### 2. Frontend

```powershell
cd smart-cafe\frontend
pnpm install
pnpm dev
```

Buka <http://localhost:5173>. Vite mem-proxy `/api` dan `/uploads` ke `http://localhost:8000` (lihat `vite.config.js`). Build produksi: `pnpm build` (hasil di `dist/`).

Di mode `development` saja, bila backend tidak dapat dihubungi, menu pelanggan dan POS menampilkan menu contoh dengan lencana **"Data contoh"** (read-only; checkout tidak mengirim order). Build produksi menampilkan state error yang sebenarnya.

## Peran & rute utama

| Peran | Akses |
|---|---|
| `CUSTOMER` (anonim) | `/qr/:token` → `/menu/:slug` (menu, keranjang, checkout, catatan item, widget AI) dan `/menu/:slug/status` (status, bayar, simulasi mock, batalkan). |
| `CASHIER` | `/cashier/pos` (order manual + meja), `/cashier/orders`, `/cashier/orders/:orderId`, `/cashier/inventory`, `/cashier/reports` (laporan mingguan). |
| `ADMIN` | Semua `/admin/*`: `overview`, `orders`, `orders/:orderId`, `payments`, `products`, `categories`, `tables`, `staff`, `inventory`, `reports`, `knowledge`, `settings`. Admin juga boleh memakai `/cashier/*`. |

Login staf di `/login`; cafe aktif dipilih dari membership (header dropdown jika pengguna punya lebih dari satu cafe). `X-Cafe-Id` hanya memilih cafe aktif — otorisasi selalu diambil dari membership pengguna di server.

## Pembayaran (mode pengembangan)

- `PAYMENT_PROVIDER=mock` (satu-satunya provider). Mock gateway **ditolak** saat `ENVIRONMENT=production` → 503 `PAYMENT_NOT_CONFIGURED`.
- Alur uji: pelanggan klik **Bayar sekarang** di halaman status → aplikasi membuat payment dan mengarahkan ke `/mock-pay/:externalPaymentId` (atau tombol simulasi di halaman status) → backend memproses webhook bertanda tangan HMAC, order menjadi `CONFIRMED`, pembayaran `PAID`.
- Endpoint khusus dev: `POST /api/v1/dev/mock-payments/{external_payment_id}/settle` dengan body `{"status": "PAID" | "FAILED" | "EXPIRED"}` (404 di produksi).
- **Stok direservasi saat order dibuat** dan dikembalikan saat batal/kedaluwarsa; webhook lunas tidak mengurangi stok dua kali. Detail: `docs/API_CONTRACT.md` bagian "Stock reservation policy".

Untuk produksi, implementasikan provider asli (mis. Midtrans/Xendit sandbox) di `smart-cafe/backend/app/integrations/payments/`, daftarkan di `registry.py`, lalu set `PAYMENT_PROVIDER` dan kredensialnya.

## Asisten AI pelanggan

- Isi `GROQ_API_KEY` (opsional `GROQ_MODEL`, `GROQ_BASE_URL`) di `smart-cafe/backend/.env`. Tanpa key, `POST /public/ai/chat` mengembalikan 503 `AI_NOT_CONFIGURED` dan widget AI menampilkan pesan bahwa asisten belum dikonfigurasi.
- AI hanya memakai data aktif cafe sesi tersebut: `cafe_knowledge`, menu publik, dan profil cafe. Ia menjawab dalam Bahasa Indonesia atau Inggris, mengakui bila informasi tidak tersedia, dan tidak mengarang bahan/alergen.
- Batas default: 10 pertanyaan/menit/sesi, maksimum 500 karakter per pesan. Chat dicatat di `ai_chat_logs`.
- Admin mengelola pengetahuan di **Admin → Pengetahuan AI**, profil/jam/fasilitas/Wi-Fi di **Admin → Pengaturan** (keduanya dipakai sebagai konteks AI).

## Konfigurasi environment

Salin `smart-cafe/backend/.env.example` ke `smart-cafe/backend/.env` (lihat juga `.env.example` di root). Variabel utama: `DATABASE_URL`, `TEST_DATABASE_URL`, `JWT_SECRET`, `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS`, `ENVIRONMENT`, `CORS_ORIGINS`, `FRONTEND_BASE_URL`, `PAYMENT_PROVIDER`, `PAYMENT_MOCK_SECRET`, `PAYMENT_EXPIRY_MINUTES`, `AI_PROVIDER`, `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_BASE_URL`, `AI_TIMEOUT_SECONDS`, `AI_RATE_LIMIT_PER_MINUTE`, `AI_MAX_INPUT_CHARS`, `UPLOADS_DIR`. Jangan pernah commit file `.env`.

## Tes & build

Backend (PowerShell, dengan database tes berjalan):

```powershell
cd smart-cafe\backend
$env:TEST_DATABASE_URL='postgresql+psycopg://postgres:postgres@localhost:5432/smart_cafe_test'
$env:DATABASE_URL=$env:TEST_DATABASE_URL
$env:JWT_SECRET=('x' * 40)
.\.venv\Scripts\python.exe -m pytest -q
```

- 100 tes (Phase 1–5): auth & isolasi tenant, QR ordering, pembayaran/webhook/stok, admin/inventaris, AI/laporan. PERINGATAN: tes menghapus seluruh isi database `TEST_DATABASE_URL`.
- Migrasi: `alembic upgrade head` → `alembic downgrade 0002` → `alembic upgrade head` (terverifikasi).

Frontend:

```powershell
cd smart-cafe\frontend
pnpm build
```

Build sukses; satu-satunya peringatan adalah ukuran chunk utama > 500 kB akibat Recharts (bukan error).

## Checklist produksi yang belum selesai

1. Pilih & implementasikan gateway pembayaran asli (sandbox dulu), verifikasi webhook bertanda tangan, lalu jalankan dengan `ENVIRONMENT=production` (mock otomatis ditolak).
2. Isi `GROQ_API_KEY` dan uji AI dalam Bahasa Indonesia dan Inggris.
3. Siapkan PostgreSQL produksi, host backend Python, dan host statis frontend (Vercel atau setara) dengan proxy `/api` dan `/uploads` ke backend; isi `CORS_ORIGINS` dan `FRONTEND_BASE_URL`; simpan rahasia di environment host.
4. Gunakan penyimpanan permanen/objek untuk `UPLOADS_DIR` (default hanya disk lokal).
5. Jalankan smoke test end-to-end: QR → order → webhook bayar → kasir proses → laporan; serta siapkan backup database dan review keamanan/logging.
6. Pertimbangkan lazy-load rute admin/laporan untuk mengecilkan bundle, dan scheduler/worker untuk expiry pembayaran serta rate limit AI yang dibagi antar-proses (saat ini lazy dan in-memory).
