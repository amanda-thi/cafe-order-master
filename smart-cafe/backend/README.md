# Smart Cafe Backend (Phase 1)

FastAPI, SQLAlchemy 2, Alembic, PostgreSQL. Butuh Python 3.11+ dan PostgreSQL (diuji pada Python 3.13 dan PostgreSQL 16).

## Menjalankan

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

createdb -U postgres smart_cafe
createdb -U postgres smart_cafe_test

cp .env.example .env             # isi DATABASE_URL, TEST_DATABASE_URL, JWT_SECRET
alembic upgrade head
uvicorn app.main:app --reload
```

- Health check: http://localhost:8000/api/v1/health
- Dokumentasi interaktif: http://localhost:8000/docs

## Membuat akun staf

Tidak ada pendaftaran publik. Buat akun lewat CLI (password diminta interaktif, minimal 10 karakter):

```bash
python -m app.cli --cafe-slug kopi-a --cafe-name "Kopi A" --email admin@example.com --name "Ani" --role ADMIN
```

Jalankan lagi dengan `--cafe-slug` lain untuk memberi akun yang sama akses ke cafe kedua.

## Tes

```bash
pytest
```

Tes **menghapus seluruh isi** database `TEST_DATABASE_URL`. Tes menolak jalan jika nama database tidak berakhiran `_test`.

## Aturan untuk endpoint baru

Endpoint staf memakai `require_role` dan selalu memfilter data dengan `ctx.cafe_id`:

```python
from app.api.deps import TenantContext, require_role
from app.models import Role

@router.get("/admin/example")
def example(db: DbSession, ctx: TenantContext = Depends(require_role(Role.ADMIN))):
    return db.scalars(select(Model).where(Model.cafe_id == ctx.cafe_id)).all()
```

`cafe_id` dari body, query, atau path tidak pernah dipakai sebagai otorisasi. Bungkus respons dengan `Envelope` (lihat `app/api/v1/auth.py`).
