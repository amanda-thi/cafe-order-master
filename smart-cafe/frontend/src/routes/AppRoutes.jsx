import { Navigate, Route, Routes } from 'react-router';
import AdminLayout from '../layouts/AdminLayout.jsx';
import CashierLayout from '../layouts/CashierLayout.jsx';
import CustomerLayout from '../layouts/CustomerLayout.jsx';
import CategoriesPage from '../pages/admin/CategoriesPage.jsx';
import KnowledgePage from '../pages/admin/KnowledgePage.jsx';
import OverviewPage from '../pages/admin/OverviewPage.jsx';
import PaymentsPage from '../pages/admin/PaymentsPage.jsx';
import ProductsPage from '../pages/admin/ProductsPage.jsx';
import ReportsPage from '../pages/admin/ReportsPage.jsx';
import SettingsPage from '../pages/admin/SettingsPage.jsx';
import StaffPage from '../pages/admin/StaffPage.jsx';
import TablesPage from '../pages/admin/TablesPage.jsx';
import PosPage from '../pages/cashier/PosPage.jsx';
import ReportPage from '../pages/cashier/ReportPage.jsx';
import MenuPage from '../pages/customer/MenuPage.jsx';
import MockPayPage from '../pages/customer/MockPayPage.jsx';
import OrderStatusPage from '../pages/customer/OrderStatusPage.jsx';
import QrEntryPage from '../pages/customer/QrEntryPage.jsx';
import LoginPage from '../pages/LoginPage.jsx';
import NotFoundPage from '../pages/NotFoundPage.jsx';
import InventoryPage from '../pages/staff/InventoryPage.jsx';
import OrderDetailPage from '../pages/staff/OrderDetailPage.jsx';
import OrdersPage from '../pages/staff/OrdersPage.jsx';
import { ROLES } from '../utils/roles.js';
import RequireRole from './RequireRole.jsx';

export default function AppRoutes() {
  return (
    <Routes>
      <Route index element={<Navigate to="/login" replace />} />
      <Route path="login" element={<LoginPage />} />

      <Route path="qr/:token" element={<QrEntryPage />} />
      <Route path="mock-pay/:externalPaymentId" element={<MockPayPage />} />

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
          <Route path="inventory" element={<InventoryPage scope="cashier" />} />
          <Route path="reports" element={<ReportPage />} />
        </Route>
      </Route>

      <Route element={<RequireRole roles={[ROLES.ADMIN]} />}>
        <Route path="admin" element={<AdminLayout />}>
          <Route index element={<Navigate to="overview" replace />} />
          <Route path="overview" element={<OverviewPage />} />
          <Route path="orders" element={<OrdersPage />} />
          <Route path="orders/:orderId" element={<OrderDetailPage />} />
          <Route path="payments" element={<PaymentsPage />} />
          <Route path="products" element={<ProductsPage />} />
          <Route path="categories" element={<CategoriesPage />} />
          <Route path="tables" element={<TablesPage />} />
          <Route path="staff" element={<StaffPage />} />
          <Route path="inventory" element={<InventoryPage scope="admin" />} />
          <Route path="reports" element={<ReportsPage />} />
          <Route path="knowledge" element={<KnowledgePage />} />
          <Route path="settings" element={<SettingsPage />} />
        </Route>
      </Route>

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
