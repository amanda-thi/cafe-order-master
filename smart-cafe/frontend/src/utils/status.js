import { Ban, CheckCheck, CircleCheck, Clock, CookingPot, BellRing, RotateCcw, CircleX, Wallet, TimerOff } from 'lucide-react';

// Enums mirror docs/API_CONTRACT.md. Each status has a label and an icon, never color alone.
export const ORDER_STATUS = {
  PENDING_PAYMENT: { label: 'Menunggu pembayaran', tone: 'warning', icon: Clock },
  CONFIRMED: { label: 'Dikonfirmasi', tone: 'info', icon: CircleCheck },
  PREPARING: { label: 'Disiapkan', tone: 'info', icon: CookingPot },
  READY: { label: 'Siap', tone: 'success', icon: BellRing },
  COMPLETED: { label: 'Selesai', tone: 'success', icon: CheckCheck },
  CANCELLED: { label: 'Dibatalkan', tone: 'danger', icon: Ban },
  EXPIRED: { label: 'Kedaluwarsa', tone: 'neutral', icon: TimerOff },
};

export const PAYMENT_STATUS = {
  UNPAID: { label: 'Belum dibayar', tone: 'neutral', icon: Wallet },
  PENDING: { label: 'Pembayaran diproses', tone: 'warning', icon: Clock },
  PAID: { label: 'Lunas', tone: 'success', icon: CircleCheck },
  FAILED: { label: 'Gagal', tone: 'danger', icon: CircleX },
  EXPIRED: { label: 'Kedaluwarsa', tone: 'neutral', icon: TimerOff },
  REFUNDED: { label: 'Dana dikembalikan', tone: 'neutral', icon: RotateCcw },
};
