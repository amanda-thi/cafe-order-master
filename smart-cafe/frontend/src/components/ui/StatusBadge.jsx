import { ORDER_STATUS, PAYMENT_STATUS } from '../../utils/status.js';
import Badge from './Badge.jsx';

export default function StatusBadge({ status, type = 'order' }) {
  const config = (type === 'payment' ? PAYMENT_STATUS : ORDER_STATUS)[status];
  if (!config) return null;
  return (
    <Badge tone={config.tone} icon={config.icon}>
      {config.label}
    </Badge>
  );
}
