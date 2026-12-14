import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from './lib/auth';
import { CropCartLoadingScreen } from './components/ui/CropCartLogo';

import { LandingPage } from './pages/public/LandingPage';
import {
  AboutPage,
  AiFeaturesPage,
  ContactPage,
  FaqPage,
  HowItWorksPage,
  PolicyPage,
} from './pages/public/InfoAndPolicyPages';
import { LoginPage, RegisterPage } from './pages/auth/AuthPages';
import {
  CategoriesPage,
  FarmerPublicProfilePage,
  FarmersListPage,
  MarketplacePage,
  ProductDetailPage,
} from './pages/marketplace/MarketplacePages';
import {
  BuyerBusinessHubPage,
  BuyerDashboardPage,
  BuyerOnboardingPage,
  BuyerOrdersPage,
  BuyerSavedPage,
  CartPage,
  CheckoutPage,
  PaymentResultPage,
} from './pages/buyer/BuyerPages';
import {
  FarmerAddEditProductPage,
  FarmerAiInsightsPage,
  FarmerDashboardPage,
  FarmerEarningsPage,
  FarmerInventoryPage,
  FarmerOnboardingPage,
  FarmerOrdersPage,
  FarmerProductsPage,
  FarmerVerificationPage,
} from './pages/farmer/FarmerPages';
import {
  AdminAuditLogsPage,
  AdminDashboardPage,
  AdminFinancePage,
  AdminModerationPage,
  AdminOrdersPage,
  AdminSettingsPage,
  AdminSupportPage,
  AdminUsersPage,
  AdminVerificationsPage,
} from './pages/admin/AdminPages';
import {
  AccountSettingsPage,
  MessagesPage,
  NotificationsPage,
  SupportAndDisputesPage,
} from './pages/shared/SharedWorkspacePages';

function RequireRole({
  roles,
  children,
}: {
  roles?: Array<'farmer' | 'buyer' | 'admin'>;
  children: React.ReactNode;
}) {
  const { user, loading } = useAuth();
  if (loading) return <CropCartLoadingScreen />;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) {
    const fallback =
      user.role === 'farmer'
        ? '/farmer/dashboard'
        : user.role === 'admin'
          ? '/admin/dashboard'
          : '/buyer/dashboard';
    return <Navigate to={fallback} replace />;
  }
  return <>{children}</>;
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        {/* Public Routes */}
        <Route path="/" element={<LandingPage />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="/how-it-works" element={<HowItWorksPage />} />
        <Route path="/ai-features" element={<AiFeaturesPage />} />
        <Route path="/faq" element={<FaqPage />} />
        <Route path="/contact" element={<ContactPage />} />
        <Route path="/policies/terms" element={<PolicyPage kind="terms" />} />
        <Route path="/policies/privacy" element={<PolicyPage kind="privacy" />} />
        <Route path="/policies/refund" element={<PolicyPage kind="refund" />} />
        <Route path="/policies/delivery" element={<PolicyPage kind="delivery" />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />

        {/* Marketplace Discovery */}
        <Route path="/marketplace" element={<MarketplacePage />} />
        <Route path="/categories" element={<CategoriesPage />} />
        <Route path="/products/:id" element={<ProductDetailPage />} />
        <Route path="/farmers" element={<FarmersListPage />} />
        <Route path="/farmers/:id" element={<FarmerPublicProfilePage />} />

        {/* Buyer Portal */}
        <Route path="/buyer/dashboard" element={<RequireRole roles={['buyer']}><BuyerDashboardPage /></RequireRole>} />
        <Route path="/buyer/onboarding" element={<RequireRole roles={['buyer']}><BuyerOnboardingPage /></RequireRole>} />
        <Route path="/buyer/profile" element={<RequireRole roles={['buyer']}><BuyerOnboardingPage /></RequireRole>} />
        <Route path="/buyer/business" element={<RequireRole roles={['buyer']}><BuyerBusinessHubPage /></RequireRole>} />
        <Route path="/cart" element={<RequireRole roles={['buyer']}><CartPage /></RequireRole>} />
        <Route path="/checkout" element={<RequireRole roles={['buyer']}><CheckoutPage /></RequireRole>} />
        <Route path="/payment-result" element={<RequireRole roles={['buyer']}><PaymentResultPage /></RequireRole>} />
        <Route path="/buyer/orders" element={<RequireRole roles={['buyer']}><BuyerOrdersPage /></RequireRole>} />
        <Route path="/buyer/saved" element={<RequireRole roles={['buyer']}><BuyerSavedPage /></RequireRole>} />
        <Route path="/buyer/messages" element={<RequireRole roles={['buyer']}><MessagesPage /></RequireRole>} />

        {/* Farmer Portal */}
        <Route path="/farmer/dashboard" element={<RequireRole roles={['farmer']}><FarmerDashboardPage /></RequireRole>} />
        <Route path="/farmer/onboarding" element={<RequireRole roles={['farmer']}><FarmerOnboardingPage /></RequireRole>} />
        <Route path="/farmer/profile" element={<RequireRole roles={['farmer']}><FarmerOnboardingPage /></RequireRole>} />
        <Route path="/farmer/verification" element={<RequireRole roles={['farmer']}><FarmerVerificationPage /></RequireRole>} />
        <Route path="/farmer/products" element={<RequireRole roles={['farmer']}><FarmerProductsPage /></RequireRole>} />
        <Route path="/farmer/products/new" element={<RequireRole roles={['farmer']}><FarmerAddEditProductPage /></RequireRole>} />
        <Route path="/farmer/products/:id/edit" element={<RequireRole roles={['farmer']}><FarmerAddEditProductPage /></RequireRole>} />
        <Route path="/farmer/orders" element={<RequireRole roles={['farmer']}><FarmerOrdersPage /></RequireRole>} />
        <Route path="/farmer/inventory" element={<RequireRole roles={['farmer']}><FarmerInventoryPage /></RequireRole>} />
        <Route path="/farmer/earnings" element={<RequireRole roles={['farmer']}><FarmerEarningsPage /></RequireRole>} />
        <Route path="/farmer/ai-insights" element={<RequireRole roles={['farmer']}><FarmerAiInsightsPage /></RequireRole>} />
        <Route path="/farmer/messages" element={<RequireRole roles={['farmer']}><MessagesPage /></RequireRole>} />

        {/* Admin Portal */}
        <Route path="/admin/dashboard" element={<RequireRole roles={['admin']}><AdminDashboardPage /></RequireRole>} />
        <Route path="/admin/verifications" element={<RequireRole roles={['admin']}><AdminVerificationsPage /></RequireRole>} />
        <Route path="/admin/users" element={<RequireRole roles={['admin']}><AdminUsersPage /></RequireRole>} />
        <Route path="/admin/moderation" element={<RequireRole roles={['admin']}><AdminModerationPage /></RequireRole>} />
        <Route path="/admin/orders" element={<RequireRole roles={['admin']}><AdminOrdersPage /></RequireRole>} />
        <Route path="/admin/finance" element={<RequireRole roles={['admin']}><AdminFinancePage /></RequireRole>} />
        <Route path="/admin/support" element={<RequireRole roles={['admin']}><AdminSupportPage /></RequireRole>} />
        <Route path="/admin/settings" element={<RequireRole roles={['admin']}><AdminSettingsPage /></RequireRole>} />
        <Route path="/admin/audit-logs" element={<RequireRole roles={['admin']}><AdminAuditLogsPage /></RequireRole>} />

        {/* Shared Authenticated Pages */}
        <Route path="/notifications" element={<RequireRole><NotificationsPage /></RequireRole>} />
        <Route path="/support" element={<RequireRole><SupportAndDisputesPage /></RequireRole>} />
        <Route path="/settings" element={<RequireRole><AccountSettingsPage /></RequireRole>} />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
