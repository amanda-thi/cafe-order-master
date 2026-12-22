import { RefreshCw } from 'lucide-react';
import ReportView from '../../components/reports/ReportView.jsx';
import Button from '../../components/ui/Button.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { ErrorState, Loading } from '../../components/ui/States.jsx';
import { errorMessage, useApi } from '../../hooks/useApi.js';

/** Cashier weekly report (paid orders only). */
export default function ReportPage() {
  const { data: report, status, error, reload } = useApi('/cashier/reports/weekly');

  return (
    <>
      <PageHeader
        title="Laporan mingguan"
        description="Ringkasan penjualan 7 hari terakhir berdasarkan pesanan yang sudah lunas."
        actions={
          <Button variant="secondary" onClick={() => reload()} disabled={status === 'loading'}>
            <RefreshCw className="size-4" aria-hidden="true" /> Muat ulang
          </Button>
        }
      />
      {status === 'loading' && !report ? (
        <Loading label="Menghitung laporan mingguan…" />
      ) : status === 'error' ? (
        <ErrorState title="Laporan tidak dapat dimuat" description={errorMessage(error)} onRetry={() => reload()} />
      ) : report ? (
        <ReportView report={report} />
      ) : null}
    </>
  );
}
