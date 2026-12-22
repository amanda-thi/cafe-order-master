const formatter = new Intl.NumberFormat('id-ID', {
  style: 'currency',
  currency: 'IDR',
  maximumFractionDigits: 0,
});

/** Display only. Totals are always calculated by the backend. */
export const formatIDR = (amount) => formatter.format(amount);
