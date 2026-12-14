import React, { useMemo, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  CheckCircle2,
  GitCompare,
  Heart,
  MapPin,
  MessageSquare,
  RotateCcw,
  Search,
  ShieldCheck,
  ShoppingCart,
  SlidersHorizontal,
  Sparkles,
  Star,
  Truck,
} from 'lucide-react';
import { api } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { formatINRCompact, formatISTDate, formatQty } from '../../lib/format';
import { MainLayout } from '../../components/layout/AppShells';
import { ProductCard, ProductItem } from '../../components/ui/ProductCard';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  GradeBadge,
  Modal,
  Skeleton,
  StatusBadge,
} from '../../components/ui/Primitives';
import { useToast } from '../../components/ui/Toast';

export function MarketplacePage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { user } = useAuth();
  const { showToast } = useToast();
  const qc = useQueryClient();
  const navigate = useNavigate();

  const [q, setQ] = useState(searchParams.get('q') || '');
  const [category, setCategory] = useState(searchParams.get('category') || '');
  const [grade, setGrade] = useState(searchParams.get('grade') || '');
  const [stateFilter, setStateFilter] = useState('');
  const [pincode, setPincode] = useState('');
  const [minPrice, setMinPrice] = useState('');
  const [maxPrice, setMaxPrice] = useState('');
  const [verifiedOnly, setVerifiedOnly] = useState(false);
  const [bulkOnly, setBulkOnly] = useState(false);
  const [sort, setSort] = useState('newest');
  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [compareOpen, setCompareOpen] = useState(false);
  const [matchOpen, setMatchOpen] = useState(false);

  const queryString = useMemo(() => {
    const p = new URLSearchParams();
    if (q.trim()) p.set('q', q.trim());
    if (category) p.set('category', category);
    if (grade) p.set('grade', grade);
    if (stateFilter.trim()) p.set('state', stateFilter.trim());
    if (pincode.trim()) p.set('pincode', pincode.trim());
    if (minPrice) p.set('min_price', minPrice);
    if (maxPrice) p.set('max_price', maxPrice);
    if (verifiedOnly) p.set('verified_only', 'true');
    if (bulkOnly) p.set('bulk_only', 'true');
    p.set('sort', sort);
    return p.toString();
  }, [q, category, grade, stateFilter, pincode, minPrice, maxPrice, verifiedOnly, bulkOnly, sort]);

  const { data: categories } = useQuery({
    queryKey: ['categories'],
    queryFn: () => api.get<any[]>('/marketplace/categories'),
  });

  const { data: productsRes, isLoading, error, refetch } = useQuery({
    queryKey: ['marketplace-products', queryString],
    queryFn: () => api.get<{ total: number; items: ProductItem[] }>(`/marketplace/products?${queryString}`),
  });

  const { data: compareData } = useQuery({
    queryKey: ['compare-products', compareIds.join(',')],
    queryFn: () => api.get<{ unit_comparison_notice: string; groups_by_unit: Record<string, ProductItem[]> }>(`/marketplace/products/compare?ids=${compareIds.join(',')}`),
    enabled: compareOpen && compareIds.length >= 2,
  });

  const { data: matchData, isFetching: matchLoading } = useQuery({
    queryKey: ['ai-match', q, pincode, grade],
    queryFn: () =>
      api.post<{ methodology: string; recommendations: any[] }>('/ai/matching/recommend', {
        crop_query: q.trim() || undefined,
        pincode: pincode.trim() || undefined,
        preferred_grade: grade || undefined,
      }),
    enabled: matchOpen,
  });

  const addToCartMut = useMutation({
    mutationFn: (product: ProductItem) =>
      api.post('/cart/items', {
        product_id: product.id,
        quantity: Number(product.min_order_qty) || 1,
        fulfilment_preference: product.delivery_available ? 'delivery' : 'pickup',
      }),
    onSuccess: (_res, product) => {
      qc.invalidateQueries({ queryKey: ['cart'] });
      showToast(`Added ${product.name} to your cart`, 'success');
    },
    onError: (err: any) => showToast(err.message || 'Unable to add item', 'error'),
  });

  const handleAddToCart = (product: ProductItem) => {
    if (!user) {
      showToast('Please sign in as a buyer to add produce to your cart.', 'info');
      navigate('/login');
      return;
    }
    if (user.role !== 'buyer') {
      showToast('Switch to a buyer account to place orders.', 'info');
      return;
    }
    addToCartMut.mutate(product);
  };

  const resetFilters = () => {
    setQ('');
    setCategory('');
    setGrade('');
    setStateFilter('');
    setPincode('');
    setMinPrice('');
    setMaxPrice('');
    setVerifiedOnly(false);
    setBulkOnly(false);
    setSort('newest');
    setSearchParams({});
  };

  const toggleCompare = (id: number) => {
    setCompareIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 4 ? [...prev, id] : prev));
  };

  return (
    <MainLayout>
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
        {/* Top Bar */}
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-6">
          <div>
            <h1 className="font-display text-2xl sm:text-3xl font-extrabold text-cc-text">CropCart Marketplace</h1>
            <p className="text-sm text-cc-muted mt-1">
              Discover fresh produce directly from verified farms across India.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="outline" size="sm" onClick={() => setMatchOpen(true)}>
              <Sparkles className="w-4 h-4 text-cc-primary" />
              AI Farmer Matcher
            </Button>
            {compareIds.length >= 2 && (
              <Button variant="accent" size="sm" onClick={() => setCompareOpen(true)}>
                <GitCompare className="w-4 h-4" />
                Compare ({compareIds.length})
              </Button>
            )}
          </div>
        </div>

        {/* Search & Filters Card */}
        <Card className="p-4 sm:p-5 mb-6 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
            <div className="md:col-span-4 relative">
              <Search className="w-4 h-4 text-cc-muted absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="search"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Search produce, farmer, or district..."
                aria-label="Search marketplace"
                className="w-full h-11 pl-10 pr-3.5 rounded-xl border border-cc-border text-sm"
              />
            </div>
            <div className="md:col-span-2">
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                aria-label="Filter by category"
                className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm bg-white"
              >
                <option value="">All Categories</option>
                {(categories || []).map((c) => (
                  <option key={c.id} value={c.slug}>{c.name}</option>
                ))}
              </select>
            </div>
            <div className="md:col-span-2">
              <select
                value={grade}
                onChange={(e) => setGrade(e.target.value)}
                aria-label="Filter by quality grade"
                className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm bg-white"
              >
                <option value="">All Grades</option>
                <option value="A">Grade A (Premium)</option>
                <option value="B">Grade B (Good)</option>
                <option value="C">Grade C</option>
              </select>
            </div>
            <div className="md:col-span-2">
              <input
                type="text"
                value={pincode}
                onChange={(e) => setPincode(e.target.value)}
                placeholder="Your PIN (e.g. 400001)"
                aria-label="Buyer PIN code for distance sorting"
                className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm"
              />
            </div>
            <div className="md:col-span-2">
              <select
                value={sort}
                onChange={(e) => setSort(e.target.value)}
                aria-label="Sort products"
                className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm bg-white"
              >
                <option value="newest">Sort: Newest</option>
                <option value="popular">Sort: Popularity</option>
                <option value="price_asc">Price: Low to High</option>
                <option value="price_desc">Price: High to Low</option>
                <option value="distance">Nearest PIN First</option>
              </select>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-1 text-xs">
            <div className="flex items-center gap-1.5 text-cc-muted">
              <SlidersHorizontal className="w-3.5 h-3.5" />
              <span>More filters:</span>
            </div>
            <input
              type="text"
              value={stateFilter}
              onChange={(e) => setStateFilter(e.target.value)}
              placeholder="State (e.g. Maharashtra)"
              className="h-9 px-3 rounded-lg border border-cc-border text-xs w-40"
            />
            <input
              type="number"
              value={minPrice}
              onChange={(e) => setMinPrice(e.target.value)}
              placeholder="Min ₹"
              className="h-9 px-3 rounded-lg border border-cc-border text-xs w-24"
            />
            <input
              type="number"
              value={maxPrice}
              onChange={(e) => setMaxPrice(e.target.value)}
              placeholder="Max ₹"
              className="h-9 px-3 rounded-lg border border-cc-border text-xs w-24"
            />
            <label className="inline-flex items-center gap-1.5 cursor-pointer px-2.5 py-1.5 rounded-lg border border-cc-border bg-cc-bg">
              <input type="checkbox" checked={verifiedOnly} onChange={(e) => setVerifiedOnly(e.target.checked)} />
              <span>Verified farmers only</span>
            </label>
            <label className="inline-flex items-center gap-1.5 cursor-pointer px-2.5 py-1.5 rounded-lg border border-cc-border bg-cc-bg">
              <input type="checkbox" checked={bulkOnly} onChange={(e) => setBulkOnly(e.target.checked)} />
              <span>Bulk tiers available</span>
            </label>
            <button
              type="button"
              onClick={resetFilters}
              className="ml-auto inline-flex items-center gap-1 text-cc-primary font-semibold hover:underline"
            >
              <RotateCcw className="w-3.5 h-3.5" /> Reset Filters
            </button>
          </div>
        </Card>

        {/* Results */}
        {error ? (
          <ErrorState message={(error as Error).message} onRetry={() => refetch()} />
        ) : isLoading ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {Array.from({ length: 8 }).map((_, i) => (
              <Card key={i} className="p-4 space-y-3">
                <Skeleton className="aspect-[4/3]" />
                <Skeleton className="h-5 w-2/3" />
                <Skeleton className="h-4 w-1/2" />
              </Card>
            ))}
          </div>
        ) : !productsRes?.items.length ? (
          <EmptyState
            icon={<Search className="w-6 h-6" />}
            title="No produce matched those filters"
            description="Try clearing a price limit, grade filter, or search term to explore all fresh farm listings."
            action={<Button onClick={resetFilters}>Reset All Filters</Button>}
          />
        ) : (
          <>
            <div className="flex items-center justify-between text-xs text-cc-muted mb-4">
              <span>Showing {productsRes.items.length} of {productsRes.total} active listings</span>
              <span>Select 2–4 listings to compare by matching unit</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
              {productsRes.items.map((p) => (
                <div key={p.id} className="relative">
                  <ProductCard
                    product={p}
                    onAddToCart={handleAddToCart}
                    adding={addToCartMut.isPending}
                  />
                  <button
                    type="button"
                    onClick={() => toggleCompare(p.id)}
                    className={`mt-2 w-full h-9 rounded-xl border text-xs font-semibold inline-flex items-center justify-center gap-1.5 transition-colors ${
                      compareIds.includes(p.id)
                        ? 'bg-cc-soft border-cc-primary text-cc-primary'
                        : 'bg-white border-cc-border text-cc-muted hover:text-cc-text'
                    }`}
                  >
                    <GitCompare className="w-3.5 h-3.5" />
                    {compareIds.includes(p.id) ? 'Selected to Compare' : 'Compare'}
                  </button>
                </div>
              ))}
            </div>
          </>
        )}

        {/* Unit-Safe Compare Modal */}
        <Modal open={compareOpen} onClose={() => setCompareOpen(false)} title="Compare Produce by Matching Unit">
          {compareData ? (
            <div className="space-y-4">
              <p className="text-xs text-cc-muted bg-cc-soft p-3 rounded-xl">
                {compareData.unit_comparison_notice}
              </p>
              {Object.entries(compareData.groups_by_unit).map(([unit, list]) => (
                <div key={unit} className="space-y-2">
                  <h3 className="font-display font-bold text-sm text-cc-primary">Unit: per {unit}</h3>
                  <div className="divide-y divide-cc-border border border-cc-border rounded-xl overflow-hidden">
                    {list.map((item) => (
                      <div key={item.id} className="p-3 bg-white flex items-center justify-between gap-2 text-xs">
                        <div>
                          <Link to={`/products/${item.id}`} className="font-bold text-cc-text hover:text-cc-primary">
                            {item.name}
                          </Link>
                          <div className="text-cc-muted">
                            {item.farmer_name} · {item.district}, {item.state}
                          </div>
                        </div>
                        <div className="text-right">
                          <div className="font-bold text-cc-primary text-sm tabular-nums">
                            {formatINRCompact(item.price_per_unit)}/{item.unit}
                          </div>
                          <GradeBadge grade={item.effective_grade} />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <Skeleton className="h-32" />
          )}
        </Modal>

        {/* AI Farmer Matcher Modal */}
        <Modal open={matchOpen} onClose={() => setMatchOpen(false)} title="AI Farmer-Buyer Matching">
          {matchLoading ? (
            <div className="space-y-3">
              <Skeleton className="h-20" />
              <Skeleton className="h-20" />
            </div>
          ) : matchData ? (
            <div className="space-y-3">
              <p className="text-xs text-cc-muted bg-cc-soft p-3 rounded-xl">{matchData.methodology}</p>
              {matchData.recommendations.length === 0 ? (
                <p className="text-sm text-cc-muted">No matching farms found for your current filters.</p>
              ) : (
                matchData.recommendations.map((r) => (
                  <Link
                    key={r.product_id}
                    to={`/products/${r.product_id}`}
                    onClick={() => setMatchOpen(false)}
                    className="block p-3.5 rounded-xl border border-cc-border hover:border-cc-primary bg-white space-y-1.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-display font-bold text-sm text-cc-text">{r.product_name}</span>
                      <span className="font-bold text-cc-primary text-sm tabular-nums">
                        {formatINRCompact(r.price_per_unit)}/{r.unit}
                      </span>
                    </div>
                    <div className="text-xs text-cc-muted">
                      {r.farmer_name} ({r.farm_name}) · {r.district}, {r.state} · Match Score: {r.match_score}
                    </div>
                    <div className="flex flex-wrap gap-1 pt-1">
                      {r.reasons.map((rs: string) => (
                        <Badge key={rs} tone="green">{rs}</Badge>
                      ))}
                    </div>
                  </Link>
                ))
              )}
            </div>
          ) : null}
        </Modal>
      </div>
    </MainLayout>
  );
}

export function CategoriesPage() {
  const { data: categories, isLoading } = useQuery({
    queryKey: ['categories'],
    queryFn: () => api.get<any[]>('/marketplace/categories'),
  });
  return (
    <MainLayout>
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-10">
        <h1 className="font-display text-3xl font-extrabold text-cc-text">Produce Categories</h1>
        <p className="mt-1 text-sm text-cc-muted">Select a category to browse live farmer listings.</p>
        {isLoading ? (
          <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-36" />)}
          </div>
        ) : (
          <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {(categories || []).map((c) => (
              <Link key={c.id} to={`/marketplace?category=${c.slug}`}>
                <Card className="p-6 hover:border-cc-primary hover:shadow-elevated transition-all h-full">
                  <Badge tone="green">{c.slug}</Badge>
                  <h2 className="font-display text-xl font-bold text-cc-text mt-3">{c.name}</h2>
                  <p className="mt-1.5 text-sm text-cc-muted">{c.description}</p>
                </Card>
              </Link>
            ))}
          </div>
        )}
      </div>
    </MainLayout>
  );
}

export function ProductDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const [qty, setQty] = useState<string>('1');
  const [fulfilment, setFulfilment] = useState<'delivery' | 'pickup'>('delivery');
  const [checkPin, setCheckPin] = useState('');
  const [pinStatus, setPinStatus] = useState<any>(null);
  const [msgModalOpen, setMsgModalOpen] = useState(false);
  const [msgBody, setMsgBody] = useState('');

  const { data, isLoading, error } = useQuery({
    queryKey: ['product-detail', id],
    queryFn: () => api.get<any>(`/marketplace/products/${id}`),
    enabled: Boolean(id),
  });

  const product: ProductItem | undefined = data?.product;
  const farm = data?.farm_details;

  React.useEffect(() => {
    if (product) {
      setQty(String(product.min_order_qty || 1));
      setFulfilment(product.delivery_available ? 'delivery' : 'pickup');
    }
  }, [product?.id]);

  const addCartMut = useMutation({
    mutationFn: () =>
      api.post('/cart/items', {
        product_id: Number(id),
        quantity: Number(qty),
        fulfilment_preference: fulfilment,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['cart'] });
      showToast('Added to cart!', 'success');
    },
    onError: (err: any) => showToast(err.message || 'Unable to add to cart', 'error'),
  });

  const toggleSaveMut = useMutation({
    mutationFn: () => api.post<{ saved: boolean }>(`/buyer/saved/product/${id}`),
    onSuccess: (res) => showToast(res.saved ? 'Saved to your wishlist' : 'Removed from saved items', 'info'),
    onError: (err: any) => showToast(err.message || 'Sign in as a buyer to save items', 'error'),
  });

  const handleCheckPin = async () => {
    if (!farm || !checkPin.trim()) return;
    try {
      const res = await api.post<any>(
        `/marketplace/serviceability/check?farm_id=${farm.id}&pincode=${encodeURIComponent(checkPin.trim())}&fulfilment_method=${fulfilment}&subtotal=${Number(qty || 1) * Number(product?.price_per_unit || 0)}`
      );
      setPinStatus(res);
    } catch (err: any) {
      showToast(err.message, 'error');
    }
  };

  const sendMessageMut = useMutation({
    mutationFn: () =>
      api.post<{ conversation_id: number }>('/messages/conversations', {
        farmer_id: product?.farmer_id,
        product_id: product?.id,
        subject: `Enquiry: ${product?.name}`,
        initial_message: msgBody,
      }),
    onSuccess: () => {
      setMsgModalOpen(false);
      setMsgBody('');
      showToast('Message sent to farmer!', 'success');
    },
    onError: (err: any) => showToast(err.message || 'Could not send message', 'error'),
  });

  if (isLoading) {
    return (
      <MainLayout>
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-10 grid grid-cols-1 lg:grid-cols-2 gap-8">
          <Skeleton className="aspect-[4/3]" />
          <Skeleton className="h-96" />
        </div>
      </MainLayout>
    );
  }

  if (error || !product) {
    return (
      <MainLayout>
        <div className="max-w-3xl mx-auto px-4 py-12">
          <ErrorState message={(error as Error)?.message || 'Product not found.'} />
        </div>
      </MainLayout>
    );
  }

  const primaryImg = product.images[0]?.image_url;
  const qtyNum = Number(qty || 0);
  const bulkApplied =
    product.is_bulk_available &&
    product.bulk_min_qty &&
    product.bulk_price_per_unit &&
    qtyNum >= Number(product.bulk_min_qty);
  const activeUnitPrice = bulkApplied ? Number(product.bulk_price_per_unit) : Number(product.price_per_unit);

  return (
    <MainLayout>
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 space-y-12">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
          {/* Images */}
          <div className="lg:col-span-6 space-y-3">
            <div className="aspect-[4/3] rounded-2xl overflow-hidden border border-cc-border bg-white">
              {primaryImg ? (
                <img src={primaryImg} alt={product.name} className="w-full h-full object-cover" />
              ) : (
                <div className="w-full h-full flex items-center justify-center text-cc-muted">Fresh Produce</div>
              )}
            </div>
            {product.images.length > 1 && (
              <div className="grid grid-cols-4 gap-2">
                {product.images.map((im) => (
                  <img key={im.id} src={im.image_url} alt={im.alt_text} className="aspect-square rounded-xl object-cover border border-cc-border" />
                ))}
              </div>
            )}
          </div>

          {/* Info & Buy Box */}
          <div className="lg:col-span-6 space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="green">{product.category_name}</Badge>
              <GradeBadge grade={product.effective_grade} />
              {product.farmer_verified ? (
                <Badge tone="green"><ShieldCheck className="w-3.5 h-3.5" /> Verified Farmer</Badge>
              ) : (
                <Badge tone="yellow">Verification Pending</Badge>
              )}
            </div>

            <div>
              <h1 className="font-display text-3xl font-extrabold text-cc-text">{product.name}</h1>
              {product.variety && <p className="text-sm text-cc-muted mt-0.5">Variety: {product.variety}</p>}
            </div>

            <div className="flex items-baseline gap-2">
              <span className="font-display text-3xl font-extrabold text-cc-primary tabular-nums">
                {formatINRCompact(activeUnitPrice)}
              </span>
              <span className="text-sm text-cc-muted">/ {product.unit}</span>
              {bulkApplied && <Badge tone="blue">Bulk Tier Applied</Badge>}
            </div>

            {product.is_bulk_available && product.bulk_min_qty && product.bulk_price_per_unit && (
              <div className="p-3 rounded-xl bg-sky-50 border border-sky-200 text-xs text-sky-900">
                Bulk rate: <strong>{formatINRCompact(product.bulk_price_per_unit)}/{product.unit}</strong> for orders of{' '}
                {formatQty(product.bulk_min_qty, product.unit)} or more.
              </div>
            )}

            <p className="text-sm text-cc-text leading-relaxed">{product.description}</p>

            {/* Farm Traceability Box */}
            <Card className="p-4 bg-cc-bg space-y-2 text-sm">
              <div className="flex items-center justify-between">
                <Link to={`/farmers/${product.farmer_id}`} className="font-display font-bold text-cc-primary hover:underline">
                  {product.farmer_name} — {product.farm_name}
                </Link>
                {product.farmer_rating_count > 0 && (
                  <span className="inline-flex items-center gap-1 text-xs font-bold text-amber-800">
                    <Star className="w-4 h-4 fill-cc-accent text-cc-accent" />
                    {Number(product.farmer_rating_avg).toFixed(1)} ({product.farmer_rating_count})
                  </span>
                )}
              </div>
              <div className="text-xs text-cc-muted flex flex-wrap gap-x-4 gap-y-1">
                <span className="inline-flex items-center gap-1">
                  <MapPin className="w-3.5 h-3.5" /> {product.location_label}, {product.state} ({product.pincode})
                </span>
                <span>Available: {formatQty(product.available_quantity, product.unit)}</span>
                {product.harvest_date && <span>Harvested: {formatISTDate(product.harvest_date)}</span>}
              </div>
            </Card>

            {/* Order Controls */}
            <Card className="p-5 space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1" htmlFor="pd-qty">
                    Quantity ({product.unit})
                  </label>
                  <input
                    id="pd-qty"
                    type="number"
                    step="0.5"
                    min={product.min_order_qty}
                    max={product.available_quantity}
                    value={qty}
                    onChange={(e) => setQty(e.target.value)}
                    className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm tabular-nums"
                  />
                  <span className="text-[11px] text-cc-muted">Min: {formatQty(product.min_order_qty, product.unit)}</span>
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1" htmlFor="pd-fulfil">Fulfilment</label>
                  <select
                    id="pd-fulfil"
                    value={fulfilment}
                    onChange={(e) => setFulfilment(e.target.value as 'delivery' | 'pickup')}
                    className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm bg-white"
                  >
                    {product.delivery_available && <option value="delivery">Farmer Delivery</option>}
                    {product.pickup_available && <option value="pickup">Buyer Farm Pickup (₹0)</option>}
                  </select>
                </div>
              </div>

              {/* PIN Serviceability Check */}
              <div className="pt-1">
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={checkPin}
                    onChange={(e) => setCheckPin(e.target.value)}
                    placeholder="Check delivery PIN (e.g. 400001)"
                    className="flex-1 h-10 px-3 rounded-xl border border-cc-border text-xs"
                  />
                  <Button type="button" variant="outline" size="sm" onClick={handleCheckPin}>
                    <Truck className="w-3.5 h-3.5" /> Check PIN
                  </Button>
                </div>
                {pinStatus && (
                  <p className={`mt-1.5 text-xs ${pinStatus.serviceable ? 'text-emerald-700' : 'text-amber-700'}`}>
                    {pinStatus.message} {pinStatus.serviceable ? `(Fee: ${formatINRCompact(pinStatus.delivery_fee)})` : ''}
                  </p>
                )}
              </div>

              <div className="flex flex-wrap gap-2.5 pt-2">
                <Button
                  type="button"
                  size="lg"
                  className="flex-1"
                  loading={addCartMut.isPending}
                  disabled={product.available_quantity <= 0}
                  onClick={() => {
                    if (!user) {
                      navigate('/login');
                      return;
                    }
                    addCartMut.mutate();
                  }}
                >
                  <ShoppingCart className="w-4 h-4" />
                  Add to Cart · {formatINRCompact(qtyNum * activeUnitPrice)}
                </Button>
                <Button type="button" variant="outline" size="lg" onClick={() => toggleSaveMut.mutate()} aria-label="Save product">
                  <Heart className="w-4 h-4" />
                </Button>
                {user?.role === 'buyer' && (
                  <Button type="button" variant="outline" size="lg" onClick={() => setMsgModalOpen(true)} aria-label="Message farmer">
                    <MessageSquare className="w-4 h-4" />
                  </Button>
                )}
              </div>
            </Card>
          </div>
        </div>

        {/* Reviews */}
        <section className="space-y-4">
          <h2 className="font-display text-2xl font-extrabold text-cc-text">Verified Purchase Reviews</h2>
          {!data.reviews?.length ? (
            <Card className="p-6 text-sm text-cc-muted">No verified reviews for this product yet.</Card>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {data.reviews.map((rev: any) => (
                <Card key={rev.id} className="p-5 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-sm text-cc-text">{rev.buyer_name}</span>
                    {rev.is_verified_purchase && <Badge tone="green">Verified Purchase</Badge>}
                  </div>
                  <div className="flex items-center gap-1 text-amber-600 text-xs font-bold">
                    {Array.from({ length: rev.rating }).map((_, idx) => (
                      <Star key={idx} className="w-3.5 h-3.5 fill-cc-accent text-cc-accent" />
                    ))}
                  </div>
                  {rev.title && <div className="font-bold text-sm">{rev.title}</div>}
                  <p className="text-sm text-cc-muted">{rev.comment}</p>
                </Card>
              ))}
            </div>
          )}
        </section>

        {/* Related Products */}
        {data.related_products?.length > 0 && (
          <section className="space-y-4">
            <h2 className="font-display text-2xl font-extrabold text-cc-text">Related Produce</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
              {data.related_products.map((rp: ProductItem) => (
                <ProductCard key={rp.id} product={rp} />
              ))}
            </div>
          </section>
        )}

        <Modal open={msgModalOpen} onClose={() => setMsgModalOpen(false)} title={`Message ${product.farmer_name}`}>
          <div className="space-y-4">
            <p className="text-xs text-cc-muted">
              Private phone numbers are protected. Send your product or harvest enquiry directly on CropCart.
            </p>
            <textarea
              rows={4}
              value={msgBody}
              onChange={(e) => setMsgBody(e.target.value)}
              placeholder="Ask about harvest date, packing, or bulk availability..."
              className="w-full p-3 rounded-xl border border-cc-border text-sm"
            />
            <Button
              className="w-full"
              loading={sendMessageMut.isPending}
              disabled={!msgBody.trim()}
              onClick={() => sendMessageMut.mutate()}
            >
              Send Message
            </Button>
          </div>
        </Modal>
      </div>
    </MainLayout>
  );
}

export function FarmersListPage() {
  const { data: farmers, isLoading } = useQuery({
    queryKey: ['public-farmers'],
    queryFn: () => api.get<any[]>('/marketplace/farmers'),
  });
  return (
    <MainLayout>
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-10 space-y-6">
        <div>
          <h1 className="font-display text-3xl font-extrabold text-cc-text">CropCart Farmers</h1>
          <p className="mt-1 text-sm text-cc-muted">Meet the growers behind your food—verification status shown honestly.</p>
        </div>
        {isLoading ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-44" />)}
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {(farmers || []).map((f) => (
              <Link key={f.id} to={`/farmers/${f.id}`}>
                <Card className="p-5 hover:border-cc-primary hover:shadow-elevated transition-all h-full flex flex-col justify-between">
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h2 className="font-display font-bold text-lg text-cc-text">{f.full_name}</h2>
                        <p className="text-xs font-medium text-cc-primary">{f.primary_farm?.farm_name}</p>
                      </div>
                      <StatusBadge status={f.verification_status} />
                    </div>
                    <p className="mt-2 text-xs text-cc-muted flex items-center gap-1">
                      <MapPin className="w-3.5 h-3.5" /> {f.village}, {f.district}, {f.state}
                    </p>
                    <p className="mt-2 text-xs text-cc-text line-clamp-2">{f.bio}</p>
                  </div>
                  <div className="mt-4 pt-3 border-t border-cc-border flex items-center justify-between text-xs text-cc-muted">
                    <span>{f.active_products_count} active products</span>
                    <span>{f.completed_orders_count} completed orders</span>
                  </div>
                </Card>
              </Link>
            ))}
          </div>
        )}
      </div>
    </MainLayout>
  );
}

export function FarmerPublicProfilePage() {
  const { id } = useParams();
  const { user } = useAuth();
  const { showToast } = useToast();

  const { data, isLoading, error } = useQuery({
    queryKey: ['public-farmer-detail', id],
    queryFn: () => api.get<any>(`/marketplace/farmers/${id}`),
    enabled: Boolean(id),
  });

  const saveFarmerMut = useMutation({
    mutationFn: () => api.post<{ saved: boolean }>(`/buyer/saved/farmer/${id}`),
    onSuccess: (res) => showToast(res.saved ? 'Farmer saved!' : 'Removed from saved farmers', 'info'),
    onError: (err: any) => showToast(err.message || 'Sign in as a buyer to save farmers', 'error'),
  });

  if (isLoading) return <MainLayout><div className="max-w-6xl mx-auto p-6"><Skeleton className="h-72" /></div></MainLayout>;
  if (error || !data) return <MainLayout><div className="max-w-3xl mx-auto p-6"><ErrorState message="Farmer not found." /></div></MainLayout>;

  const f = data.farmer;
  return (
    <MainLayout>
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-10 space-y-8">
        <Card className="p-6 sm:p-8 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="font-display text-2xl sm:text-3xl font-extrabold text-cc-text">{f.full_name}</h1>
              <StatusBadge status={f.verification_status} />
            </div>
            <p className="text-sm font-semibold text-cc-primary">{f.farms[0]?.farm_name}</p>
            <p className="text-xs text-cc-muted flex items-center gap-1">
              <MapPin className="w-3.5 h-3.5" /> {f.village}, {f.district}, {f.state} ({f.pincode})
            </p>
            {f.bio && <p className="text-sm text-cc-text max-w-2xl pt-1">{f.bio}</p>}
          </div>
          <div className="flex flex-wrap gap-3 items-center">
            <div className="px-4 py-2.5 rounded-xl bg-cc-bg border border-cc-border text-center">
              <div className="font-display font-bold text-lg text-cc-primary">{f.completed_orders_count}</div>
              <div className="text-[11px] text-cc-muted">Completed Orders</div>
            </div>
            <div className="px-4 py-2.5 rounded-xl bg-cc-bg border border-cc-border text-center">
              <div className="font-display font-bold text-lg text-cc-primary">
                {f.rating_count > 0 ? `${Number(f.rating_avg).toFixed(1)}★` : 'New'}
              </div>
              <div className="text-[11px] text-cc-muted">{f.rating_count} Reviews</div>
            </div>
            {user?.role === 'buyer' && (
              <Button variant="outline" onClick={() => saveFarmerMut.mutate()}>
                <Heart className="w-4 h-4" /> Save Farmer
              </Button>
            )}
          </div>
        </Card>

        <section className="space-y-4">
          <h2 className="font-display text-2xl font-extrabold text-cc-text">Available Produce ({data.products.length})</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {data.products.map((p: ProductItem) => (
              <ProductCard key={p.id} product={p} />
            ))}
          </div>
        </section>
      </div>
    </MainLayout>
  );
}
