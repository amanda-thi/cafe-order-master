import { Navigate, Route, Routes } from 'react-router';
import AdminLayout from '../layouts/AdminLayout.jsx';
import CashierLayout from '../layouts/CashierLayout.jsx';
import CustomerLayout from '../layouts/CustomerLayout.jsx';
import OverviewPage from '../pages/admin/OverviewPage.jsx';
import { CashierInventoryPage, OrderDetailPage, OrdersPage } from '../pages/cashier/cashierPages.jsx';
import PosPage from '../pages/cashier/PosPage.jsx';
import MenuPage from '../pages/customer/MenuPage.jsx';
import OrderStatusPage from '../pages/customer/OrderStatusPage.jsx';
import QrEntryPage from '../pages/customer/QrEntryPage.jsx';
import LoginPage from '../pages/LoginPage.jsx';
import NotFoundPage from '../pages/NotFoundPage.jsx';
import PlaceholderPage from '../pages/PlaceholderPage.jsx';
import { ROLES } from '../utils/roles.js';
import { adminSections } from './adminSections.js';
import RequireRole from './RequireRole.jsx';

export default function AppRoutes() {
  return (
    <Routes>
      <Route index element={<Navigate to="/login" replace />} />
      <Route path="login" element={<LoginPage />} />

      <Route path="qr/:token" element={<QrEntryPage />} />

      <Route path="menu/:slug" element={<CustomerLayout />}>
        <Route index element={<MenuPage />} />
        <Route path="status" element={<OrderStatusPage />} />
      </Route>

      <Route element={<RequireRole roles={[ROLES.CASHIER, ROLES.ADMIN]} />}>
        <Route path="cashier" element={<CashierLayout />}>
          <Route index element={<Navigate to="pos" replace />} />
          <Route path="pos" element={<PosPage />} />
          <Route path="orders" element={<OrdersPage />} />
          <Route path="orders/:orderId" element={<OrderDetailPage />} />
          <Route path="inventory" element={<CashierInventoryPage />} />
        </Route>
      </Route>

      <Route element={<RequireRole roles={[ROLES.ADMIN]} />}>
        <Route path="admin" element={<AdminLayout />}>
          <Route index element={<Navigate to="overview" replace />} />
          <Route path="overview" element={<OverviewPage />} />
          {adminSections.map(({ path, ...section }) => (
            <Route key={path} path={path} element={<PlaceholderPage key={path} {...section} />} />
          ))}
        </Route>
      </Route>

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
