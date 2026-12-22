import { Boxes, ClipboardList, ReceiptText } from 'lucide-react';
import { useParams } from 'react-router';
import PlaceholderPage from '../PlaceholderPage.jsx';

export function OrdersPage() {
  return (
    <PlaceholderPage
      title="Antrean pesanan"
      description="Pesanan masuk beserta status pesanan dan pembayaran."
      icon={ClipboardList}
      columns={[
        { key: 'number', label: 'No. pesanan' },
        { key: 'table', label: 'Meja' },
        { key: 'order', label: 'Status pesanan' },
        { key: 'payment', label: 'Pembayaran' },
        { key: 'total', label: 'Total' },
      ]}
    />
  );
}

export function OrderDetailPage() {
  const { orderId } = useParams();
  return <PlaceholderPage title="Detail pesanan" description={`ID: ${orderId}`} icon={ReceiptText} />;
}

export function CashierInventoryPage() {
  return (
    <PlaceholderPage
      title="Stok"
      description="Penyesuaian stok produk jadi, disertai alasan."
      icon={Boxes}
      columns={[{ key: 'product', label: 'Produk' }, { key: 'stock', label: 'Stok' }, { key: 'action', label: 'Aksi' }]}
    />
  );
}
