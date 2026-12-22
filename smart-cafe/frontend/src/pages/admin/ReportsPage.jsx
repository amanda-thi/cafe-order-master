import { RefreshCw } from 'lucide-react';
import { useState } from 'react';
import ReportView from '../../components/reports/ReportView.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import { Input } from '../../components/ui/Field.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { ErrorState, Loading } from '../../components/ui/States.jsx';
import { errorMessage, useApi } from '../../hooks/useApi.js';
import { cn } from '../../utils/cn.js';

const PERIODS = [
  { value: 'daily', label: 'Hari ini' },
  { value: 'weekly', label: '7 hari terakhir' },
  { value: 'monthly', label: 'Bulan ini' },
  { value: 'custom', label: 'Rentang kustom' },
];

function isoDate(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

const today = new Date();
const weekAgo = new Date(today);
weekAgo.setDate(today.getDate() - 6);

export default function ReportsPage() {
  const [period, setPeriod] = useState('weekly');
  const [start, setStart] = useState(isoDate(weekAgo));
  const [end, setEnd] = useState(isoDate(today));

  const path =
    period === 'custom'
      ? start && end
        ? `/admin/reports/custom?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}`
        : null
      : `/admin/reports/${period}`;
  const { data: report, status, error, reload } = useApi(path);

  return (
    <>
      <PageHeader
        title="Laporan"
        description="Analisis penjualan berdasarkan pesanan yang sudah lunas."
        actions={
          <Button variant="secondary" onClick={() => reload()} disabled={!path || status === 'loading'}>
            <RefreshCw className="size-4" aria-hidden="true" /> Muat ulang
          </Button>
        }
      />

      <Card className="mb-4 p-4">
        <div className="flex flex-wrap gap-2" role="tablist" aria-label="Periode laporan">
          {PERIODS.map((option) => (
            <button
              key={option.value}
              type="button"
              role="tab"
              aria-selected={period === option.value}
              onClick={() => setPeriod(option.value)}
              className={cn(
                'min-h-10 rounded-full border px-4 text-sm font-semibold',
                period === option.value
                  ? 'border-primary bg-primary-soft text-primary'
                  : 'border-line bg-surface text-muted hover:bg-canvas',
              )}
            >
              {option.label}
            </button>
          ))}
        </div>
        {period === 'custom' && (
          <div className="mt-4 grid max-w-md gap-3 sm:grid-cols-2">
            <Input
              label="Tanggal mulai"
              type="date"
              value={start}
              max={end || undefined}
              onChange={(e) => setStart(e.target.value)}
            />
            <Input
              label="Tanggal akhir"
              type="date"
              value={end}
              min={start || undefined}
              onChange={(e) => setEnd(e.target.value)}
            />
          </div>
        )}
      </Card>

      {!path || (status === 'loading' && !report) ? (
        <Loading label="Menghitung laporan…" />
      ) : status === 'error' ? (
        <ErrorState title="Laporan tidak dapat dimuat" description={errorMessage(error)} onRetry={() => reload()} />
      ) : report ? (
        <ReportView report={report} />
      ) : null}
    </>
  );
}
