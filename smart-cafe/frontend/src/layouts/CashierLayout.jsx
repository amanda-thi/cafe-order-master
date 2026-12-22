import { cashierNav } from '../components/nav/navigation.js';
import StaffLayout from './StaffLayout.jsx';

export default function CashierLayout() {
  return <StaffLayout area="Kasir" items={cashierNav} />;
}
