import { Pencil, Plus, UserPlus, Users } from 'lucide-react';
import { useState } from 'react';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import ConfirmDialog from '../../components/ui/ConfirmDialog.jsx';
import Dialog from '../../components/ui/Dialog.jsx';
import { Input, Select } from '../../components/ui/Field.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { EmptyState, ErrorState, Loading } from '../../components/ui/States.jsx';
import Table from '../../components/ui/Table.jsx';
import { useApi } from '../../hooks/useApi.js';
import { errorMessage } from '../../hooks/useApi.js';
import { useSession } from '../../hooks/useSession.jsx';
import { apiRequest } from '../../services/apiClient.js';

const ROLE_LABEL = { ADMIN: 'Admin', CASHIER: 'Kasir' };

export default function StaffPage() {
  const { session } = useSession();
  const { data: staff, status, error, reload } = useApi('/admin/staff');
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({ email: '', name: '', password: '', role: 'CASHIER', is_active: true });
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState(null);
  const [pending, setPending] = useState(null);
  const [pendingBusy, setPendingBusy] = useState(false);
  const [pendingError, setPendingError] = useState(null);

  const myUserId = session?.user?.id;

  const openCreate = () => {
    setEditing(null);
    setForm({ email: '', name: '', password: '', role: 'CASHIER', is_active: true });
    setFormError(null);
    setFormOpen(true);
  };

  const openEdit = (member) => {
    setEditing(member);
    setForm({
      email: member.email,
      name: member.name,
      password: '',
      role: member.role,
      is_active: member.is_active,
    });
    setFormError(null);
    setFormOpen(true);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setFormError(null);
    try {
      if (editing) {
        await apiRequest(`/admin/staff/${editing.id}`, {
          method: 'PATCH',
          body: JSON.stringify({ role: form.role, is_active: form.is_active }),
        });
      } else {
        const payload = { email: form.email.trim(), role: form.role };
        if (form.name.trim()) payload.name = form.name.trim();
        if (form.password) payload.password = form.password;
        await apiRequest('/admin/staff', { method: 'POST', body: JSON.stringify(payload) });
      }
      setFormOpen(false);
      await reload({ silent: true });
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handlePending = async () => {
    if (!pending) return;
    setPendingBusy(true);
    setPendingError(null);
    try {
      const { member, nextActive } = pending;
      if (nextActive) {
        await apiRequest(`/admin/staff/${member.id}`, {
          method: 'PATCH',
          body: JSON.stringify({ is_active: true }),
        });
      } else {
        await apiRequest(`/admin/staff/${member.id}`, { method: 'DELETE' });
      }
      setPending(null);
      await reload({ silent: true });
    } catch (err) {
      setPendingError(errorMessage(err));
    } finally {
      setPendingBusy(false);
    }
  };

  const rows = (staff || []).map((member) => {
    const isSelf = member.user_id === myUserId;
    const active = member.is_active && member.user_is_active;
    return {
      id: member.id,
      name: (
        <div className="flex items-center gap-2">
          <span className="font-semibold">{member.name}</span>
          {isSelf && <Badge tone="info">Anda</Badge>}
        </div>
      ),
      email: <span className="text-sm">{member.email}</span>,
      role: <Badge tone={member.role === 'ADMIN' ? 'info' : 'neutral'}>{ROLE_LABEL[member.role] || member.role}</Badge>,
      status: <Badge tone={active ? 'success' : 'neutral'}>{active ? 'Aktif' : 'Nonaktif'}</Badge>,
      action: isSelf ? (
        <span className="text-xs text-muted">Tidak dapat diubah sendiri</span>
      ) : (
        <div className="flex flex-wrap gap-1.5">
          <Button variant="secondary" className="min-h-9 px-3" onClick={() => openEdit(member)}>
            <Pencil className="size-4" aria-hidden="true" /> Edit
          </Button>
          <Button
            variant="ghost"
            className={`min-h-9 px-3 ${active ? 'text-red-700' : ''}`}
            onClick={() => {
              setPendingError(null);
              setPending({ member, nextActive: !member.is_active });
            }}
          >
            {member.is_active ? 'Nonaktifkan' : 'Aktifkan'}
          </Button>
        </div>
      ),
    };
  });

  return (
    <>
      <PageHeader
        title="Staf"
        description="Kelola akun admin dan kasir yang dapat mengakses cafe ini."
        actions={
          <Button onClick={openCreate}>
            <UserPlus className="size-4" aria-hidden="true" /> Tambah staf
          </Button>
        }
      />

      <Card className="p-4">
        {status === 'loading' && !staff ? (
          <Loading label="Memuat staf…" />
        ) : status === 'error' ? (
          <ErrorState title="Staf tidak dapat dimuat" description={errorMessage(error)} onRetry={() => reload()} />
        ) : (
          <Table
            caption="Daftar staf"
            columns={[
              { key: 'name', label: 'Nama' },
              { key: 'email', label: 'Email' },
              { key: 'role', label: 'Peran' },
              { key: 'status', label: 'Status' },
              { key: 'action', label: 'Aksi' },
            ]}
            rows={rows}
            empty={
              <EmptyState
                icon={Users}
                title="Belum ada staf"
                description="Tambahkan kasir atau admin untuk membantu operasional cafe."
              />
            }
          />
        )}
      </Card>

      <Dialog open={formOpen} onClose={saving ? () => {} : () => setFormOpen(false)} title={editing ? 'Edit staf' : 'Tambah staf'}>
        <form className="space-y-4" onSubmit={handleSubmit}>
          {editing ? (
            <div className="rounded-xl bg-canvas p-3 text-sm">
              <p className="font-bold">{editing.name}</p>
              <p className="text-muted">{editing.email}</p>
            </div>
          ) : (
            <>
              <Input
                label="Email"
                type="email"
                value={form.email}
                onChange={(e) => setForm((prev) => ({ ...prev, email: e.target.value }))}
                maxLength={254}
                required
              />
              <Input
                label="Nama lengkap"
                value={form.name}
                onChange={(e) => setForm((prev) => ({ ...prev, name: e.target.value }))}
                maxLength={120}
                placeholder="Wajib untuk akun baru"
              />
              <Input
                label="Kata sandi (wajib untuk akun baru)"
                type="password"
                autoComplete="new-password"
                value={form.password}
                onChange={(e) => setForm((prev) => ({ ...prev, password: e.target.value }))}
                maxLength={128}
                placeholder="Minimal 8 karakter"
              />
              <p className="-mt-2 text-xs text-muted">
                Jika email sudah terdaftar di Suji Resto &amp; Cafe, akun tersebut langsung ditambahkan ke cafe ini tanpa perlu
                kata sandi baru.
              </p>
            </>
          )}
          <Select
            label="Peran"
            value={form.role}
            onChange={(e) => setForm((prev) => ({ ...prev, role: e.target.value }))}
          >
            <option value="CASHIER">Kasir — POS, pesanan, stok, laporan mingguan</option>
            <option value="ADMIN">Admin — akses penuh termasuk pengaturan cafe</option>
          </Select>
          {editing && (
            <label className="flex items-center gap-2 text-sm font-semibold">
              <input
                type="checkbox"
                checked={form.is_active}
                onChange={(e) => setForm((prev) => ({ ...prev, is_active: e.target.checked }))}
                className="size-4 accent-[var(--color-forest)]"
              />
              Akun aktif di cafe ini
            </label>
          )}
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
              {saving ? 'Menyimpan…' : editing ? 'Simpan perubahan' : 'Tambah staf'}
            </Button>
          </div>
        </form>
      </Dialog>

      <ConfirmDialog
        open={Boolean(pending)}
        title={pending?.nextActive ? 'Aktifkan staf?' : 'Nonaktifkan staf?'}
        description={
          pending?.nextActive
            ? `${pending?.member.name} akan dapat mengakses cafe ini kembali.`
            : `${pending?.member.name} tidak akan bisa mengakses cafe ini lagi. Akun dan riwayat aktivitasnya tetap tersimpan.`
        }
        confirmLabel={pending?.nextActive ? 'Ya, aktifkan' : 'Ya, nonaktifkan'}
        tone={pending?.nextActive ? 'primary' : 'danger'}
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
