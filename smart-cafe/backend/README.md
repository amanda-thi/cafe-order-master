# Suji Resto & Cafe Backend

FastAPI, SQLAlchemy 2, Alembic, PostgreSQL. Needs Python 3.11+ (tested on Python 3.13) and PostgreSQL (tested on 16/17).

Covers Phase 1–5: staff auth + multi-tenancy, customer QR ordering, cashier POS + payments (mock gateway), admin CRUD + finished-product inventory, customer AI (Groq adapter) + sales reports. Phase 6 configuration/docs are included; a real payment provider, a live Groq key, and production deployment are still pending. Phase 1–2 were verified by the 2026-12-24 audit; Phase 3–5 code/tests exist but remain outside that verified scope.

> **Secrets:** the exposed `smart-cafe/backend/.env` was removed from the deliverable. Recreate it from `.env.example` only after rotating `GROQ_API_KEY`, `JWT_SECRET`, any real database password, and `PAYMENT_MOCK_SECRET`. See [`../docs/SECURITY.md`](../docs/SECURITY.md). Never commit or archive `.env`.

## Menjalankan

```bash
cd smart-cafe/backend
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

createdb -U postgres smart_cafe
createdb -U postgres smart_cafe_test

cp .env.example .env             # isi DATABASE_URL, TEST_DATABASE_URL, JWT_SECRET, dll.
alembic upgrade head
uvicorn app.main:app --reload
```

- Health check: http://localhost:8000/api/v1/health
- Dokumentasi interaktif: http://localhost:8000/docs
- File upload admin disajikan di `GET /uploads/<file>` (folder `UPLOADS_DIR`, default `uploads/`).

### Variabel environment penting

Lihat `.env.example` untuk daftar lengkap. Ringkasnya:

| Variabel | Default | Keterangan |
|---|---|---|
| `DATABASE_URL` | wajib | Koneksi PostgreSQL (`postgresql+psycopg://...`). |
| `TEST_DATABASE_URL` | — | Database terpisah untuk pytest; nama **harus** berakhiran `_test` dan isinya dihapus setiap run. |
| `JWT_SECRET` | wajib (≥32 karakter) | Rahasia penandatanganan token staf. |
| `ACCESS_TOKEN_MINUTES` / `REFRESH_TOKEN_DAYS` | `15` / `7` | Umur token akses / refresh. |
| `ENVIRONMENT` | `development` | `development` \| `test` \| `production`. Di `production`, mock gateway dan endpoint `/dev/*` ditolak. |
| `CORS_ORIGINS` | kosong | Daftar origin frontend dipisahkan koma, mis. `http://localhost:5173`. |
| `FRONTEND_BASE_URL` | `http://localhost:5173` | Dipakai membuat URL halaman pembayaran mock. |
| `PAYMENT_PROVIDER` | `mock` | Satu-satunya provider terdaftar saat ini: `mock` (hanya dev/test). |
| `PAYMENT_MOCK_SECRET` | `dev-mock-webhook-secret` | Secret HMAC-SHA256 header `x-mock-signature` untuk webhook mock. Ganti di environment bersama. |
| `PAYMENT_EXPIRY_MINUTES` | `30` | Batas waktu pembayaran; order `PENDING_PAYMENT` yang lewat batas kedaluwarsa secara lazy saat dibaca/dibayar. |
| `AI_PROVIDER` | `groq` | Adapter AI (`app/integrations/ai/`). |
| `GROQ_API_KEY` | kosong | Tanpa key ini `POST /public/ai/chat` mengembalikan 503 `AI_NOT_CONFIGURED`. |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Model Groq (harus tersedia untuk key Anda; lihat `GET https://api.groq.com/openai/v1/models`). |
| `GROQ_BASE_URL` | `https://api.groq.com/openai/v1` | Base URL API Groq (OpenAI-compatible). |
| `AI_TIMEOUT_SECONDS` | `20` | Timeout panggilan provider AI. |
| `AI_RATE_LIMIT_PER_MINUTE` | `10` | Batas pertanyaan per sesi pelanggan per menit (in-memory per proses). |
| `AI_MAX_INPUT_CHARS` | `500` | Panjang maksimum pesan pelanggan. |
| `UPLOADS_DIR` | `uploads` | Folder penyimpanan gambar upload admin (gunakan storage permanen di produksi). |

## Membuat akun staf

Tidak ada pendaftaran publik. Buat akun lewat CLI (password diminta interaktif, minimal 10 karakter):

```bash
python -m app.cli --cafe-slug suji-resto-cafe --cafe-name "Suji Resto & Cafe" --email admin@example.com --name "Ani" --role ADMIN
```

Jalankan lagi dengan `--cafe-slug` lain untuk memberi akun yang sama akses ke cafe kedua. Staf juga bisa ditambah lewat halaman Admin → Staf.

## Mengisi menu contoh

Seed 17 kategori dan 87 produk menu (aman dijalankan ulang, item yang sudah ada dilewati; produk baru diberi stok awal 100, threshold 10, dan slug). Produk lama yang stoknya masih 0 (hasil seed sebelum Phase 3) diisi ulang ke stok awal dengan movement `IN`. Seed juga menambahkan opsi default (dan mengisi opsi yang belum ada pada produk hasil seed lama):

- **Minuman** (Milk Based, Healthy Drink, Coffee Mocktail, Mix Juice & Smoothies, Matcha Series, Artisan Tea, Flavour Tea, Manual Brewing, Coffee): `Level Gula` — Normal / **Less Sugar**; dan untuk minuman non-hot `Level Es` — Normal / **Less Ice**. Minuman dengan "Hot" di namanya hanya mendapat `Level Gula`; Air Mineral tidak diberi opsi.
- **Makanan** (Main Course, Appetizer, Soup, Pasta, Pizza): `Level Pedas` — **Tidak Pedas** / **Sedang** / **Pedas** (tiga pilihan terpisah). Data seed lama dengan satu pilihan "Pedas Sedang" otomatis dipecah menjadi `Sedang` dan `Pedas` saat seed dijalankan ulang.
- Dessert Kitchen dan Add On tidak diberi opsi; tingkat kemanisan atau permintaan lain cukup ditulis di **catatan item** (kolom catatan tersedia untuk semua item, maks. 200 karakter).

Opsi hanya ditambahkan bila namanya belum ada, jadi opsi yang sudah diubah admin tidak ditimpa. Opsional: sekalian buat meja dengan token QR.

```bash
python -m app.seed_menu --cafe-slug suji-resto-cafe --cafe-name "Suji Resto & Cafe"
python -m app.seed_menu --cafe-slug suji-resto-cafe --table-token demo-meja-1 --table-name "Meja 1" --stock 100
```

Perintah kedua mencetak URL `http://localhost:5173/qr/demo-meja-1`. Harga di `app/seed_menu.py` adalah contoh — sesuaikan dengan harga asli. (Frontend juga punya menu contoh yang sama di `src/data/demoMenu.js`, dipakai otomatis saat backend tidak bisa dihubungi di mode `pnpm dev`.)

## Pembayaran (mock gateway)

- `POST /api/v1/public/orders/{order_id}/payment?token=` membuat tagihan lewat provider aktif dan mengembalikan `payment_url` (`${FRONTEND_BASE_URL}/mock-pay/{external_payment_id}`).
- Gateway menandai lunas dengan mengirim webhook `POST /api/v1/webhooks/payments/mock` bertanda tangan HMAC-SHA256 (`x-mock-signature`). Idempotensi dijaga lewat unique `(provider, external_event_id)` di `payment_webhook_events`; nominal tidak cocok → 400 `AMOUNT_MISMATCH`; payment tidak dikenal → `IGNORED`.
- Untuk pengembangan/tes, endpoint `POST /api/v1/dev/mock-payments/{external_payment_id}/settle` dengan body `{"status": "PAID" | "FAILED" | "EXPIRED"}` membuat event webhook bertanda tangan yang benar dan memprosesnya lewat pipeline yang sama. Endpoint ini **404 di produksi**. Halaman pelanggan (`/mock-pay/:externalPaymentId`) dan detail pesanan kasir/admin memakai endpoint ini untuk simulasi.
- Stock **direservasi saat order dibuat** (`SALE`) dan dikembalikan saat batal/kedaluwarsa (`RETURN`); webhook `PAID` tidak mengurangi stock lagi.
- Provider asli (Midtrans/Xendit, dll.) belum dipilih. Implementasikan antarmuka `PaymentGateway` di `app/integrations/payments/base.py`, daftarkan di `registry.py`, lalu isi kredensialnya via env. Mock gateway ditolak saat `ENVIRONMENT=production` (503 `PAYMENT_NOT_CONFIGURED`).

## Asisten AI pelanggan (Groq)

- `POST /api/v1/public/ai/chat` dengan body `{session_token | session_id, message}`.
- Konteks hanya dari data cafe sesi tersebut: `cafe_knowledge` aktif, menu publik aktif/tersedia, dan profil cafe. AI diinstruksikan menjawab dalam Bahasa Indonesia/Inggris, mengakui informasi yang tidak tersedia, dan tidak mengarang bahan/alergen.
- Pesan dan jawaban dicatat di `ai_chat_logs`; rate limit default 10/menit/sesi (in-memory); pesan > 500 karakter → 422 `MESSAGE_TOO_LONG`; tanpa `GROQ_API_KEY` → 503 `AI_NOT_CONFIGURED`; provider gagal → 503 `AI_UNAVAILABLE`.
- Tes menyuntikkan provider palsu lewat dependency `get_ai_provider_dep` pada route AI (tidak memanggil Groq sungguhan).

## Tes

```bash
pytest
```

Tes **menghapus seluruh isi** database `TEST_DATABASE_URL` (skema dibuat ulang via `alembic upgrade head`). Tes menolak jalan jika nama database tidak berakhiran `_test`. Suite saat ini mencakup Phase 1–5 (auth, multi-tenant, QR ordering, payments/webhooks/stock, admin/inventory, AI/reports) — 100 tes. Hasil audit 2026-12-24: **100 passed** (Phase 1: 58, Phase 2: 17, Phase 3–5: 25); `alembic upgrade head` pada database bersih + round-trip `downgrade 0002`/`upgrade head` sukses; `pnpm build` sukses (2.963 modul, peringatan chunk >500 kB).

Contoh di Windows PowerShell:

```powershell
$env:TEST_DATABASE_URL='postgresql+psycopg://postgres:postgres@localhost:5432/smart_cafe_test'
$env:DATABASE_URL=$env:TEST_DATABASE_URL
$env:JWT_SECRET=('x' * 40)
.\.venv\Scripts\python.exe -m pytest -q
```

## Aturan untuk endpoint baru

Endpoint staf memakai dependency role (`AdminContext` / `CashierContext` / `require_role`) dan selalu memfilter data dengan `ctx.cafe_id`. `cafe_id` dari body, query, atau path tidak pernah dipakai sebagai otorisasi. Bungkus respons dengan `Envelope` dan gunakan `AppError(status, code, message)` untuk error. Lihat `app/api/v1/admin.py` dan `app/api/deps.py` untuk contoh.
