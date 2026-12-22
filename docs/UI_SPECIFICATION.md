# Smart Cafe — UI Specification

## 1. Visual Direction
Create a clean, modern cafe SaaS interface. Use a neutral/white foundation, readable typography, restrained blue accent, consistent spacing, clear hierarchy, and accessible contrast. Avoid visual clutter.

Use the supplied reference screenshots as visual inspiration, not as exact assets or a requirement to copy. Do not copy third-party logos or branding.

## 2. Responsive Priorities
- Customer ordering: mobile-first; designed primarily for a phone opened from a QR code.
- Cashier POS: desktop-first; fast interaction, clear product grid, visible cart/order summary.
- Admin dashboard: responsive desktop-first SaaS dashboard; usable on tablet and mobile for basic management.

## 3. Main Layouts
### Customer layout
- Minimal header with cafe identity and optional table label.
- Category navigation.
- Product list/grid with image, name, short description, price, and availability.
- Product detail/customization view or modal.
- Persistent cart access and clear item count.
- Checkout/payment state and order tracking.

### Cashier layout
- Sidebar navigation.
- Main workspace with category navigation and product grid.
- Right-side order/cart summary on wide screens.
- Search and product availability indicators.
- Incoming order list/queue and order detail.
- Manual order entry.
- Payment initiation/status.
- Inventory adjustment entry with reason.

### Admin layout
- Sidebar navigation and top bar.
- Overview/report page.
- Product and category management.
- Product options/variants management.
- Tables and QR management.
- Staff management.
- Inventory and stock movement history.
- Cafe knowledge/settings management.
- Sales reports with date filters.

## 4. Routes
Implemented routes (`frontend/src/routes/AppRoutes.jsx`):
- `/login`
- `/qr/:token` — resolves a table QR token, creates a customer session, then redirects to `/menu/:slug`.
- `/menu/:slug` — public customer menu entry (`?qr=` also accepted); `/menu/:slug/status` shows order tracking/payment.
- `/mock-pay/:externalPaymentId` — dev-only mock gateway simulation page.
- `/cashier` → redirects to `/cashier/pos`; nested: `/cashier/pos`, `/cashier/orders`, `/cashier/orders/:orderId`, `/cashier/inventory`, `/cashier/reports` (weekly report). Accessible to `CASHIER` and `ADMIN`.
- `/admin` → redirects to `/admin/overview`; nested: `/admin/overview`, `/admin/orders`, `/admin/orders/:orderId`, `/admin/payments`, `/admin/products`, `/admin/categories`, `/admin/tables`, `/admin/staff`, `/admin/inventory`, `/admin/reports`, `/admin/knowledge`, `/admin/settings`. `ADMIN` only.
- `*` → not-found page.

Route names may be adjusted only if `API_CONTRACT.md` and frontend navigation are updated consistently. (The admin orders/payments and cashier reports routes plus `/mock-pay/:externalPaymentId` are additions made in Phases 3–5.)

## 5. Shared UI Components
Build reusable components where useful:
- Button, Input, Select, Textarea, Modal/Dialog, Drawer
- Badge/StatusBadge
- Card, Table, Tabs
- Sidebar, Header/Topbar, PageHeader
- Loading, EmptyState, ErrorState, ConfirmDialog
- ProductCard, CategoryNav, CartSummary
- Form field/error presentation

Do not over-abstract simple one-off elements.

## 6. Phase 1 Placeholder Requirements
- Initialize React + Vite + Tailwind + React Router + Lucide.
- Create reusable design tokens and basic components.
- Create separate Customer, Cashier, and Admin layouts.
- Add role-aware route scaffolding and placeholder pages.
- Build responsive navigation.
- Cashier placeholder should establish the POS visual structure: sidebar, category navigation, product grid, and order summary panel.
- Customer placeholder should establish mobile-first menu structure.
- Admin placeholder should establish SaaS dashboard structure.
- No real ordering, payment, AI, or backend integration in Phase 1.

## 7. Interaction and Accessibility
- Show clear loading, empty, success, and error states.
- Disable actions that cannot currently be performed.
- Use labels for form controls and keyboard-accessible controls.
- Confirm destructive actions.
- Do not rely on color alone to communicate order/payment status.
- Show currency in Indonesian Rupiah (IDR) by default; format consistently.
