import { Coffee, ImageUp, Pencil, Plus, Trash2 } from 'lucide-react';
import { useMemo, useRef, useState } from 'react';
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
import { formatIDR } from '../../utils/formatIDR.js';

let localKey = 0;
const nextKey = () => `opt-${++localKey}`;

function blankValue(label = '') {
  return { key: nextKey(), label, price_delta: '0', is_available: true };
}

function blankOption() {
  return {
    key: nextKey(),
    name: '',
    option_type: 'SINGLE',
    is_required: false,
    min_select: '0',
    max_select: '1',
    is_active: true,
    values: [blankValue()],
  };
}

function formFromProduct(product, defaultCategoryId) {
  if (!product) {
    return {
      name: '',
      category_id: defaultCategoryId || '',
      price: '',
      sku: '',
      slug: '',
      description: '',
      image_url: '',
      stock_quantity: '0',
      low_stock_threshold: '5',
      is_available: true,
      is_active: true,
      options: [],
    };
  }
  return {
    name: product.name,
    category_id: product.category_id,
    price: String(product.price),
    sku: product.sku || '',
    slug: product.slug || '',
    description: product.description || '',
    image_url: product.image_url || '',
    stock_quantity: String(product.stock_quantity),
    low_stock_threshold: String(product.low_stock_threshold),
    is_available: Boolean(product.is_available),
    is_active: Boolean(product.is_active),
    options: (product.options || []).map((option) => ({
      key: nextKey(),
      id: option.id,
      name: option.name,
      option_type: option.option_type || 'SINGLE',
      is_required: Boolean(option.is_required),
      min_select: String(option.min_select ?? 0),
      max_select: String(option.max_select ?? 1),
      is_active: option.is_active !== false,
      values: (option.values || []).map((value) => ({
        key: nextKey(),
        id: value.id,
        label: value.label,
        price_delta: String(value.price_delta ?? 0),
        is_available: value.is_available !== false,
      })),
    })),
  };
}

function payloadFromForm(form) {
  return {
    name: form.name.trim(),
    category_id: form.category_id,
    price: Number(form.price),
    sku: form.sku.trim() || null,
    slug: form.slug.trim() || null,
    description: form.description.trim() || null,
    image_url: form.image_url.trim() || null,
    stock_quantity: Number(form.stock_quantity),
    low_stock_threshold: Number(form.low_stock_threshold),
    is_available: form.is_available,
    is_active: form.is_active,
    options: form.options.map((option, index) => ({
      ...(option.id ? { id: option.id } : {}),
      name: option.name.trim(),
      option_type: option.option_type,
      is_required: option.is_required,
      min_select: option.option_type === 'SINGLE' ? (option.is_required ? 1 : 0) : Number(option.min_select),
      max_select: option.option_type === 'SINGLE' ? 1 : Number(option.max_select),
      sort_order: index,
      is_active: option.is_active,
      values: option.values.map((value, valueIndex) => ({
        ...(value.id ? { id: value.id } : {}),
        label: value.label.trim(),
        price_delta: Number(value.price_delta || 0),
        is_available: value.is_available,
        sort_order: valueIndex,
      })),
    })),
  };
}

export default function ProductsPage() {
  const { data: products, status, error, reload } = useApi('/admin/products');
  const { data: categories } = useApi('/admin/categories');
  const [query, setQuery] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(() => formFromProduct(null));
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [pending, setPending] = useState(null); // { product, nextActive }
  const [pendingBusy, setPendingBusy] = useState(false);
  const [pendingError, setPendingError] = useState(null);
  const fileInput = useRef(null);

  const activeCategories = useMemo(
    () => (categories || []).filter((c) => c.is_active),
    [categories],
  );

  const rows = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return (products || [])
      .filter(
        (product) =>
          (categoryFilter === 'ALL' || product.category_id === categoryFilter) &&
          (!needle ||
            product.name.toLowerCase().includes(needle) ||
            (product.sku || '').toLowerCase().includes(needle)),
      )
      .map((product) => ({
        id: product.id,
        product: (
          <div className="flex items-center gap-3">
            <span className="grid size-11 shrink-0 place-items-center overflow-hidden rounded-xl bg-roast-soft text-roast">
              {product.image_url ? (
                <img src={product.image_url} alt="" className="size-full object-cover" />
              ) : (
                <Coffee className="size-5" aria-hidden="true" />
              )}
            </span>
            <div className="min-w-0">
              <p className="font-semibold">{product.name}</p>
              <p className="text-xs text-muted">
                {product.category_name || 'Tanpa kategori'}
                {product.sku ? ` · SKU ${product.sku}` : ''}
                {product.options?.length ? ` · ${product.options.length} opsi` : ''}
              </p>
            </div>
          </div>
        ),
        price: <span className="font-semibold whitespace-nowrap">{formatIDR(product.price)}</span>,
        stock: (
          <div className="flex items-center gap-2">
            <span className="font-bold">{product.stock_quantity}</span>
            {product.stock_quantity <= 0 ? (
              <Badge tone="danger">Habis</Badge>
            ) : product.is_low_stock ? (
              <Badge tone="warning">Menipis</Badge>
            ) : null}
          </div>
        ),
        status: (
          <div className="flex flex-wrap gap-1.5">
            <Badge tone={product.is_active ? 'success' : 'neutral'}>
              {product.is_active ? 'Aktif' : 'Nonaktif'}
            </Badge>
            <Badge tone={product.is_available ? 'info' : 'neutral'}>
              {product.is_available ? 'Tersedia' : 'Disembunyikan'}
            </Badge>
          </div>
        ),
        action: (
          <div className="flex flex-wrap gap-1.5">
            <Button variant="secondary" className="min-h-9 px-3" onClick={() => openEdit(product)}>
              <Pencil className="size-4" aria-hidden="true" /> Edit
            </Button>
            <Button
              variant="ghost"
              className={`min-h-9 px-3 ${product.is_active ? 'text-red-700' : ''}`}
              onClick={() => {
                setPendingError(null);
                setPending({ product, nextActive: !product.is_active });
              }}
            >
              {product.is_active ? 'Nonaktifkan' : 'Aktifkan'}
            </Button>
          </div>
        ),
      }));
  }, [products, query, categoryFilter]);

  function openCreate() {
    setEditing(null);
    setForm(formFromProduct(null, activeCategories[0]?.id));
    setFormError(null);
    setFormOpen(true);
  }

  function openEdit(product) {
    setEditing(product);
    setForm(formFromProduct(product));
    setFormError(null);
    setFormOpen(true);
  }

  const setField = (field, value) => setForm((prev) => ({ ...prev, [field]: value }));

  const updateOption = (optionKey, patch) =>
    setForm((prev) => ({
      ...prev,
      options: prev.options.map((option) => (option.key === optionKey ? { ...option, ...patch } : option)),
    }));

  const updateValue = (optionKey, valueKey, patch) =>
    setForm((prev) => ({
      ...prev,
      options: prev.options.map((option) =>
        option.key === optionKey
          ? {
              ...option,
              values: option.values.map((value) => (value.key === valueKey ? { ...value, ...patch } : value)),
            }
          : option,
      ),
    }));

  const addOption = () => setForm((prev) => ({ ...prev, options: [...prev.options, blankOption()] }));
  const removeOption = (optionKey) =>
    setForm((prev) => ({ ...prev, options: prev.options.filter((option) => option.key !== optionKey) }));
  const addValue = (optionKey) =>
    setForm((prev) => ({
      ...prev,
      options: prev.options.map((option) =>
        option.key === optionKey ? { ...option, values: [...option.values, blankValue()] } : option,
      ),
    }));
  const removeValue = (optionKey, valueKey) =>
    setForm((prev) => ({
      ...prev,
      options: prev.options.map((option) =>
        option.key === optionKey
          ? { ...option, values: option.values.filter((value) => value.key !== valueKey) }
          : option,
      ),
    }));

  const handleUpload = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    setFormError(null);
    if (file.size > 3 * 1024 * 1024) {
      setFormError('Ukuran gambar maksimal 3 MB.');
      return;
    }
    setUploading(true);
    try {
      const dataUrl = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result));
        reader.onerror = () => reject(new Error('Gagal membaca file.'));
        reader.readAsDataURL(file);
      });
      const base64 = dataUrl.split(',')[1] || '';
      const result = await apiRequest('/admin/uploads/image', {
        method: 'POST',
        body: JSON.stringify({ filename: file.name, content_base64: base64 }),
      });
      setField('image_url', result.url);
    } catch (err) {
      setFormError(errorMessage(err, 'Gagal mengunggah gambar.'));
    } finally {
      setUploading(false);
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!form.name.trim()) {
      setFormError('Nama produk wajib diisi.');
      return;
    }
    if (!form.category_id) {
      setFormError('Pilih kategori produk.');
      return;
    }
    if (form.price === '' || Number.isNaN(Number(form.price)) || Number(form.price) < 0) {
      setFormError('Harga harus berupa angka 0 atau lebih.');
      return;
    }
    if (Number(form.stock_quantity) < 0 || !Number.isInteger(Number(form.stock_quantity))) {
      setFormError('Stok harus berupa bilangan bulat 0 atau lebih.');
      return;
    }
    for (const option of form.options) {
      if (!option.name.trim()) {
        setFormError('Setiap opsi harus memiliki nama.');
        return;
      }
      if (option.values.some((value) => !value.label.trim())) {
        setFormError(`Semua pilihan pada opsi "${option.name}" harus memiliki label.`);
        return;
      }
      if (option.option_type === 'MULTIPLE') {
        const min = Number(option.min_select);
        const max = Number(option.max_select);
        if (!Number.isInteger(min) || !Number.isInteger(max) || min < 0 || max < 1 || min > max) {
          setFormError(`Batas pilih opsi "${option.name}" tidak valid (maksimal harus ≥ minimal dan ≥ 1).`);
          return;
        }
      }
    }

    setSaving(true);
    setFormError(null);
    try {
      const payload = payloadFromForm(form);
      if (editing) {
        await apiRequest(`/admin/products/${editing.id}`, { method: 'PATCH', body: JSON.stringify(payload) });
      } else {
        await apiRequest('/admin/products', { method: 'POST', body: JSON.stringify(payload) });
      }
      setFormOpen(false);
      await reload({ silent: true });
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleToggleActive = async () => {
    if (!pending) return;
    setPendingBusy(true);
    setPendingError(null);
    try {
      const { product, nextActive } = pending;
      if (nextActive) {
        await apiRequest(`/admin/products/${product.id}`, {
          method: 'PATCH',
          body: JSON.stringify({ is_active: true }),
        });
      } else {
        await apiRequest(`/admin/products/${product.id}`, { method: 'DELETE' });
      }
      setPending(null);
      await reload({ silent: true });
    } catch (err) {
      setPendingError(errorMessage(err));
    } finally {
      setPendingBusy(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Produk"
        description="Kelola produk, harga, stok, opsi, dan ketersediaannya di menu pelanggan."
        actions={
          <Button onClick={openCreate} disabled={activeCategories.length === 0}>
            <Plus className="size-4" aria-hidden="true" /> Tambah produk
          </Button>
        }
      />

      {activeCategories.length === 0 && (
        <p className="mb-4 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
          Buat minimal satu kategori aktif terlebih dahulu sebelum menambah produk.
        </p>
      )}

      <Card className="p-4">
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:max-w-xl">
          <Input
            label="Cari produk"
            hideLabel
            type="search"
            placeholder="Cari nama produk atau SKU"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <Select
            label="Filter kategori"
            hideLabel
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
          >
            <option value="ALL">Semua kategori</option>
            {(categories || []).map((category) => (
              <option key={category.id} value={category.id}>
                {category.name}
                {category.is_active ? '' : ' (nonaktif)'}
              </option>
            ))}
          </Select>
        </div>

        {status === 'loading' && !products ? (
          <Loading label="Memuat produk…" />
        ) : status === 'error' ? (
          <ErrorState title="Produk tidak dapat dimuat" description={errorMessage(error)} onRetry={() => reload()} />
        ) : (
          <Table
            caption="Daftar produk"
            columns={[
              { key: 'product', label: 'Produk' },
              { key: 'price', label: 'Harga' },
              { key: 'stock', label: 'Stok' },
              { key: 'status', label: 'Status' },
              { key: 'action', label: 'Aksi' },
            ]}
            rows={rows}
            empty={
              <EmptyState
                icon={Coffee}
                title="Tidak ada produk"
                description="Tambahkan produk pertama atau ubah filter pencarian."
              />
            }
          />
        )}
      </Card>

      <Dialog open={formOpen} onClose={saving ? () => {} : () => setFormOpen(false)} title={editing ? 'Edit produk' : 'Tambah produk'} placement="wide">
        <form className="space-y-5" onSubmit={handleSubmit}>
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Nama produk"
              value={form.name}
              onChange={(e) => setField('name', e.target.value)}
              maxLength={120}
              required
            />
            <Select
              label="Kategori"
              value={form.category_id}
              onChange={(e) => setField('category_id', e.target.value)}
              required
            >
              <option value="" disabled>
                Pilih kategori
              </option>
              {(categories || []).map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                  {category.is_active ? '' : ' (nonaktif)'}
                </option>
              ))}
            </Select>
            <Input
              label="Harga (Rp)"
              type="number"
              inputMode="numeric"
              min={0}
              step={500}
              value={form.price}
              onChange={(e) => setField('price', e.target.value)}
              required
            />
            <Input
              label="SKU (opsional)"
              value={form.sku}
              onChange={(e) => setField('sku', e.target.value)}
              maxLength={80}
              placeholder="Contoh: KOP-001"
            />
            <Input
              label="Slug (opsional)"
              value={form.slug}
              onChange={(e) => setField('slug', e.target.value)}
              maxLength={160}
              placeholder="Otomatis dari nama bila kosong"
            />
            <Input
              label="Stok saat ini"
              type="number"
              inputMode="numeric"
              min={0}
              step={1}
              value={form.stock_quantity}
              onChange={(e) => setField('stock_quantity', e.target.value)}
              required
            />
            <Input
              label="Batas stok menipis"
              type="number"
              inputMode="numeric"
              min={0}
              step={1}
              value={form.low_stock_threshold}
              onChange={(e) => setField('low_stock_threshold', e.target.value)}
              required
            />
            <div className="flex flex-wrap items-center gap-5 pt-6">
              <label className="flex items-center gap-2 text-sm font-semibold">
                <input
                  type="checkbox"
                  checked={form.is_available}
                  onChange={(e) => setField('is_available', e.target.checked)}
                  className="size-4 accent-[var(--color-forest)]"
                />
                Tersedia di menu
              </label>
              <label className="flex items-center gap-2 text-sm font-semibold">
                <input
                  type="checkbox"
                  checked={form.is_active}
                  onChange={(e) => setField('is_active', e.target.checked)}
                  className="size-4 accent-[var(--color-forest)]"
                />
                Produk aktif
              </label>
            </div>
          </div>

          {editing && (
            <p className="-mt-2 rounded-lg bg-canvas p-2 text-xs text-muted">
              Mengubah stok dari form ini dicatat sebagai penyesuaian stok dengan alasan &ldquo;Penyesuaian stok dari form
              produk&rdquo;.
            </p>
          )}

          <Textarea
            label="Deskripsi (opsional)"
            value={form.description}
            onChange={(e) => setField('description', e.target.value)}
            maxLength={1000}
            placeholder="Deskripsi singkat produk"
          />

          <div>
            <p className="mb-1.5 text-sm font-semibold">Gambar produk</p>
            <div className="flex flex-wrap items-start gap-3">
              <span className="grid size-24 shrink-0 place-items-center overflow-hidden rounded-xl border border-line bg-roast-soft text-roast">
                {form.image_url ? (
                  <img src={form.image_url} alt="Pratinjau produk" className="size-full object-cover" />
                ) : (
                  <Coffee className="size-7" aria-hidden="true" />
                )}
              </span>
              <div className="min-w-0 flex-1 space-y-2">
                <Input
                  label="URL gambar"
                  hideLabel
                  value={form.image_url}
                  onChange={(e) => setField('image_url', e.target.value)}
                  placeholder="https://… atau unggah gambar"
                  maxLength={2048}
                />
                <div className="flex flex-wrap items-center gap-2">
                  <input
                    ref={fileInput}
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    className="sr-only"
                    onChange={handleUpload}
                  />
                  <Button variant="secondary" onClick={() => fileInput.current?.click()} disabled={uploading}>
                    <ImageUp className="size-4" aria-hidden="true" />
                    {uploading ? 'Mengunggah…' : 'Unggah gambar'}
                  </Button>
                  {form.image_url && (
                    <Button variant="ghost" onClick={() => setField('image_url', '')}>
                      Hapus gambar
                    </Button>
                  )}
                  <span className="text-xs text-muted">PNG/JPG/WebP, maks. 3 MB</span>
                </div>
              </div>
            </div>
          </div>

          <div className="border-t border-line pt-4">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-bold">Opsi produk</h3>
                <p className="text-xs text-muted">Contoh: level gula, ukuran, atau topping tambahan.</p>
              </div>
              <Button variant="secondary" onClick={addOption}>
                <Plus className="size-4" aria-hidden="true" /> Tambah opsi
              </Button>
            </div>

            {form.options.length === 0 ? (
              <p className="rounded-xl border border-dashed border-line p-4 text-sm text-muted">
                Belum ada opsi. Produk tanpa opsi langsung bisa ditambahkan ke keranjang.
              </p>
            ) : (
              <div className="space-y-3">
                {form.options.map((option, optionIndex) => (
                  <div key={option.key} className="rounded-xl border border-line bg-canvas/60 p-3">
                    <div className="grid gap-3 sm:grid-cols-[1fr_12rem_auto]">
                      <Input
                        label={`Nama opsi #${optionIndex + 1}`}
                        value={option.name}
                        onChange={(e) => updateOption(option.key, { name: e.target.value })}
                        maxLength={120}
                        placeholder="Contoh: Level Gula"
                      />
                      <Select
                        label="Tipe pilihan"
                        value={option.option_type}
                        onChange={(e) => {
                          const nextType = e.target.value;
                          updateOption(option.key, {
                            option_type: nextType,
                            ...(nextType === 'SINGLE'
                              ? { max_select: '1', min_select: option.is_required ? '1' : '0' }
                              : { max_select: option.max_select === '1' ? '2' : option.max_select }),
                          });
                        }}
                      >
                        <option value="SINGLE">Satu pilihan</option>
                        <option value="MULTIPLE">Banyak pilihan</option>
                      </Select>
                      <div className="flex items-end">
                        <Button
                          variant="ghost"
                          className="min-h-11 text-red-700"
                          onClick={() => removeOption(option.key)}
                          aria-label={`Hapus opsi ${option.name || optionIndex + 1}`}
                        >
                          <Trash2 className="size-4" aria-hidden="true" /> Hapus opsi
                        </Button>
                      </div>
                    </div>

                    <div className="mt-3 flex flex-wrap items-center gap-4">
                      <label className="flex items-center gap-2 text-sm font-semibold">
                        <input
                          type="checkbox"
                          checked={option.is_required}
                          onChange={(e) =>
                            updateOption(option.key, {
                              is_required: e.target.checked,
                              ...(option.option_type === 'SINGLE'
                                ? { min_select: e.target.checked ? '1' : '0', max_select: '1' }
                                : {}),
                            })
                          }
                          className="size-4 accent-[var(--color-forest)]"
                        />
                        Wajib dipilih
                      </label>
                      {option.option_type === 'MULTIPLE' && (
                        <>
                          <Input
                            label="Min. pilih"
                            type="number"
                            min={0}
                            step={1}
                            value={option.min_select}
                            onChange={(e) => updateOption(option.key, { min_select: e.target.value })}
                            className="w-28"
                          />
                          <Input
                            label="Maks. pilih"
                            type="number"
                            min={1}
                            step={1}
                            value={option.max_select}
                            onChange={(e) => updateOption(option.key, { max_select: e.target.value })}
                            className="w-28"
                          />
                        </>
                      )}
                      <label className="ml-auto flex items-center gap-2 text-sm font-semibold">
                        <input
                          type="checkbox"
                          checked={option.is_active}
                          onChange={(e) => updateOption(option.key, { is_active: e.target.checked })}
                          className="size-4 accent-[var(--color-forest)]"
                        />
                        Opsi aktif
                      </label>
                    </div>

                    <div className="mt-3 space-y-2">
                      <p className="text-xs font-semibold text-muted">Pilihan</p>
                      {option.values.map((value, valueIndex) => (
                        <div key={value.key} className="grid grid-cols-[1fr_8rem_auto_auto] items-center gap-2">
                          <Input
                            label={`Label pilihan #${valueIndex + 1}`}
                            hideLabel
                            value={value.label}
                            onChange={(e) => updateValue(option.key, value.key, { label: e.target.value })}
                            placeholder="Contoh: Normal / Less Sugar"
                            maxLength={120}
                          />
                          <Input
                            label={`Tambahan harga pilihan #${valueIndex + 1}`}
                            hideLabel
                            type="number"
                            min={0}
                            step={500}
                            value={value.price_delta}
                            onChange={(e) => updateValue(option.key, value.key, { price_delta: e.target.value })}
                            placeholder="+Rp"
                          />
                          <label className="flex items-center gap-1.5 text-xs font-semibold whitespace-nowrap">
                            <input
                              type="checkbox"
                              checked={value.is_available}
                              onChange={(e) => updateValue(option.key, value.key, { is_available: e.target.checked })}
                              className="size-4 accent-[var(--color-forest)]"
                            />
                            Tersedia
                          </label>
                          <button
                            type="button"
                            onClick={() => removeValue(option.key, value.key)}
                            disabled={option.values.length <= 1}
                            aria-label={`Hapus pilihan ${value.label || valueIndex + 1}`}
                            className="grid size-10 place-items-center rounded-xl text-muted hover:bg-red-50 hover:text-red-700 disabled:opacity-40"
                          >
                            <Trash2 className="size-4" aria-hidden="true" />
                          </button>
                        </div>
                      ))}
                      <Button variant="ghost" className="min-h-9 px-3" onClick={() => addValue(option.key)}>
                        <Plus className="size-4" aria-hidden="true" /> Tambah pilihan
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {formError && (
            <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              {formError}
            </p>
          )}

          <div className="sticky bottom-0 flex justify-end gap-2 border-t border-line bg-surface pt-3">
            <Button variant="secondary" onClick={() => setFormOpen(false)} disabled={saving}>
              Batal
            </Button>
            <Button type="submit" disabled={saving || uploading}>
              {saving ? 'Menyimpan…' : editing ? 'Simpan perubahan' : 'Tambah produk'}
            </Button>
          </div>
        </form>
      </Dialog>

      <ConfirmDialog
        open={Boolean(pending)}
        title={pending?.nextActive ? 'Aktifkan produk?' : 'Nonaktifkan produk?'}
        description={
          pending?.nextActive
            ? `Produk "${pending?.product.name}" akan tampil kembali di menu pelanggan bila tersedia.`
            : `Produk "${pending?.product.name}" akan disembunyikan dari menu pelanggan. Riwayat pesanan dan stok tetap tersimpan.`
        }
        confirmLabel={pending?.nextActive ? 'Ya, aktifkan' : 'Ya, nonaktifkan'}
        tone={pending?.nextActive ? 'primary' : 'danger'}
        loading={pendingBusy}
        error={pendingError}
        onClose={() => {
          setPending(null);
          setPendingError(null);
        }}
        onConfirm={handleToggleActive}
      />
    </>
  );
}
