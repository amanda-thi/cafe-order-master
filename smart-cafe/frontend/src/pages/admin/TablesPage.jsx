import { Armchair, Copy, ExternalLink, Pencil, Plus, QrCode, RefreshCw } from 'lucide-react';
import { QRCodeSVG } from 'qrcode.react';
import { useState } from 'react';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import ConfirmDialog from '../../components/ui/ConfirmDialog.jsx';
import Dialog from '../../components/ui/Dialog.jsx';
import { Input } from '../../components/ui/Field.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { EmptyState, ErrorState, Loading } from '../../components/ui/States.jsx';
import Table from '../../components/ui/Table.jsx';
import { errorMessage, useApi } from '../../hooks/useApi.js';
import { apiRequest } from '../../services/apiClient.js';

const qrUrlFor = (token) => `${window.location.origin}/qr/${token}`;

export default function TablesPage() {
  const { data: tables, status, error, reload } = useApi('/admin/tables');
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({ table_name: '', capacity: '', is_active: true });
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState(null);
  const [qrTable, setQrTable] = useState(null);
  const [copied, setCopied] = useState(false);
  const [pending, setPending] = useState(null); // { table, kind: 'rotate' | 'toggle' }
  const [pendingBusy, setPendingBusy] = useState(false);
  const [pendingError, setPendingError] = useState(null);

  const openCreate = () => {
    setEditing(null);
    setForm({ table_name: '', capacity: '', is_active: true });
    setFormError(null);
    setFormOpen(true);
  };

  const openEdit = (table) => {
    setEditing(table);
    setForm({ table_name: table.table_name, capacity: table.capacity ? String(table.capacity) : '', is_active: table.is_active });
    setFormError(null);
    setFormOpen(true);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!form.table_name.trim()) {
      setFormError('Nama atau nomor meja wajib diisi.');
      return;
    }
    const capacity = form.capacity === '' ? null : Number(form.capacity);
    if (capacity !== null && (!Number.isInteger(capacity) || capacity < 1)) {
      setFormError('Kapasitas harus berupa bilangan bulat 1 atau lebih.');
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      const payload = { table_name: form.table_name.trim(), capacity, is_active: form.is_active };
      if (editing) {
        await apiRequest(`/admin/tables/${editing.id}`, { method: 'PATCH', body: JSON.stringify(payload) });
      } else {
        await apiRequest('/admin/tables', { method: 'POST', body: JSON.stringify(payload) });
      }
      setFormOpen(false);
      await reload({ silent: true });
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const copyLink = async (table) => {
    try {
      await navigator.clipboard.writeText(qrUrlFor(table.qr_token));
      setCopied(table.id);
      setTimeout(() => setCopied((current) => (current === table.id ? null : current)), 2000);
    } catch {
      setCopied(null);
    }
  };

  const handlePending = async () => {
    if (!pending) return;
    setPendingBusy(true);
    setPendingError(null);
    try {
      const { table, kind } = pending;
      if (kind === 'rotate') {
        const updated = await apiRequest(`/admin/tables/${table.id}`, {
          method: 'PATCH',
          body: JSON.stringify({ regenerate_qr: true }),
        });
        if (qrTable?.id === table.id) setQrTable(updated);
      } else {
        if (table.is_active) {
          await apiRequest(`/admin/tables/${table.id}`, { method: 'DELETE' });
        } else {
          await apiRequest(`/admin/tables/${table.id}`, {
            method: 'PATCH',
            body: JSON.stringify({ is_active: true }),
          });
        }
      }
      setPending(null);
      await reload({ silent: true });
    } catch (err) {
      setPendingError(errorMessage(err));
    } finally {
      setPendingBusy(false);
    }
  };

  const rows = (tables || []).map((table) => ({
    id: table.id,
    name: (
      <div>
        <p className="font-semibold">{table.table_name}</p>
        <p className="text-xs text-muted">{table.capacity ? `Kapasitas ${table.capacity} orang` : 'Tanpa kapasitas'}</p>
      </div>
    ),
    status: <Badge tone={table.is_active ? 'success' : 'neutral'}>{table.is_active ? 'Aktif' : 'Nonaktif'}</Badge>,
    link: (
      <div className="flex items-center gap-2">
        <code className="max-w-[16rem] truncate rounded-lg bg-canvas px-2 py-1 text-xs">{qrUrlFor(table.qr_token)}</code>
        <button
          type="button"
          onClick={() => copyLink(table)}
          aria-label={`Salin tautan QR ${table.table_name}`}
          className="grid size-9 place-items-center rounded-lg border border-line text-muted hover:bg-canvas hover:text-primary"
        >
          <Copy className="size-4" aria-hidden="true" />
        </button>
        {copied === table.id && <span className="text-xs font-semibold text-emerald-700">Tersalin</span>}
      </div>
    ),
    action: (
      <div className="flex flex-wrap gap-1.5">
        <Button variant="secondary" className="min-h-9 px-3" onClick={() => setQrTable(table)}>
          <QrCode className="size-4" aria-hidden="true" /> QR
        </Button>
        <Button variant="secondary" className="min-h-9 px-3" onClick={() => openEdit(table)}>
          <Pencil className="size-4" aria-hidden="true" /> Edit
        </Button>
        {table.is_active && (
          <Button
            variant="ghost"
            className="min-h-9 px-3"
            onClick={() => {
              setPendingError(null);
              setPending({ table, kind: 'rotate' });
            }}
            title="Buat token QR baru; QR lama tidak berlaku"
          >
            <RefreshCw className="size-4" aria-hidden="true" /> Putar QR
          </Button>
        )}
        <Button
          variant="ghost"
          className={`min-h-9 px-3 ${table.is_active ? 'text-red-700' : ''}`}
          onClick={() => {
            setPendingError(null);
            setPending({ table, kind: 'toggle' });
          }}
        >
          {table.is_active ? 'Nonaktifkan' : 'Aktifkan'}
        </Button>
      </div>
    ),
  }));

  return (
    <>
      <PageHeader
        title="Meja & QR"
        description="Setiap meja punya tautan QR unik yang membuka menu dan sesi pesanan untuk meja tersebut."
        actions={
          <Button onClick={openCreate}>
            <Plus className="size-4" aria-hidden="true" /> Tambah meja
          </Button>
        }
      />

      <Card className="p-4">
        {status === 'loading' && !tables ? (
          <Loading label="Memuat meja…" />
        ) : status === 'error' ? (
          <ErrorState title="Meja tidak dapat dimuat" description={errorMessage(error)} onRetry={() => reload()} />
        ) : (
          <Table
            caption="Daftar meja"
            columns={[
              { key: 'name', label: 'Meja' },
              { key: 'status', label: 'Status' },
              { key: 'link', label: 'Tautan QR' },
              { key: 'action', label: 'Aksi' },
            ]}
            rows={rows}
            empty={
              <EmptyState
                icon={Armchair}
                title="Belum ada meja"
                description="Tambahkan meja lalu cetak atau bagikan QR-nya ke pelanggan."
              />
            }
          />
        )}
      </Card>

      <Dialog open={formOpen} onClose={saving ? () => {} : () => setFormOpen(false)} title={editing ? 'Edit meja' : 'Tambah meja'}>
        <form className="space-y-4" onSubmit={handleSubmit}>
          <Input
            label="Nama / nomor meja"
            value={form.table_name}
            onChange={(e) => setForm((prev) => ({ ...prev, table_name: e.target.value }))}
            maxLength={60}
            placeholder="Contoh: Meja 5 atau VIP 1"
            required
          />
          <Input
            label="Kapasitas orang (opsional)"
            type="number"
            min={1}
            step={1}
            value={form.capacity}
            onChange={(e) => setForm((prev) => ({ ...prev, capacity: e.target.value }))}
          />
          <label className="flex items-center gap-2 text-sm font-semibold">
            <input
              type="checkbox"
              checked={form.is_active}
              onChange={(e) => setForm((prev) => ({ ...prev, is_active: e.target.checked }))}
              className="size-4 accent-[var(--color-forest)]"
            />
            Meja aktif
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
              {saving ? 'Menyimpan…' : editing ? 'Simpan perubahan' : 'Tambah meja'}
            </Button>
          </div>
        </form>
      </Dialog>

      <Dialog open={Boolean(qrTable)} onClose={() => setQrTable(null)} title={qrTable ? `QR ${qrTable.table_name}` : 'QR'}>
        {qrTable && (
          <div className="space-y-4 text-center">
            <div className="mx-auto inline-flex rounded-2xl border border-line bg-surface p-4">
              <QRCodeSVG value={qrUrlFor(qrTable.qr_token)} size={208} bgColor="#fffdf7" fgColor="#2b4523" level="M" />
            </div>
            <p className="break-all rounded-xl bg-canvas p-3 text-xs">{qrUrlFor(qrTable.qr_token)}</p>
            <p className="text-sm text-muted">
              Pelanggan memindai QR ini untuk membuka menu meja {qrTable.table_name}. Jika QR tersebar, gunakan
              &ldquo;Putar QR&rdquo; agar kode lama tidak berlaku.
            </p>
            <div className="flex flex-wrap justify-center gap-2">
              <Button variant="secondary" onClick={() => copyLink(qrTable)}>
                <Copy className="size-4" aria-hidden="true" /> {copied === qrTable.id ? 'Tersalin' : 'Salin tautan'}
              </Button>
              <a
                href={qrUrlFor(qrTable.qr_token)}
                target="_blank"
                rel="noreferrer"
                className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-primary px-4 text-sm font-semibold text-white hover:bg-primary-strong"
              >
                <ExternalLink className="size-4" aria-hidden="true" /> Buka halaman QR
              </a>
            </div>
          </div>
        )}
      </Dialog>

      <ConfirmDialog
        open={Boolean(pending)}
        title={
          pending?.kind === 'rotate'
            ? 'Putar token QR meja?'
            : pending?.table?.is_active
              ? 'Nonaktifkan meja?'
              : 'Aktifkan meja?'
        }
        description={
          pending?.kind === 'rotate'
            ? `QR lama untuk ${pending?.table.table_name} akan langsung tidak berlaku. Cetak ulang QR baru setelahnya.`
            : pending?.table?.is_active
              ? `QR ${pending?.table.table_name} tidak dapat dipakai lagi sampai meja diaktifkan kembali. Riwayat pesanan tetap tersimpan.`
              : `QR ${pending?.table.table_name} akan aktif kembali.`
        }
        confirmLabel={
          pending?.kind === 'rotate'
            ? 'Ya, putar QR'
            : pending?.table?.is_active
              ? 'Ya, nonaktifkan'
              : 'Ya, aktifkan'
        }
        tone={pending?.kind === 'toggle' && !pending?.table?.is_active ? 'primary' : 'danger'}
        loading={pendingBusy}
        error={pendingError}
        onClose={() => {
          setPending(null);
          setPendingError(null);
        }}
        onConfirm={handlePending}
      />
    </>
  );
}
