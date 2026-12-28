import React, { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Bell,
  Bot,
  Briefcase,
  CheckCircle2,
  Compass,
  FolderKanban,
  Heart,
  HelpCircle,
  Home,
  IndianRupee,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Package,
  PlusCircle,
  Scale,
  Search,
  Settings,
  Shield,
  ShoppingBag,
  ShoppingCart,
  Sparkles,
  Tag,
  User as UserIcon,
  Users,
  Warehouse,
  X,
} from 'lucide-react';
import { api } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { CropCartLogo } from '../ui/CropCartLogo';
import { AssistantDrawer } from '../ai/AssistantDrawer';

function useCartCount() {
  const { user } = useAuth();
  const { data } = useQuery({
    queryKey: ['cart'],
    queryFn: () => api.get<{ item_count: number }>('/cart'),
    enabled: user?.role === 'buyer',
  });
  return data?.item_count || 0;
}

function useUnreadNotifs() {
  const { user } = useAuth();
  const { data } = useQuery({
    queryKey: ['notifications'],
    queryFn: () => api.get<{ unread_count: number }>('/notifications'),
    enabled: Boolean(user),
    refetchInterval: 30000,
  });
  return data?.unread_count || 0;
}

export function PublicFooter() {
  return (
    <footer className="bg-cc-primary text-white mt-16 border-t border-cc-primary-dark">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-12 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-8">
        <div>
          <CropCartLogo variant="light" />
          <p className="mt-3 text-sm text-white/80 leading-relaxed">
            "Fresh from Farms. Direct to You." — Empowering Farmers. Connecting Communities.
          </p>
        </div>
        <div>
          <h3 className="font-display text-sm font-bold uppercase tracking-wider text-cc-accent">Marketplace</h3>
          <ul className="mt-3 space-y-2 text-sm text-white/85">
            <li><Link to="/marketplace" className="hover:text-white">Browse Produce</Link></li>
            <li><Link to="/categories" className="hover:text-white">Categories</Link></li>
            <li><Link to="/farmers" className="hover:text-white">Verified Farmers</Link></li>
            <li><Link to="/ai-features" className="hover:text-white">AI Intelligence</Link></li>
          </ul>
        </div>
        <div>
          <h3 className="font-display text-sm font-bold uppercase tracking-wider text-cc-accent">Company</h3>
          <ul className="mt-3 space-y-2 text-sm text-white/85">
            <li><Link to="/about" className="hover:text-white">About CropCart</Link></li>
            <li><Link to="/how-it-works" className="hover:text-white">How It Works</Link></li>
            <li><Link to="/faq" className="hover:text-white">FAQ</Link></li>
            <li><Link to="/contact" className="hover:text-white">Contact</Link></li>
          </ul>
        </div>
        <div>
          <h3 className="font-display text-sm font-bold uppercase tracking-wider text-cc-accent">Policies</h3>
          <ul className="mt-3 space-y-2 text-sm text-white/85">
            <li><Link to="/policies/terms" className="hover:text-white">Terms & Conditions</Link></li>
            <li><Link to="/policies/privacy" className="hover:text-white">Privacy Policy</Link></li>
            <li><Link to="/policies/refund" className="hover:text-white">Refund Policy</Link></li>
            <li><Link to="/policies/delivery" className="hover:text-white">Delivery Policy</Link></li>
          </ul>
        </div>
      </div>
      <div className="border-t border-white/15 py-4 px-4 text-center text-xs text-white/75">
        © {new Date().getFullYear()} CropCart India. Built for transparent direct-from-farm commerce.
      </div>
    </footer>
  );
}

export function MainLayout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [searchQ, setSearchQ] = useState('');
  const [mobileMenu, setMobileMenu] = useState(false);
  const [assistantOpen, setAssistantOpen] = useState(false);
  const cartCount = useCartCount();
  const unreadNotifs = useUnreadNotifs();

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    navigate(searchQ.trim() ? `/marketplace?q=${encodeURIComponent(searchQ.trim())}` : '/marketplace');
  };

  const dashboardPath =
    user?.role === 'farmer'
      ? '/farmer/dashboard'
      : user?.role === 'admin'
        ? '/admin/dashboard'
        : '/buyer/dashboard';

  return (
    <div className="min-h-screen flex flex-col bg-cc-bg">
      <header className="sticky top-0 z-40 bg-white/95 backdrop-blur border-b border-cc-border">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-3">
          <Link to="/" className="shrink-0">
            <CropCartLogo variant="wordmark" />
          </Link>

          <form onSubmit={handleSearch} className="hidden md:flex flex-1 max-w-md mx-4">
            <div className="relative w-full">
              <Search className="w-4 h-4 text-cc-muted absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="search"
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                placeholder="Search tomatoes, mangoes, Nashik farmers..."
                aria-label="Search agricultural produce"
                className="w-full h-11 pl-10 pr-4 rounded-xl border border-cc-border bg-cc-bg text-sm focus:outline-none focus:ring-2 focus:ring-cc-primary"
              />
            </div>
          </form>

          <nav className="hidden lg:flex items-center gap-1 text-sm font-medium text-cc-text">
            <NavLink to="/marketplace" className={({ isActive }) => `px-3 py-2 rounded-xl ${isActive ? 'bg-cc-soft text-cc-primary font-semibold' : 'hover:bg-cc-soft'}`}>Explore</NavLink>
            <NavLink to="/categories" className={({ isActive }) => `px-3 py-2 rounded-xl ${isActive ? 'bg-cc-soft text-cc-primary font-semibold' : 'hover:bg-cc-soft'}`}>Categories</NavLink>
            <NavLink to="/farmers" className={({ isActive }) => `px-3 py-2 rounded-xl ${isActive ? 'bg-cc-soft text-cc-primary font-semibold' : 'hover:bg-cc-soft'}`}>Farmers</NavLink>
            <NavLink to="/ai-features" className={({ isActive }) => `px-3 py-2 rounded-xl ${isActive ? 'bg-cc-soft text-cc-primary font-semibold' : 'hover:bg-cc-soft'}`}>AI</NavLink>
            <NavLink
              to={user?.role === 'farmer' ? '/farmer/dashboard' : '/login?role=farmer&next=/farmer/dashboard'}
              className={({ isActive }) => `px-3 py-2 rounded-xl ${isActive ? 'bg-cc-soft text-cc-primary font-semibold' : 'hover:bg-cc-soft'}`}
            >
              Farmer Dashboard
            </NavLink>
          </nav>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setAssistantOpen(true)}
              aria-label="Open CropCart AI Assistant"
              className="min-h-[44px] px-3 rounded-xl bg-cc-soft text-cc-primary hover:bg-cc-secondary/20 text-xs font-semibold inline-flex items-center gap-1.5"
            >
              <Bot className="w-4 h-4" />
              <span className="hidden sm:inline">CropCart AI</span>
            </button>

            {user?.role === 'buyer' && (
              <Link
                to="/cart"
                aria-label={`Shopping cart (${cartCount} items)`}
                className="relative min-w-[44px] min-h-[44px] px-3 rounded-xl border border-cc-border bg-white hover:bg-cc-soft inline-flex items-center justify-center gap-1.5 text-sm font-semibold"
              >
                <ShoppingCart className="w-4 h-4 text-cc-primary" />
                <span className="hidden sm:inline">Cart</span>
                {cartCount > 0 && (
                  <span className="px-1.5 py-0.5 text-[11px] font-bold rounded-full bg-cc-accent text-cc-text">
                    {cartCount}
                  </span>
                )}
              </Link>
            )}

            {user ? (
              <div className="hidden md:flex items-center gap-2">
                <Link
                  to="/notifications"
                  aria-label="Notifications"
                  className="relative min-w-[44px] min-h-[44px] rounded-xl border border-cc-border flex items-center justify-center hover:bg-cc-soft"
                >
                  <Bell className="w-4 h-4" />
                  {unreadNotifs > 0 && (
                    <span className="absolute -top-1 -right-1 w-5 h-5 rounded-full bg-red-600 text-white text-[10px] font-bold flex items-center justify-center">
                      {unreadNotifs}
                    </span>
                  )}
                </Link>
                <Link
                  to={dashboardPath}
                  className="min-h-[44px] px-3.5 rounded-xl bg-cc-primary text-white text-sm font-semibold inline-flex items-center gap-1.5 hover:bg-cc-primary-dark"
                >
                  <LayoutDashboard className="w-4 h-4" />
                  <span>{user.role === 'farmer' ? 'Farmer Studio' : user.role === 'admin' ? 'Admin' : 'My Account'}</span>
                </Link>
                <button
                  type="button"
                  onClick={() => {
                    logout();
                    navigate('/');
                  }}
                  aria-label="Sign out"
                  className="min-w-[44px] min-h-[44px] rounded-xl border border-cc-border flex items-center justify-center text-cc-muted hover:text-red-600 hover:bg-red-50"
                >
                  <LogOut className="w-4 h-4" />
                </button>
              </div>
            ) : (
              <div className="hidden md:flex items-center gap-2">
                <Link
                  to="/login"
                  className="min-h-[44px] px-4 rounded-xl border border-cc-border text-sm font-semibold inline-flex items-center hover:bg-cc-soft"
                >
                  Log in
                </Link>
                <Link
                  to="/register"
                  className="min-h-[44px] px-4 rounded-xl bg-cc-primary text-white text-sm font-semibold inline-flex items-center hover:bg-cc-primary-dark"
                >
                  Get Started
                </Link>
              </div>
            )}

            <button
              type="button"
              onClick={() => setMobileMenu((v) => !v)}
              aria-label="Toggle navigation menu"
              className="lg:hidden min-w-[44px] min-h-[44px] rounded-xl border border-cc-border flex items-center justify-center"
            >
              {mobileMenu ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Mobile search & drawer */}
        {mobileMenu && (
          <div className="lg:hidden border-t border-cc-border bg-white px-4 py-4 space-y-3">
            <form onSubmit={handleSearch}>
              <input
                type="search"
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                placeholder="Search produce or location..."
                className="w-full h-11 px-3.5 rounded-xl border border-cc-border bg-cc-bg text-sm"
              />
            </form>
            <div className="grid grid-cols-2 gap-2 text-sm font-medium">
              <Link to="/marketplace" onClick={() => setMobileMenu(false)} className="px-3 py-2.5 rounded-xl bg-cc-soft">Explore</Link>
              <Link to="/categories" onClick={() => setMobileMenu(false)} className="px-3 py-2.5 rounded-xl bg-cc-soft">Categories</Link>
              <Link to="/farmers" onClick={() => setMobileMenu(false)} className="px-3 py-2.5 rounded-xl bg-cc-soft">Farmers</Link>
              <Link to="/ai-features" onClick={() => setMobileMenu(false)} className="px-3 py-2.5 rounded-xl bg-cc-soft">AI Features</Link>
              <Link
                to={user?.role === 'farmer' ? '/farmer/dashboard' : '/login?role=farmer&next=/farmer/dashboard'}
                onClick={() => setMobileMenu(false)}
                className="col-span-2 px-3 py-2.5 rounded-xl bg-cc-soft text-cc-primary font-semibold"
              >
                Farmer Dashboard
              </Link>
              {user ? (
                <>
                  <Link to={dashboardPath} onClick={() => setMobileMenu(false)} className="px-3 py-2.5 rounded-xl bg-cc-primary text-white font-semibold">Dashboard</Link>
                  <button
                    type="button"
                    onClick={() => {
                      logout();
                      setMobileMenu(false);
                      navigate('/');
                    }}
                    className="px-3 py-2.5 rounded-xl border border-red-200 text-red-700 text-left"
                  >
                    Sign Out
                  </button>
                </>
              ) : (
                <>
                  <Link to="/login" onClick={() => setMobileMenu(false)} className="px-3 py-2.5 rounded-xl border border-cc-border text-center">Log in</Link>
                  <Link to="/register" onClick={() => setMobileMenu(false)} className="px-3 py-2.5 rounded-xl bg-cc-primary text-white text-center font-semibold">Register</Link>
                </>
              )}
            </div>
          </div>
        )}
      </header>

      <main className="flex-1 pb-20 md:pb-0">{children}</main>

      {/* Buyer mobile bottom nav when signed in as buyer */}
      {user?.role === 'buyer' && (
        <nav
          aria-label="Buyer mobile navigation"
          className="md:hidden fixed bottom-0 inset-x-0 z-40 bg-white border-t border-cc-border grid grid-cols-5 h-16 px-1"
        >
          {[
            { to: '/buyer/dashboard', label: 'Home', icon: Home },
            { to: '/marketplace', label: 'Explore', icon: Compass },
            { to: '/cart', label: `Cart${cartCount ? ` (${cartCount})` : ''}`, icon: ShoppingCart },
            { to: '/buyer/orders', label: 'Orders', icon: ShoppingBag },
            { to: '/buyer/profile', label: 'Profile', icon: UserIcon },
          ].map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center gap-0.5 text-[11px] font-medium ${
                  isActive ? 'text-cc-primary font-semibold' : 'text-cc-muted'
                }`
              }
            >
              <item.icon className="w-5 h-5" />
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>
      )}

      <PublicFooter />
      <AssistantDrawer open={assistantOpen} onClose={() => setAssistantOpen(false)} />
    </div>
  );
}

export function PortalLayout({
  role,
  title,
  children,
}: {
  role: 'buyer' | 'farmer' | 'admin';
  title: string;
  children: React.ReactNode;
}) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [assistantOpen, setAssistantOpen] = useState(false);
  const cartCount = useCartCount();
  const unreadNotifs = useUnreadNotifs();

  const buyerNav = [
    { to: '/buyer/dashboard', label: 'Home', icon: Home },
    { to: '/marketplace', label: 'Explore Produce', icon: Compass },
    { to: '/categories', label: 'Categories', icon: Tag },
    { to: '/cart', label: `Shopping Cart${cartCount ? ` (${cartCount})` : ''}`, icon: ShoppingCart },
    { to: '/buyer/orders', label: 'My Orders', icon: ShoppingBag },
    { to: '/buyer/saved', label: 'Saved Items', icon: Heart },
    ...(user?.buyer_type === 'business' ? [{ to: '/buyer/business', label: 'Business Hub', icon: Briefcase }] : []),
    { to: '/buyer/messages', label: 'Messages', icon: MessageSquare },
    { to: '/notifications', label: `Notifications${unreadNotifs ? ` (${unreadNotifs})` : ''}`, icon: Bell },
    { to: '/support', label: 'Support & Disputes', icon: HelpCircle },
    { to: '/buyer/profile', label: 'Profile & Settings', icon: UserIcon },
  ];

  const farmerNav = [
    { to: '/farmer/dashboard', label: 'Home', icon: Home },
    { to: '/farmer/products', label: 'My Products', icon: Package },
    { to: '/farmer/products/new', label: 'Add Product', icon: PlusCircle },
    { to: '/farmer/orders', label: 'Orders', icon: ShoppingBag },
    { to: '/farmer/inventory', label: 'Inventory', icon: Warehouse },
    { to: '/farmer/earnings', label: 'Earnings', icon: IndianRupee },
    { to: '/farmer/ai-insights', label: 'AI Insights', icon: Sparkles },
    { to: '/farmer/verification', label: 'Verification', icon: CheckCircle2 },
    { to: '/farmer/messages', label: 'Messages', icon: MessageSquare },
    { to: '/notifications', label: `Notifications${unreadNotifs ? ` (${unreadNotifs})` : ''}`, icon: Bell },
    { to: '/farmer/profile', label: 'Profile & Farm', icon: UserIcon },
  ];

  const adminNav = [
    { to: '/admin/dashboard', label: 'Analytics Overview', icon: LayoutDashboard },
    { to: '/admin/verifications', label: 'Farmer Verification', icon: CheckCircle2 },
    { to: '/admin/users', label: 'Buyers & Users', icon: Users },
    { to: '/admin/moderation', label: 'Products & Categories', icon: FolderKanban },
    { to: '/admin/orders', label: 'Orders & Fulfilment', icon: ShoppingBag },
    { to: '/admin/finance', label: 'Payments, Refunds & Payouts', icon: IndianRupee },
    { to: '/admin/support', label: 'Support & Disputes', icon: Scale },
    { to: '/admin/settings', label: 'Commissions & Settings', icon: Settings },
    { to: '/admin/audit-logs', label: 'Audit Logs', icon: Shield },
  ];

  const navItems = role === 'farmer' ? farmerNav : role === 'admin' ? adminNav : buyerNav;

  return (
    <div className="min-h-screen bg-cc-bg flex flex-col md:flex-row">
      {/* Mobile Header */}
      <header className="md:hidden sticky top-0 z-40 bg-white border-b border-cc-border px-4 h-14 flex items-center justify-between">
        <Link to="/">
          <CropCartLogo variant="compact" />
        </Link>
        <span className="font-display font-bold text-sm text-cc-text truncate mx-2">{title}</span>
        <div className="flex items-center gap-1.5">
          {role !== 'admin' && (
            <button
              type="button"
              onClick={() => setAssistantOpen(true)}
              aria-label="CropCart AI Assistant"
              className="min-w-[40px] min-h-[40px] rounded-xl bg-cc-soft text-cc-primary flex items-center justify-center"
            >
              <Bot className="w-4 h-4" />
            </button>
          )}
          <button
            type="button"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open menu"
            className="min-w-[40px] min-h-[40px] rounded-xl border border-cc-border flex items-center justify-center"
          >
            <Menu className="w-5 h-5" />
          </button>
        </div>
      </header>

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 w-64 bg-white border-r border-cc-border flex flex-col transition-transform md:static md:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="p-4 border-b border-cc-border flex items-center justify-between">
          <Link to="/" onClick={() => setSidebarOpen(false)}>
            <CropCartLogo variant="wordmark" />
          </Link>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close sidebar"
            className="md:hidden p-1.5 rounded-lg text-cc-muted hover:bg-cc-soft"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="px-4 py-3 border-b border-cc-border bg-cc-soft/50">
          <div className="text-xs font-semibold uppercase tracking-wider text-cc-secondary">
            {role === 'farmer' ? 'Farmer Workspace' : role === 'admin' ? 'Admin Console' : user?.buyer_type === 'business' ? 'Business Buyer' : 'Consumer Account'}
          </div>
          <div className="text-sm font-bold text-cc-text truncate mt-0.5">{user?.full_name}</div>
        </div>

        <nav className="flex-1 overflow-y-auto p-3 space-y-1" aria-label={`${role} portal navigation`}>
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-colors min-h-[44px] ${
                  isActive
                    ? 'bg-cc-primary text-white shadow-sm font-semibold'
                    : 'text-cc-text hover:bg-cc-soft'
                }`
              }
            >
              <item.icon className="w-4 h-4 shrink-0" />
              <span className="truncate">{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="p-3 border-t border-cc-border space-y-2">
          {role !== 'admin' && (
            <button
              type="button"
              onClick={() => setAssistantOpen(true)}
              className="w-full min-h-[44px] px-3.5 rounded-xl bg-cc-soft text-cc-primary font-semibold text-sm flex items-center gap-2 hover:bg-cc-secondary/20"
            >
              <Bot className="w-4 h-4" />
              <span>Ask CropCart AI</span>
            </button>
          )}
          <button
            type="button"
            onClick={() => {
              logout();
              navigate('/login');
            }}
            className="w-full min-h-[44px] px-3.5 rounded-xl border border-cc-border text-sm font-semibold text-cc-muted hover:text-red-600 hover:bg-red-50 flex items-center gap-2"
          >
            <LogOut className="w-4 h-4" />
            <span>Sign Out</span>
          </button>
        </div>
      </aside>

      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/35 md:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      <div className="flex-1 min-w-0 flex flex-col">
        <div className="hidden md:flex h-16 bg-white border-b border-cc-border px-6 items-center justify-between">
          <h1 className="font-display text-lg font-bold text-cc-text">{title}</h1>
          <div className="flex items-center gap-3">
            <Link to="/marketplace" className="text-sm font-medium text-cc-primary hover:underline">
              View Live Marketplace
            </Link>
            <Link
              to="/notifications"
              className="relative min-w-[40px] min-h-[40px] rounded-xl border border-cc-border flex items-center justify-center hover:bg-cc-soft"
              aria-label="Notifications"
            >
              <Bell className="w-4 h-4" />
              {unreadNotifs > 0 && (
                <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-red-600 text-white text-[10px] font-bold flex items-center justify-center">
                  {unreadNotifs}
                </span>
              )}
            </Link>
          </div>
        </div>

        <main className="flex-1 p-4 sm:p-6 pb-24 md:pb-8 max-w-7xl w-full mx-auto">{children}</main>
      </div>

      {/* Farmer Mobile Bottom Navigation */}
      {role === 'farmer' && (
        <nav
          aria-label="Farmer mobile quick navigation"
          className="md:hidden fixed bottom-0 inset-x-0 z-40 bg-white border-t border-cc-border grid grid-cols-5 h-16 px-1"
        >
          {[
            { to: '/farmer/dashboard', label: 'Home', icon: Home },
            { to: '/farmer/products', label: 'Products', icon: Package },
            { to: '/farmer/products/new', label: 'Add', icon: PlusCircle },
            { to: '/farmer/orders', label: 'Orders', icon: ShoppingBag },
            { to: '/farmer/earnings', label: 'Earnings', icon: IndianRupee },
          ].map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center gap-0.5 text-[11px] font-medium ${
                  isActive ? 'text-cc-primary font-semibold' : 'text-cc-muted'
                }`
              }
            >
              <item.icon className="w-5 h-5" />
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>
      )}

      <AssistantDrawer open={assistantOpen} onClose={() => setAssistantOpen(false)} />
    </div>
  );
}
