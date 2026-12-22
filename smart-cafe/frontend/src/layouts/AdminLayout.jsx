import { adminNav } from '../components/nav/navigation.js';
import StaffLayout from './StaffLayout.jsx';

export default function AdminLayout() {
  return <StaffLayout area="Admin" items={adminNav} />;
}
