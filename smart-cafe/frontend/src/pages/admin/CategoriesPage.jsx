import { Pencil, Plus, Tags } from 'lucide-react';
import { useState } from 'react';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import ConfirmDialog from '../../components/ui/ConfirmDialog.jsx';
import Dialog from '../../components/ui/Dialog.jsx';
import { Input, Textarea } from '../../components/ui/Field.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { EmptyState, ErrorState, Loading } from '../../components/ui/States.jsx';
import Table from '../../components/ui/Table.jsx';
import { errorMessage, useApi } from '../../hooks/useApi.js';
import { apiRequest } from '../../services/apiClient.js';

const emptyForm = { name: '', description: '', image_url: '', sort_order: '0', is_active: true };

export default function CategoriesPage() {
  const { data: categories, status, error, reload } = useApi('/admin/categories');
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(emptyForm);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState(null);
  const [pending, setPending] = useState(null);
  const [pendingBusy, setPendingBusy] = useState(false);
  const [pendingError, setPendingError] = useState(null);

  const setField = (field, value) => setForm((prev) => ({ ...prev, [field]: value }));

  const openCreate = () => {
    setEditing(null);
    setForm(emptyForm);
    setFormError(null);
    setFormOpen(true);
  };

  const openEdit = (category) => {
    setEditing(category);
    setForm({
      name: category.name,
      description: category.description || '',
      image_url: category.image_url || '',
      sort_order: String(category.sort_order ?? 0),
      is_active: Boolean(category.is_active),
    });
    setFormError(null);
    setFormOpen(true);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!form.name.trim()) {
      setFormError('Nama kategori wajib diisi.');
      return;
    }
    const payload = {
      name: form.name.trim(),
      description: form.description.trim() || null,
      image_url: form.image_url.trim() || null,
      sort_order: Number(form.sort_order) || 0,
      is_active: form.is_active,
    };
    setSaving(true);
    setFormError(null);
    try {
      if (editing) {
        await apiRequest(`/admin/categories/${editing.id}`, { method: 'PATCH', body: JSON.stringify(payload) });
      } else {
        await apiRequest('/admin/categories', { method: 'POST', body: JSON.stringify(payload) });
      }
      setFormOpen(false);
      await reload({ silent: true });
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleToggle = async () => {
    if (!pending) return;
    setPendingBusy(true);
    setPendingError(null);
    try {
      const { category, nextActive } = pending;
      if (nextActive) {
        await apiRequest(`/admin/categories/${category.id}`, {
          method: 'PATCH',
          body: JSON.stringify({ is_active: true }),
        });
      } else {
        await apiRequest(`/admin/categories/${category.id}`, { method: 'DELETE' });
      }
      setPending(null);
      await reload({ silent: true });
    } catch (err) {
      setPendingError(errorMessage(err));
    } finally {
      setPendingBusy(false);
    }
  };

  const rows = (categories || []).map((category) => ({
    id: category.id,
    name: (
      <div>
        <p className="font-semibold">{category.name}</p>
        {category.description && <p className="text-xs text-muted">{category.description}</p>}
      </div>
    ),
    order: <span className="font-semibold">{category.sort_order}</span>,
    status: (
      <Badge tone={category.is_active ? 'success' : 'neutral'}>
        {category.is_active ? 'Aktif' : 'Nonaktif'}
      </Badge>
    ),
    action: (
      <div className="flex flex-wrap gap-1.5">
        <Button variant="secondary" className="min-h-9 px-3" onClick={() => openEdit(category)}>
          <Pencil className="size-4" aria-hidden="true" /> Edit
        </Button>
        <Button
          variant="ghost"
          className={`min-h-9 px-3 ${category.is_active ? 'text-red-700' : ''}`}
          onClick={() => {
            setPendingError(null);
            setPending({ category, nextActive: !category.is_active });
          }}
        >
          {category.is_active ? 'Nonaktifkan' : 'Aktifkan'}
        </Button>
      </div>
    ),
  }));

  return (
    <>
      <PageHeader
        title="Kategori"
        description="Kelompokkan menu dan atur urutan tampilnya di halaman pelanggan."
        actions={
          <Button onClick={openCreate}>
            <Plus className="size-4" aria-hidden="true" /> Tambah kategori
          </Button>
        }
      />

      <Card className="p-4">
        {status === 'loading' && !categories ? (
          <Loading label="Memuat kategori…" />
        ) : status === 'error' ? (
          <ErrorState title="Kategori tidak dapat dimuat" description={errorMessage(error)} onRetry={() => reload()} />
        ) : (
          <Table
            caption="Daftar kategori"
            columns={[
              { key: 'name', label: 'Nama' },
              { key: 'order', label: 'Urutan' },
              { key: 'status', label: 'Status' },
              { key: 'action', label: 'Aksi' },
            ]}
            rows={rows}
            empty={
              <EmptyState
                icon={Tags}
                title="Belum ada kategori"
                description="Tambahkan kategori seperti Makanan, Minuman, atau Dessert."
              />
            }
          />
        )}
      </Card>

      <Dialog open={formOpen} onClose={saving ? () => {} : () => setFormOpen(false)} title={editing ? 'Edit kategori' : 'Tambah kategori'}>
        <form className="space-y-4" onSubmit={handleSubmit}>
          <Input
            label="Nama kategori"
            value={form.name}
            onChange={(e) => setField('name', e.target.value)}
            maxLength={120}
            required
          />
          <Textarea
            label="Deskripsi (opsional)"
            value={form.description}
            onChange={(e) => setField('description', e.target.value)}
            maxLength={500}
          />
          <Input
            label="URL gambar (opsional)"
            value={form.image_url}
            onChange={(e) => setField('image_url', e.target.value)}
            maxLength={2048}
            placeholder="https://…"
          />
          <div className="grid grid-cols-2 items-end gap-3">
            <Input
              label="Urutan tampil"
              type="number"
              step={1}
              value={form.sort_order}
              onChange={(e) => setField('sort_order', e.target.value)}
            />
            <label className="flex min-h-11 items-center gap-2 text-sm font-semibold">
              <input
                type="checkbox"
                checked={form.is_active}
                onChange={(e) => setField('is_active', e.target.checked)}
                className="size-4 accent-[var(--color-forest)]"
              />
              Kategori aktif
            </label>
          </div>
          {formError && (
            <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              {formError}
            </p>
          )}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setFormOpen(false)} disabled={saving}>
              Batal
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? 'Menyimpan…' : editing ? 'Simpan perubahan' : 'Tambah kategori'}
            </Button>
          </div>
        </form>
      </Dialog>

      <ConfirmDialog
        open={Boolean(pending)}
        title={pending?.nextActive ? 'Aktifkan kategori?' : 'Nonaktifkan kategori?'}
        description={
          pending?.nextActive
            ? `Kategori "${pending?.category.name}" akan tampil kembali di menu pelanggan.`
            : `Kategori "${pending?.category.name}" akan disembunyikan dari menu pelanggan. Produk di dalamnya tidak dihapus dan tetap tersimpan.`
        }
        confirmLabel={pending?.nextActive ? 'Ya, aktifkan' : 'Ya, nonaktifkan'}
        tone={pending?.nextActive ? 'primary' : 'danger'}
        loading={pendingBusy}
        error={pendingError}
        onClose={() => {
          setPending(null);
          setPendingError(null);
        }}
        onConfirm={handleToggle}
      />
    </>
  );
}
