import {
  Armchair, BarChart3, BookOpen, Boxes, ClipboardList, Coffee, CreditCard, LayoutDashboard,
  MonitorSmartphone, Settings, Tags, Users,
} from 'lucide-react';

export const cashierNav = [
  { to: '/cashier/pos', label: 'POS', icon: MonitorSmartphone },
  { to: '/cashier/orders', label: 'Antrean pesanan', icon: ClipboardList },
  { to: '/cashier/inventory', label: 'Stok', icon: Boxes },
  { to: '/cashier/reports', label: 'Laporan mingguan', icon: BarChart3 },
];

export const adminNav = [
  { to: '/admin/overview', label: 'Ringkasan', icon: LayoutDashboard },
  { to: '/admin/orders', label: 'Pesanan', icon: ClipboardList },
  { to: '/admin/payments', label: 'Pembayaran', icon: CreditCard },
  { to: '/admin/products', label: 'Produk', icon: Coffee },
  { to: '/admin/categories', label: 'Kategori', icon: Tags },
  { to: '/admin/tables', label: 'Meja & QR', icon: Armchair },
  { to: '/admin/staff', label: 'Staf', icon: Users },
  { to: '/admin/inventory', label: 'Inventaris', icon: Boxes },
  { to: '/admin/reports', label: 'Laporan', icon: BarChart3 },
  { to: '/admin/knowledge', label: 'Pengetahuan AI', icon: BookOpen },
  { to: '/admin/settings', label: 'Pengaturan', icon: Settings },
];
