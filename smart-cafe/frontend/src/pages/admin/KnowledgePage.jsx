import { BookOpen, Pencil, Plus, Trash2 } from 'lucide-react';
import { useState } from 'react';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import ConfirmDialog from '../../components/ui/ConfirmDialog.jsx';
import Dialog from '../../components/ui/Dialog.jsx';
import { Input, Select, Textarea } from '../../components/ui/Field.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { EmptyState, ErrorState, Loading } from '../../components/ui/States.jsx';
import Table from '../../components/ui/Table.jsx';
import { errorMessage, useApi } from '../../hooks/useApi.js';
import { apiRequest } from '../../services/apiClient.js';
import { formatDateTime } from '../../utils/formatDate.js';

const KNOWLEDGE_TYPES = [
  { value: 'GENERAL', label: 'Umum — profil & info cafe' },
  { value: 'FACILITY', label: 'Fasilitas — parkir, Wi-Fi, ruang' },
  { value: 'FAQ', label: 'FAQ — pertanyaan yang sering diajukan' },
  { value: 'ALLERGEN', label: 'Alergen & bahan' },
  { value: 'PROMO', label: 'Promo & diskon' },
  { value: 'POLICY', label: 'Kebijakan — reservasi, pembayaran' },
];

const emptyForm = { title: '', knowledge_type: 'GENERAL', content: '', is_active: true };

export default function KnowledgePage() {
  const { data: items, status, error, reload } = useApi('/admin/knowledge');
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(emptyForm);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState(null);
  const [pending, setPending] = useState(null); // { item, nextActive }
  const [pendingBusy, setPendingBusy] = useState(false);
  const [pendingError, setPendingError] = useState(null);

  const setField = (field, value) => setForm((prev) => ({ ...prev, [field]: value }));

  const openCreate = () => {
    setEditing(null);
    setForm(emptyForm);
    setFormError(null);
    setFormOpen(true);
  };

  const openEdit = (item) => {
    setEditing(item);
    setForm({
      title: item.title,
      knowledge_type: item.knowledge_type || 'GENERAL',
      content: item.content,
      is_active: item.is_active,
    });
    setFormError(null);
    setFormOpen(true);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!form.title.trim()) {
      setFormError('Judul wajib diisi.');
      return;
    }
    if (!form.content.trim()) {
      setFormError('Isi pengetahuan wajib diisi.');
      return;
    }
    const payload = {
      title: form.title.trim(),
      knowledge_type: form.knowledge_type.trim().toUpperCase(),
      content: form.content.trim(),
      is_active: form.is_active,
    };
    setSaving(true);
    setFormError(null);
    try {
      if (editing) {
        await apiRequest(`/admin/knowledge/${editing.id}`, { method: 'PATCH', body: JSON.stringify(payload) });
      } else {
        await apiRequest('/admin/knowledge', { method: 'POST', body: JSON.stringify(payload) });
      }
      setFormOpen(false);
      await reload({ silent: true });
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!pending) return;
    setPendingBusy(true);
    setPendingError(null);
    try {
      if (pending.nextActive) {
        await apiRequest(`/admin/knowledge/${pending.item.id}`, {
          method: 'PATCH',
          body: JSON.stringify({ is_active: true }),
        });
      } else {
        await apiRequest(`/admin/knowledge/${pending.item.id}`, { method: 'DELETE' });
      }
      setPending(null);
      await reload({ silent: true });
    } catch (err) {
      setPendingError(errorMessage(err));
    } finally {
      setPendingBusy(false);
    }
  };

  const typeLabel = (value) => KNOWLEDGE_TYPES.find((type) => type.value === value)?.label || value;

  const rows = (items || []).map((item) => ({
    id: item.id,
    title: <span className="font-semibold">{item.title}</span>,
    type: (
      <Badge tone="info" title={typeLabel(item.knowledge_type)}>
        {item.knowledge_type}
      </Badge>
    ),
    content: (
      <p className="line-clamp-2 max-w-md text-sm text-muted" title={item.content}>
        {item.content}
      </p>
    ),
    active: <Badge tone={item.is_active ? 'success' : 'neutral'}>{item.is_active ? 'Aktif' : 'Nonaktif'}</Badge>,
    updated: <span className="text-xs whitespace-nowrap text-muted">{formatDateTime(item.updated_at)}</span>,
    action: (
      <div className="flex flex-wrap gap-1.5">
        <Button variant="secondary" className="min-h-9 px-3" onClick={() => openEdit(item)}>
          <Pencil className="size-4" aria-hidden="true" /> Edit
        </Button>
        <Button
          variant="ghost"
          className={`min-h-9 px-3 ${item.is_active ? 'text-red-700' : ''}`}
          onClick={() => {
            setPendingError(null);
            setPending({ item, nextActive: !item.is_active });
          }}
        >
          {item.is_active ? (
            <>
              <Trash2 className="size-4" aria-hidden="true" /> Nonaktifkan
            </>
          ) : (
            'Aktifkan'
          )}
        </Button>
      </div>
    ),
  }));

  const hasCurrentType = !form.knowledge_type || KNOWLEDGE_TYPES.some((t) => t.value === form.knowledge_type);

  return (
    <>
      <PageHeader
        title="Pengetahuan AI"
        description="Sumber informasi tepercaya untuk asisten AI pelanggan."
        actions={
          <Button onClick={openCreate}>
            <Plus className="size-4" aria-hidden="true" /> Tambah pengetahuan
          </Button>
        }
      />

      <p className="mb-4 rounded-xl border border-line bg-primary-soft/50 p-3 text-sm">
        Asisten AI hanya memakai data <strong>aktif</strong> dari cafe ini: menu (nama, harga, deskripsi), profil cafe,
        dan artikel aktif di bawah. AI tidak akan mengarang bahan atau alergen — tulis info alergen secara eksplisit di
        sini bila ingin dijawab.
      </p>

      <Card className="p-4">
        {status === 'loading' && !items ? (
          <Loading label="Memuat pengetahuan…" />
        ) : status === 'error' ? (
          <ErrorState title="Pengetahuan tidak dapat dimuat" description={errorMessage(error)} onRetry={() => reload()} />
        ) : (
          <Table
            caption="Daftar pengetahuan AI"
            columns={[
              { key: 'title', label: 'Judul' },
              { key: 'type', label: 'Jenis' },
              { key: 'content', label: 'Isi' },
              { key: 'active', label: 'Status' },
              { key: 'updated', label: 'Diperbarui' },
              { key: 'action', label: 'Aksi' },
            ]}
            rows={rows}
            empty={
              <EmptyState
                icon={BookOpen}
                title="Belum ada pengetahuan"
                description="Tambahkan info seperti jam buka, fasilitas, Wi-Fi, atau kebijakan alergen agar dapat dijawab asisten AI."
              />
            }
          />
        )}
      </Card>

      <Dialog
        open={formOpen}
        onClose={saving ? () => {} : () => setFormOpen(false)}
        title={editing ? 'Edit pengetahuan' : 'Tambah pengetahuan'}
        placement="wide"
      >
        <form className="space-y-4" onSubmit={handleSubmit}>
          <div className="grid gap-4 sm:grid-cols-[1.4fr_1fr]">
            <Input
              label="Judul"
              value={form.title}
              onChange={(e) => setField('title', e.target.value)}
              maxLength={200}
              placeholder="Contoh: Jam operasional & fasilitas"
              required
            />
            <Select
              label="Jenis pengetahuan"
              value={form.knowledge_type}
              onChange={(e) => setField('knowledge_type', e.target.value)}
            >
              {!hasCurrentType && <option value={form.knowledge_type}>{form.knowledge_type}</option>}
              {KNOWLEDGE_TYPES.map((type) => (
                <option key={type.value} value={type.value}>
                  {type.label}
                </option>
              ))}
            </Select>
          </div>
          <Textarea
            label="Isi pengetahuan"
            value={form.content}
            onChange={(e) => setField('content', e.target.value)}
            maxLength={5000}
            rows={8}
            placeholder="Tulis fakta singkat dan jelas. Contoh: Cafe buka setiap hari pukul 08.00–22.00. Tersedia Wi-Fi gratis dengan sandi di kasir."
            required
          />
          <label className="flex items-center gap-2 text-sm font-semibold">
            <input
              type="checkbox"
              checked={form.is_active}
              onChange={(e) => setField('is_active', e.target.checked)}
              className="size-4 accent-[var(--color-forest)]"
            />
            Aktif — dapat dipakai asisten AI
          </label>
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
              {saving ? 'Menyimpan…' : editing ? 'Simpan perubahan' : 'Tambah pengetahuan'}
            </Button>
          </div>
        </form>
      </Dialog>

      <ConfirmDialog
        open={Boolean(pending)}
        title={pending?.nextActive ? 'Aktifkan pengetahuan?' : 'Nonaktifkan pengetahuan?'}
        description={
          pending?.nextActive
            ? `"${pending?.item.title}" akan kembali dipakai asisten AI.`
            : `"${pending?.item.title}" tidak akan dipakai asisten AI sampai diaktifkan kembali.`
        }
        confirmLabel={pending?.nextActive ? 'Ya, aktifkan' : 'Ya, nonaktifkan'}
        tone={pending?.nextActive ? 'primary' : 'danger'}
        loading={pendingBusy}
        error={pendingError}
        onClose={() => {
          setPending(null);
          setPendingError(null);
        }}
        onConfirm={handleDelete}
      />
    </>
  );
}
