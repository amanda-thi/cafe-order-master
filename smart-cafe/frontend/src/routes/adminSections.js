import { Armchair, BarChart3, BookOpen, Boxes, Coffee, Settings, Tags, Users } from 'lucide-react';

const columns = (...labels) => labels.map((label) => ({ key: label, label }));

/** Admin pages that are still placeholders. Replace each with a real page in its phase. */
export const adminSections = [
  { path: 'products', title: 'Produk', description: 'Produk, harga, opsi, dan ketersediaan.', icon: Coffee, columns: columns('Produk', 'Kategori', 'Harga', 'Stok', 'Status') },
  { path: 'categories', title: 'Kategori', description: 'Urutan dan pengelompokan menu.', icon: Tags, columns: columns('Nama', 'Urutan', 'Status') },
  { path: 'tables', title: 'Meja & QR', description: 'Daftar meja dan kode QR pemesanan.', icon: Armchair, columns: columns('Meja', 'Kode QR', 'Status') },
  { path: 'staff', title: 'Staf', description: 'Akun dan peran staf cafe.', icon: Users, columns: columns('Nama', 'Email', 'Peran', 'Status') },
  { path: 'inventory', title: 'Inventaris', description: 'Stok dan riwayat pergerakan.', icon: Boxes, columns: columns('Waktu', 'Produk', 'Jenis', 'Jumlah', 'Alasan') },
  { path: 'reports', title: 'Laporan', description: 'Penjualan harian, mingguan, bulanan, atau rentang tanggal.', icon: BarChart3 },
  { path: 'knowledge', title: 'Pengetahuan AI', description: 'Informasi cafe yang disetujui untuk asisten pelanggan.', icon: BookOpen },
  { path: 'settings', title: 'Pengaturan', description: 'Profil dan preferensi cafe.', icon: Settings },
];
