import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  ArrowRight,
  CheckCircle2,
  Leaf,
  MapPin,
  Search,
  ShieldCheck,
  ShoppingCart,
  Sparkles,
  TrendingUp,
  Truck,
} from 'lucide-react';
import { api } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { MainLayout } from '../../components/layout/AppShells';
import { ProductCard, ProductItem } from '../../components/ui/ProductCard';
import { Badge, Button, Card, Skeleton } from '../../components/ui/Primitives';

export function LandingPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [searchTerm, setSearchTerm] = useState('');

  const { data: categories } = useQuery({
    queryKey: ['categories'],
    queryFn: () => api.get<any[]>('/marketplace/categories'),
  });

  const { data: productsRes, isLoading } = useQuery({
    queryKey: ['featured-products'],
    queryFn: () => api.get<{ items: ProductItem[] }>('/marketplace/products?page_size=8&sort=popular'),
  });

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    navigate(searchTerm.trim() ? `/marketplace?q=${encodeURIComponent(searchTerm.trim())}` : '/marketplace');
  };

  return (
    <MainLayout>
      {/* Hero Section */}
      <section className="relative overflow-hidden bg-gradient-to-br from-cc-primary via-cc-primary to-cc-primary-dark text-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-14 md:py-20 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-7 space-y-6">
            <Badge tone="yellow" className="bg-cc-accent/20 text-cc-accent border-cc-accent/40">
              <Leaf className="w-3.5 h-3.5" />
              Empowering Farmers. Connecting Communities.
            </Badge>
            <h1 className="font-display text-3xl sm:text-5xl font-extrabold tracking-tight leading-[1.12]">
              Fresh from Farms. <span className="text-cc-accent">Direct to You.</span>
            </h1>
            <p className="text-base sm:text-lg text-white/85 max-w-2xl leading-relaxed">
              CropCart connects Indian farmers directly with households, restaurants, and retailers—with transparent INR pricing, farm-level traceability, and explainable AI quality and pricing tools.
            </p>

            <form onSubmit={handleSearch} className="flex flex-col sm:flex-row gap-2.5 max-w-xl">
              <div className="relative flex-1">
                <Search className="w-5 h-5 text-cc-muted absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="search"
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  placeholder="Search Nashik tomatoes, mangoes, basmati rice..."
                  className="w-full h-12 pl-11 pr-4 rounded-xl text-cc-text bg-white text-sm focus:outline-none focus:ring-2 focus:ring-cc-accent"
                />
              </div>
              <Button type="submit" variant="accent" size="lg" className="shrink-0">
                Explore Produce
                <ArrowRight className="w-4 h-4" />
              </Button>
            </form>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link
                to={user?.role === 'farmer' ? '/farmer/dashboard' : '/login?role=farmer&next=/farmer/dashboard'}
                className="min-h-[44px] px-4 rounded-xl bg-white text-cc-primary hover:bg-cc-soft text-sm font-bold inline-flex items-center gap-2 transition-colors shadow-sm"
              >
                Farmer Dashboard
              </Link>
              <Link
                to="/register?role=farmer"
                className="min-h-[44px] px-4 rounded-xl border border-white/30 bg-white/10 hover:bg-white/20 text-sm font-semibold inline-flex items-center gap-2 transition-colors"
              >
                Sell Your Harvest
              </Link>
              <Link
                to="/register?role=buyer"
                className="min-h-[44px] px-4 rounded-xl border border-white/30 bg-white/10 hover:bg-white/20 text-sm font-semibold inline-flex items-center gap-2 transition-colors"
              >
                Shop as Consumer / Business
              </Link>
            </div>
          </div>

          {/* Right Highlight Panel */}
          <div className="lg:col-span-5">
            <div className="bg-white/10 backdrop-blur-sm border border-white/20 rounded-2xl p-6 space-y-4">
              <div className="flex items-center justify-between border-b border-white/15 pb-3">
                <span className="font-display font-bold text-base">Why CropCart</span>
                <span className="text-xs px-2.5 py-0.5 rounded-full bg-cc-accent text-cc-text font-bold">
                  India Direct
                </span>
              </div>
              <div className="space-y-3.5 text-sm">
                <div className="flex items-start gap-3">
                  <ShieldCheck className="w-5 h-5 text-cc-accent shrink-0 mt-0.5" />
                  <div>
                    <div className="font-semibold">Honest Farmer Verification</div>
                    <div className="text-white/75 text-xs">Admin-reviewed farm records with clear verification badges.</div>
                  </div>
                </div>
                <div className="flex items-start gap-3">
                  <ShoppingCart className="w-5 h-5 text-cc-accent shrink-0 mt-0.5" />
                  <div>
                    <div className="font-semibold">One Cart, Multiple Farmers</div>
                    <div className="text-white/75 text-xs">Buy from different farms in one checkout with automatic split seller orders.</div>
                  </div>
                </div>
                <div className="flex items-start gap-3">
                  <Sparkles className="w-5 h-5 text-cc-accent shrink-0 mt-0.5" />
                  <div>
                    <div className="font-semibold">Explainable AI Assistance</div>
                    <div className="text-white/75 text-xs">Visual produce grading, regional pricing bands, and demand signals.</div>
                  </div>
                </div>
                <div className="flex items-start gap-3">
                  <Truck className="w-5 h-5 text-cc-accent shrink-0 mt-0.5" />
                  <div>
                    <div className="font-semibold">PIN-Code Delivery or Farm Pickup</div>
                    <div className="text-white/75 text-xs">Transparent delivery fees shown before order confirmation.</div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Categories Strip */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 pt-12">
        <div className="flex items-center justify-between mb-5">
          <div>
            <h2 className="font-display text-2xl font-extrabold text-cc-text">Shop by Category</h2>
            <p className="text-sm text-cc-muted">Direct harvests across India’s key agricultural belts</p>
          </div>
          <Link to="/categories" className="text-sm font-semibold text-cc-primary hover:underline inline-flex items-center gap-1">
            All categories <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {(categories || []).map((cat) => (
            <Link
              key={cat.id}
              to={`/marketplace?category=${cat.slug}`}
              className="bg-white rounded-2xl border border-cc-border p-4 hover:border-cc-secondary hover:shadow-card transition-all flex flex-col justify-between min-h-[104px]"
            >
              <span className="w-9 h-9 rounded-xl bg-cc-soft text-cc-primary flex items-center justify-center">
                <Leaf className="w-4 h-4" />
              </span>
              <div className="mt-3">
                <div className="font-display font-bold text-sm text-cc-text">{cat.name}</div>
                <div className="text-xs text-cc-muted line-clamp-1 mt-0.5">{cat.description}</div>
              </div>
            </Link>
          ))}
        </div>
      </section>

      {/* Featured Produce */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 pt-14">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h2 className="font-display text-2xl font-extrabold text-cc-text">Fresh Farm Arrivals</h2>
            <p className="text-sm text-cc-muted">Transparent prices set directly by farmers (INR)</p>
          </div>
          <Link to="/marketplace" className="text-sm font-semibold text-cc-primary hover:underline inline-flex items-center gap-1">
            Browse all <ArrowRight className="w-4 h-4" />
          </Link>
        </div>

        {isLoading ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {Array.from({ length: 4 }).map((_, i) => (
              <Card key={i} className="p-4 space-y-3">
                <Skeleton className="aspect-[4/3]" />
                <Skeleton className="h-5 w-3/4" />
                <Skeleton className="h-4 w-1/2" />
              </Card>
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {(productsRes?.items || []).map((p) => (
              <ProductCard key={p.id} product={p} />
            ))}
          </div>
        )}
      </section>

      {/* How CropCart Works */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 pt-16">
        <Card className="p-6 sm:p-10 bg-white">
          <div className="max-w-2xl">
            <span className="text-xs font-bold uppercase tracking-wider text-cc-secondary">Built for Clarity</span>
            <h2 className="font-display text-2xl sm:text-3xl font-extrabold text-cc-text mt-1">
              From harvest to doorstep in three transparent steps
            </h2>
          </div>
          <div className="mt-8 grid grid-cols-1 md:grid-cols-3 gap-6">
            {[
              {
                icon: CheckCircle2,
                title: '1. Farmers list & grade produce',
                desc: 'Farmers upload photos, run CropCart’s prototype visual grader, check pricing bands, and set exact stock and delivery PINs.',
              },
              {
                icon: MapPin,
                title: '2. Buyers compare & checkout together',
                desc: 'Households and restaurants compare farmers side-by-side by matching unit, then buy from multiple farms in one cart.',
              },
              {
                icon: TrendingUp,
                title: '3. Tracked fulfilment & payouts',
                desc: 'Each farmer receives their own order timeline while buyers track preparation, pickup, or delivery in real time.',
              },
            ].map((step) => (
              <div key={step.title} className="p-5 rounded-2xl bg-cc-bg border border-cc-border">
                <div className="w-10 h-10 rounded-xl bg-cc-primary text-white flex items-center justify-center mb-4">
                  <step.icon className="w-5 h-5" />
                </div>
                <h3 className="font-display font-bold text-base text-cc-text">{step.title}</h3>
                <p className="mt-2 text-sm text-cc-muted leading-relaxed">{step.desc}</p>
              </div>
            ))}
          </div>
        </Card>
      </section>
    </MainLayout>
  );
}
