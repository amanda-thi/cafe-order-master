import { Boxes, History, RefreshCw } from 'lucide-react';
import { useMemo, useState } from 'react';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Dialog from '../../components/ui/Dialog.jsx';
import { Input, Select, Textarea } from '../../components/ui/Field.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { EmptyState, ErrorState, Loading } from '../../components/ui/States.jsx';
import Table from '../../components/ui/Table.jsx';
import { errorMessage, useApi } from '../../hooks/useApi.js';
import { apiRequest } from '../../services/apiClient.js';
import { formatDateTime } from '../../utils/formatDate.js';

const MOVEMENT_LABELS = {
  IN: { label: 'Masuk', tone: 'success' },
  OUT: { label: 'Keluar', tone: 'warning' },
  ADJUSTMENT: { label: 'Penyesuaian', tone: 'info' },
  SALE: { label: 'Terjual (reservasi)', tone: 'neutral' },
  RETURN: { label: 'Dikembalikan', tone: 'success' },
};

/** Stock overview + manual adjustments with a mandatory reason, plus the movement ledger. */
export default function InventoryPage({ scope = 'admin' }) {
  const base = scope === 'admin' ? '/admin' : '/cashier';
  const { data: products, status, error, reload: reloadProducts } = useApi(`${base}/inventory`);
  const { data: movements, status: movementStatus, error: movementError, reload: reloadMovements } = useApi(
    `${base}/inventory/movements?limit=50`,
  );
  const [query, setQuery] = useState('');
  const [lowOnly, setLowOnly] = useState(false);
  const [target, setTarget] = useState(null);
  const [form, setForm] = useState({ movement_type: 'IN', quantity: '10', reason: '' });
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState(null);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return (products || []).filter(
      (product) =>
        (!lowOnly || product.is_low_stock) &&
        (!needle ||
          product.name.toLowerCase().includes(needle) ||
          (product.sku || '').toLowerCase().includes(needle)),
    );
  }, [products, query, lowOnly]);

  const openAdjust = (product) => {
    setTarget(product);
    setForm({ movement_type: 'IN', quantity: '10', reason: '' });
    setFormError(null);
  };

  const submitAdjust = async (event) => {
    event.preventDefault();
    const quantity = Number(form.quantity);
    if (!Number.isInteger(quantity)) {
      setFormError('Jumlah harus berupa bilangan bulat.');
      return;
    }
    if (form.movement_type !== 'ADJUSTMENT' && quantity <= 0) {
      setFormError('Jumlah harus lebih dari 0.');
      return;
    }
    if (form.movement_type === 'ADJUSTMENT' && quantity < 0) {
      setFormError('Stok baru tidak boleh negatif.');
      return;
    }
    if (form.reason.trim().length < 3) {
      setFormError('Alasan wajib diisi (minimal 3 karakter).');
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      await apiRequest(`${base}/inventory/${encodeURIComponent(target.id)}/adjust`, {
        method: 'POST',
        body: JSON.stringify({ movement_type: form.movement_type, quantity, reason: form.reason.trim() }),
      });
      setTarget(null);
      await Promise.all([reloadProducts({ silent: true }), reloadMovements({ silent: true })]);
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const lowCount = (products || []).filter((p) => p.is_low_stock).length;
  const quantityHint =
    form.movement_type === 'IN'
      ? 'Jumlah yang ditambahkan ke stok.'
      : form.movement_type === 'OUT'
        ? 'Jumlah yang dikurangi dari stok (tidak boleh melebihi stok saat ini).'
        : 'Stok akhir setelah penghitungan fisik (absolut).';

  const productRows = filtered.map((product) => ({
    id: product.id,
    name: (
      <div>
        <p className="font-semibold">{product.name}</p>
        <p className="text-xs text-muted">
          {product.category_name || 'Tanpa kategori'}
          {product.sku ? ` · SKU ${product.sku}` : ''}
        </p>
      </div>
    ),
    stock: (
      <div className="flex items-center gap-2">
        <span className="font-bold">{product.stock_quantity}</span>
        {product.stock_quantity <= 0 ? (
          <Badge tone="danger">Habis</Badge>
        ) : product.is_low_stock ? (
          <Badge tone="warning">Stok menipis</Badge>
        ) : null}
      </div>
    ),
    threshold: <span className="text-sm text-muted">{product.low_stock_threshold}</span>,
    action: (
      <Button variant="secondary" onClick={() => openAdjust(product)}>
        Sesuaikan
      </Button>
    ),
  }));

  const movementRows = (movements || []).map((movement) => {
    const config = MOVEMENT_LABELS[movement.movement_type] || { label: movement.movement_type, tone: 'neutral' };
    return {
      id: movement.id,
      time: <span className="whitespace-nowrap text-xs">{formatDateTime(movement.created_at)}</span>,
      product: <span className="font-semibold">{movement.product_name || '—'}</span>,
      type: <Badge tone={config.tone}>{config.label}</Badge>,
      delta: (
        <span className="font-bold whitespace-nowrap">
          {movement.quantity > 0 ? `+${movement.quantity}` : movement.quantity}
        </span>
      ),
      stock: (
        <span className="whitespace-nowrap text-sm">
          {movement.previous_stock} → <strong>{movement.new_stock}</strong>
        </span>
      ),
      reason: <span className="text-sm">{movement.reason}</span>,
    };
  });

  return (
    <>
      <PageHeader
        title={scope === 'admin' ? 'Inventaris' : 'Stok'}
        description="Pantau stok produk jadi, catat penyesuaian dengan alasan, dan lihat riwayat pergerakan stok."
        actions={
          <Button
            variant="secondary"
            onClick={() => {
              reloadProducts();
              reloadMovements();
            }}
          >
            <RefreshCw className="size-4" aria-hidden="true" /> Muat ulang
          </Button>
        }
      />

      <Card className="p-4">
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <Input
            label="Cari produk"
            hideLabel
            type="search"
            placeholder="Cari nama produk atau SKU"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="w-full max-w-xs"
          />
          <label className="flex min-h-11 items-center gap-2 text-sm font-semibold">
            <input
              type="checkbox"
              checked={lowOnly}
              onChange={(e) => setLowOnly(e.target.checked)}
              className="size-4 accent-[var(--color-forest)]"
            />
            Hanya stok menipis ({lowCount})
          </label>
        </div>

        {status === 'loading' && !products ? (
          <Loading label="Memuat stok…" />
        ) : status === 'error' ? (
          <ErrorState title="Stok tidak dapat dimuat" description={errorMessage(error)} onRetry={() => reloadProducts()} />
        ) : (
          <Table
            caption="Stok produk"
            columns={[
              { key: 'name', label: 'Produk' },
              { key: 'stock', label: 'Stok saat ini' },
              { key: 'threshold', label: 'Batas minimum' },
              { key: 'action', label: 'Aksi' },
            ]}
            rows={productRows}
            empty={
              <EmptyState
                icon={Boxes}
                title="Tidak ada produk"
                description="Tidak ada produk aktif yang cocok dengan filter ini."
              />
            }
          />
        )}
      </Card>

      <Card className="mt-4">
        <div className="flex items-center justify-between gap-2 border-b border-line p-4">
          <div>
            <h2 className="flex items-center gap-2 font-bold">
              <History className="size-4" aria-hidden="true" /> Riwayat pergerakan stok
            </h2>
            <p className="text-xs text-muted">50 pergerakan terbaru. Setiap perubahan stok selalu tercatat.</p>
          </div>
        </div>
        {movementStatus === 'loading' && !movements ? (
          <Loading label="Memuat riwayat…" />
        ) : movementStatus === 'error' ? (
          <ErrorState
            title="Riwayat tidak dapat dimuat"
            description={errorMessage(movementError)}
            onRetry={() => reloadMovements()}
          />
        ) : (
          <Table
            caption="Riwayat pergerakan stok"
            columns={[
              { key: 'time', label: 'Waktu' },
              { key: 'product', label: 'Produk' },
              { key: 'type', label: 'Jenis' },
              { key: 'delta', label: 'Perubahan' },
              { key: 'stock', label: 'Stok' },
              { key: 'reason', label: 'Alasan' },
            ]}
            rows={movementRows}
            empty={
              <EmptyState icon={History} title="Belum ada pergerakan stok" description="Penjualan dan penyesuaian stok akan muncul di sini." />
            }
          />
        )}
      </Card>

      <Dialog open={Boolean(target)} onClose={saving ? () => {} : () => setTarget(null)} title="Sesuaikan stok">
        {target && (
          <form className="space-y-4" onSubmit={submitAdjust}>
            <div className="rounded-xl bg-canvas p-3 text-sm">
              <p className="font-bold">{target.name}</p>
              <p className="text-muted">
                Stok saat ini: <strong>{target.stock_quantity}</strong> · batas minimum {target.low_stock_threshold}
              </p>
            </div>
            <Select
              label="Jenis penyesuaian"
              value={form.movement_type}
              onChange={(e) => setForm((prev) => ({ ...prev, movement_type: e.target.value }))}
            >
              <option value="IN">Stok masuk (tambah)</option>
              <option value="OUT">Stok keluar (kurangi)</option>
              <option value="ADJUSTMENT">Stok opname (atur stok akhir)</option>
            </Select>
            <Input
              label={form.movement_type === 'ADJUSTMENT' ? 'Stok akhir' : 'Jumlah'}
              type="number"
              inputMode="numeric"
              min={form.movement_type === 'ADJUSTMENT' ? 0 : 1}
              step={1}
              value={form.quantity}
              onChange={(e) => setForm((prev) => ({ ...prev, quantity: e.target.value }))}
              required
            />
            <p className="-mt-2 text-xs text-muted">{quantityHint}</p>
            <Textarea
              label="Alasan (wajib)"
              value={form.reason}
              onChange={(e) => setForm((prev) => ({ ...prev, reason: e.target.value }))}
              placeholder="Contoh: Restok dari supplier, stok opname mingguan, produk rusak"
              maxLength={300}
              required
            />
            {formError && (
              <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                {formError}
              </p>
            )}
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setTarget(null)} disabled={saving}>
                Batal
              </Button>
              <Button type="submit" disabled={saving}>
                {saving ? 'Menyimpan…' : 'Simpan penyesuaian'}
              </Button>
            </div>
          </form>
        )}
      </Dialog>
    </>
  );
}
