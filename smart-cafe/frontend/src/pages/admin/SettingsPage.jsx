import { Clock, Coffee, ImageUp, MapPin, Save } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import { Input, Select, Textarea } from '../../components/ui/Field.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { ErrorState, Loading } from '../../components/ui/States.jsx';
import { errorMessage, useApi } from '../../hooks/useApi.js';
import { apiRequest } from '../../services/apiClient.js';

const DAYS = [
  { key: 'senin', label: 'Senin' },
  { key: 'selasa', label: 'Selasa' },
  { key: 'rabu', label: 'Rabu' },
  { key: 'kamis', label: 'Kamis' },
  { key: 'jumat', label: 'Jumat' },
  { key: 'sabtu', label: 'Sabtu' },
  { key: 'minggu', label: 'Minggu' },
];

const TIMEZONES = [
  'Asia/Jakarta',
  'Asia/Makassar',
  'Asia/Jayapura',
  'Asia/Singapore',
  'Asia/Kuala_Lumpur',
  'Asia/Bangkok',
  'UTC',
];

const emptyForm = {
  name: '',
  description: '',
  logo_url: '',
  address: '',
  phone: '',
  email: '',
  timezone: 'Asia/Jakarta',
  wifi_information: '',
  facilities: '',
  hours: Object.fromEntries(DAYS.map((day) => [day.key, ''])),
};

export default function SettingsPage() {
  const { data: settings, status, error, reload } = useApi('/admin/settings');
  const [form, setForm] = useState(emptyForm);
  const [extraHours, setExtraHours] = useState({});
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState(null);
  const [saved, setSaved] = useState(false);
  const [uploading, setUploading] = useState(false);
  const fileInput = useRef(null);

  useEffect(() => {
    if (!settings) return;
    const businessHours = settings.business_hours && typeof settings.business_hours === 'object' && !Array.isArray(settings.business_hours)
      ? settings.business_hours
      : {};
    const hours = {};
    DAYS.forEach((day) => {
      const value = businessHours[day.key];
      hours[day.key] = typeof value === 'string' ? value : '';
    });
    const extras = Object.fromEntries(
      Object.entries(businessHours).filter(([key]) => !DAYS.some((day) => day.key === key)),
    );
    setExtraHours(extras);
    setForm({
      name: settings.name || '',
      description: settings.description || '',
      logo_url: settings.logo_url || '',
      address: settings.address || '',
      phone: settings.phone || '',
      email: settings.email || '',
      timezone: settings.timezone || 'Asia/Jakarta',
      wifi_information: settings.wifi_information || '',
      facilities: (settings.facilities || []).join(', '),
      hours,
    });
  }, [settings]);

  const setField = (field, value) => {
    setSaved(false);
    setForm((prev) => ({ ...prev, [field]: value }));
  };

  const setHour = (key, value) => {
    setSaved(false);
    setForm((prev) => ({ ...prev, hours: { ...prev.hours, [key]: value } }));
  };

  const handleUpload = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    if (file.size > 3 * 1024 * 1024) {
      setSaveError('Ukuran logo maksimal 3 MB.');
      return;
    }
    setUploading(true);
    setSaveError(null);
    try {
      const dataUrl = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result));
        reader.onerror = () => reject(new Error('Gagal membaca file.'));
        reader.readAsDataURL(file);
      });
      const result = await apiRequest('/admin/uploads/image', {
        method: 'POST',
        body: JSON.stringify({ filename: file.name, content_base64: dataUrl.split(',')[1] || '' }),
      });
      setField('logo_url', result.url);
    } catch (err) {
      setSaveError(errorMessage(err, 'Gagal mengunggah logo.'));
    } finally {
      setUploading(false);
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!form.name.trim()) {
      setSaveError('Nama cafe wajib diisi.');
      return;
    }
    const businessHours = { ...extraHours };
    DAYS.forEach((day) => {
      const value = form.hours[day.key]?.trim();
      if (value) businessHours[day.key] = value;
    });
    const facilities = form.facilities
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean);
    const payload = {
      name: form.name.trim(),
      description: form.description.trim() || null,
      logo_url: form.logo_url.trim() || null,
      address: form.address.trim() || null,
      phone: form.phone.trim() || null,
      email: form.email.trim() || null,
      timezone: form.timezone,
      business_hours: businessHours,
      wifi_information: form.wifi_information.trim() || null,
      facilities,
    };
    setSaving(true);
    setSaveError(null);
    setSaved(false);
    try {
      await apiRequest('/admin/settings', { method: 'PATCH', body: JSON.stringify(payload) });
      setSaved(true);
      await reload({ silent: true });
    } catch (err) {
      setSaveError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (status === 'loading' && !settings) return <Loading label="Memuat pengaturan…" />;
  if (status === 'error' && !settings) {
    return <ErrorState title="Pengaturan tidak dapat dimuat" description={errorMessage(error)} onRetry={() => reload()} />;
  }
  if (!settings) return null;

  const timezoneOptions = TIMEZONES.includes(form.timezone) ? TIMEZONES : [form.timezone, ...TIMEZONES];

  return (
    <>
      <PageHeader title="Pengaturan" description="Profil cafe, jam operasional, dan informasi yang juga dipakai asisten AI pelanggan." />

      <form className="space-y-4" onSubmit={handleSubmit}>
        <Card className="p-4">
          <h2 className="mb-4 flex items-center gap-2 border-b border-line pb-3 font-bold">
            <Coffee className="size-4" aria-hidden="true" /> Profil cafe
          </h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Nama cafe"
              value={form.name}
              onChange={(e) => setField('name', e.target.value)}
              maxLength={120}
              required
            />
            <Input
              label="Email cafe (opsional)"
              type="email"
              value={form.email}
              onChange={(e) => setField('email', e.target.value)}
              maxLength={254}
            />
            <Input
              label="Nomor telepon (opsional)"
              value={form.phone}
              onChange={(e) => setField('phone', e.target.value)}
              maxLength={40}
            />
            <Input
              label="Alamat (opsional)"
              value={form.address}
              onChange={(e) => setField('address', e.target.value)}
              maxLength={500}
            />
            <Textarea
              label="Deskripsi singkat (opsional)"
              value={form.description}
              onChange={(e) => setField('description', e.target.value)}
              maxLength={1000}
              rows={3}
              className="sm:col-span-2"
            />
          </div>
          <div className="mt-4">
            <p className="mb-1.5 text-sm font-semibold">Logo cafe</p>
            <div className="flex flex-wrap items-center gap-3">
              <span className="grid size-16 shrink-0 place-items-center overflow-hidden rounded-xl border border-line bg-roast-soft font-bold text-roast">
                {form.logo_url ? <img src={form.logo_url} alt="Pratinjau logo" className="size-full object-cover" /> : (form.name || 'C').slice(0, 1).toUpperCase()}
              </span>
              <input ref={fileInput} type="file" accept="image/png,image/jpeg,image/webp" className="sr-only" onChange={handleUpload} />
              <Button variant="secondary" onClick={() => fileInput.current?.click()} disabled={uploading}>
                <ImageUp className="size-4" aria-hidden="true" /> {uploading ? 'Mengunggah…' : 'Unggah logo'}
              </Button>
              {form.logo_url && (
                <Button variant="ghost" onClick={() => setField('logo_url', '')}>
                  Hapus logo
                </Button>
              )}
              <span className="text-xs text-muted">PNG/JPG/WebP, maks. 3 MB</span>
            </div>
          </div>
        </Card>

        <Card className="p-4">
          <h2 className="mb-4 flex items-center gap-2 border-b border-line pb-3 font-bold">
            <Clock className="size-4" aria-hidden="true" /> Waktu & jam operasional
          </h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <Select label="Zona waktu" value={form.timezone} onChange={(e) => setField('timezone', e.target.value)}>
              {timezoneOptions.map((zone) => (
                <option key={zone} value={zone}>
                  {zone}
                </option>
              ))}
            </Select>
            <p className="self-end text-xs text-muted sm:pb-3">
              Zona waktu dipakai untuk laporan harian, mingguan, dan bulanan.
            </p>
          </div>
          <p className="mt-4 mb-2 text-sm font-semibold">Jam operasional per hari</p>
          <p className="mb-3 text-xs text-muted">Format bebas, contoh: 08:00-22:00. Kosongkan jika tutup.</p>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {DAYS.map((day) => (
              <Input
                key={day.key}
                label={day.label}
                value={form.hours[day.key]}
                onChange={(e) => setHour(day.key, e.target.value)}
                placeholder="Tutup"
                maxLength={80}
              />
            ))}
          </div>
        </Card>

        <Card className="p-4">
          <h2 className="mb-4 flex items-center gap-2 border-b border-line pb-3 font-bold">
            <MapPin className="size-4" aria-hidden="true" /> Fasilitas & Wi-Fi
          </h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <Textarea
              label="Fasilitas (pisahkan dengan koma)"
              value={form.facilities}
              onChange={(e) => setField('facilities', e.target.value)}
              rows={3}
              placeholder="Contoh: Wi-Fi gratis, Parkir, Mushola, Ruang ber-AC"
            />
            <Textarea
              label="Informasi Wi-Fi (opsional)"
              value={form.wifi_information}
              onChange={(e) => setField('wifi_information', e.target.value)}
              maxLength={500}
              rows={3}
              placeholder="Contoh: Wi-Fi gratis, sandi: smartcafe2026"
            />
          </div>
        </Card>

        {saveError && (
          <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {saveError}
          </p>
        )}
        {saved && (
          <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
            Pengaturan berhasil disimpan.
          </p>
        )}
        <div className="flex items-center justify-end gap-3">
          <p className="hidden text-xs text-muted sm:block">
            Perubahan tampil di menu pelanggan dan dipakai asisten AI setelah disimpan.
          </p>
          <Button type="submit" disabled={saving || uploading}>
            <Save className="size-4" aria-hidden="true" /> {saving ? 'Menyimpan…' : 'Simpan pengaturan'}
          </Button>
        </div>
      </form>
    </>
  );
}
