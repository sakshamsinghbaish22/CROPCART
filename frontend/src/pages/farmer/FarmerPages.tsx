import React, { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import {
  AlertTriangle,
  ArrowRight,
  Camera,
  CheckCircle2,
  ClipboardList,
  FileUp,
  IndianRupee,
  MapPin,
  MessageSquare,
  Package,
  PlusCircle,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  Upload,
  Warehouse,
} from 'lucide-react';
import { api } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { formatINR, formatINRCompact, formatISTDateTime, formatQty } from '../../lib/format';
import { PortalLayout } from '../../components/layout/AppShells';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  GradeBadge,
  Skeleton,
  StatusBadge,
} from '../../components/ui/Primitives';
import { useToast } from '../../components/ui/Toast';

export function FarmerDashboardPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const qc = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ['farmer-dashboard'],
    queryFn: () => api.get<any>('/farmer/dashboard'),
  });

  const quickTransitionMut = useMutation({
    mutationFn: ({ id, next_status, note }: { id: number; next_status: string; note: string }) =>
      api.post(`/orders/${id}/transition`, { next_status, note }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['farmer-dashboard'] });
      qc.invalidateQueries({ queryKey: ['farmer-orders'] });
      showToast('Order status updated!', 'success');
    },
    onError: (err: any) => showToast(err.message || 'Unable to update order', 'error'),
  });

  const showChecklist =
    data && (!data.onboarding_completed || data.verification_status !== 'verified' || data.total_products === 0);

  return (
    <PortalLayout role="farmer" title="Farmer Dashboard">
      <div className="space-y-6">
        {/* Hero Header */}
        <Card className="p-5 sm:p-6 bg-gradient-to-r from-cc-primary to-cc-primary-dark text-white border-0">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-2.5">
                <h2 className="font-display text-2xl sm:text-3xl font-extrabold tracking-tight">
                  Namaste, {user?.full_name}
                </h2>
                {data && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-white/15 px-3 py-1 text-xs font-semibold text-white">
                    <ShieldCheck className="w-3.5 h-3.5 text-cc-accent" />
                    {data.verification_status === 'verified'
                      ? 'Verified Farmer'
                      : `Verification: ${data.verification_status.replace(/_/g, ' ')}`}
                  </span>
                )}
              </div>
              <p className="text-sm text-white/85 flex flex-wrap items-center gap-x-3 gap-y-1">
                <span>{data?.farm_name || 'Your CropCart Farm Storefront'}</span>
                {data?.location_label && (
                  <span className="inline-flex items-center gap-1 text-white/80">
                    <MapPin className="w-3.5 h-3.5 text-cc-accent" /> {data.location_label}
                    {data.pincode ? ` (${data.pincode})` : ''}
                  </span>
                )}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2.5">
              <Link to="/farmer/products/new">
                <Button variant="accent" size="lg">
                  <PlusCircle className="w-4 h-4" /> Add Product
                </Button>
              </Link>
              <Link to="/farmer/inventory">
                <Button variant="outline" size="lg" className="bg-white/10 text-white border-white/25 hover:bg-white/20">
                  <Warehouse className="w-4 h-4" /> Update Stock
                </Button>
              </Link>
            </div>
          </div>
        </Card>

        {/* Setup Progress Checklist (when incomplete) */}
        {showChecklist && (
          <Card className="p-5 space-y-3 border-amber-200 bg-amber-50/50">
            <div className="flex items-center justify-between gap-2">
              <h3 className="font-display font-bold text-sm text-cc-text">Farm Storefront Readiness</h3>
              <span className="text-xs text-cc-muted">Complete all steps for full marketplace visibility</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 text-xs">
              {[
                { label: '1. Farm Profile', done: Boolean(data.onboarding_completed), to: '/farmer/onboarding' },
                { label: '2. Docs Uploaded', done: Boolean(data.has_documents), to: '/farmer/verification' },
                { label: '3. Admin Verified', done: data.verification_status === 'verified', to: '/farmer/verification' },
                { label: '4. First Listing', done: (data.total_products ?? 0) > 0, to: '/farmer/products/new' },
              ].map((step) => (
                <Link
                  key={step.label}
                  to={step.to}
                  className={`p-3 rounded-xl border flex items-center justify-between font-semibold transition-colors ${
                    step.done
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                      : 'bg-white border-cc-border text-cc-text hover:border-cc-primary'
                  }`}
                >
                  <span>{step.label}</span>
                  <CheckCircle2 className={`w-4 h-4 ${step.done ? 'text-emerald-600' : 'text-cc-muted/40'}`} />
                </Link>
              ))}
            </div>
          </Card>
        )}

        {/* KPI Grid */}
        {isLoading ? (
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-28" />)}
          </div>
        ) : (
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="p-5">
              <div className="text-xs font-semibold text-cc-muted">Active Listings</div>
              <div className="font-display text-2xl sm:text-3xl font-extrabold text-cc-primary mt-1 tabular-nums">
                {data?.active_products ?? 0}
              </div>
              <div className="text-xs text-cc-muted mt-1">
                {data?.total_products ?? 0} total · {data?.pending_moderation_products ?? 0} pending review
              </div>
            </Card>
            <Card className="p-5">
              <div className="text-xs font-semibold text-cc-muted">Orders Needing Action</div>
              <div className="font-display text-2xl sm:text-3xl font-extrabold text-amber-700 mt-1 tabular-nums">
                {data?.pending_acceptance_count ?? 0}
              </div>
              <div className="text-xs text-cc-muted mt-1">
                {data?.in_progress_orders_count ?? 0} in progress · {data?.total_orders_count ?? 0} total
              </div>
            </Card>
            <Card className="p-5">
              <div className="text-xs font-semibold text-cc-muted">Net Completed Earnings</div>
              <div className="font-display text-2xl sm:text-3xl font-extrabold text-cc-primary mt-1 tabular-nums">
                {formatINRCompact(data?.total_net_earnings)}
              </div>
              <div className="text-xs text-cc-muted mt-1">
                {formatINRCompact(data?.pending_payout_amount)} pending ledger payout
              </div>
            </Card>
            <Card className="p-5">
              <div className="text-xs font-semibold text-cc-muted">Rating & Buyer Enquiries</div>
              <div className="font-display text-2xl sm:text-3xl font-extrabold text-cc-text mt-1 tabular-nums">
                {data?.rating_count > 0 ? `${Number(data.rating_avg).toFixed(1)}★` : 'New'}
              </div>
              <div className="text-xs text-cc-muted mt-1">
                {data?.unread_messages ?? 0} unread msg · {data?.open_quotes_count ?? 0} open quotes
              </div>
            </Card>
          </div>
        )}

        {/* Operational Grid: Actionable Orders + Quick Tools & Stock Health */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <Card className="p-6 lg:col-span-7 space-y-4">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h3 className="font-display text-lg font-bold text-cc-text">Orders Requiring Action</h3>
                <p className="text-xs text-cc-muted">Accept, process, or dispatch directly from your dashboard</p>
              </div>
              <Link to="/farmer/orders" className="text-xs font-semibold text-cc-primary hover:underline inline-flex items-center gap-1">
                All orders <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>

            {!data?.actionable_orders?.length ? (
              <EmptyState
                icon={<ClipboardList className="w-6 h-6" />}
                title="All incoming orders are handled"
                description="New buyer orders and bulk requests requiring acceptance or dispatch will appear right here."
                action={<Link to="/farmer/orders"><Button variant="outline" size="sm">View Order History</Button></Link>}
              />
            ) : (
              <div className="divide-y divide-cc-border">
                {data.actionable_orders.map((o: any) => (
                  <div key={o.id} className="py-3.5 space-y-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                      <div>
                        <div className="font-bold text-cc-text">{o.order_number}</div>
                        <div className="text-xs text-cc-muted">{o.items_summary}</div>
                        <div className="text-[11px] text-cc-muted mt-0.5">
                          {formatISTDateTime(o.created_at)} · {o.fulfilment_method}
                        </div>
                      </div>
                      <div className="text-right">
                        <div className="font-bold text-cc-primary tabular-nums">{formatINR(o.farmer_net_amount)} net</div>
                        <div className="mt-1 flex items-center justify-end gap-1.5">
                          <StatusBadge status={o.order_status} />
                          <StatusBadge status={o.payment_status} />
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-wrap gap-2">
                      {o.order_status === 'pending_acceptance' && (
                        <>
                          <Button
                            size="sm"
                            loading={quickTransitionMut.isPending}
                            onClick={() =>
                              quickTransitionMut.mutate({ id: o.id, next_status: 'accepted', note: 'Accepted from Farmer Dashboard' })
                            }
                          >
                            Accept Order
                          </Button>
                          <Button
                            size="sm"
                            variant="danger"
                            loading={quickTransitionMut.isPending}
                            onClick={() =>
                              quickTransitionMut.mutate({ id: o.id, next_status: 'rejected', note: 'Rejected by farmer' })
                            }
                          >
                            Reject
                          </Button>
                        </>
                      )}
                      {o.order_status === 'accepted' && (
                        <Button
                          size="sm"
                          loading={quickTransitionMut.isPending}
                          onClick={() =>
                            quickTransitionMut.mutate({ id: o.id, next_status: 'processing', note: 'Harvesting & packing produce' })
                          }
                        >
                          Start Processing
                        </Button>
                      )}
                      {o.order_status === 'processing' && (
                        <Button
                          size="sm"
                          loading={quickTransitionMut.isPending}
                          onClick={() =>
                            quickTransitionMut.mutate({
                              id: o.id,
                              next_status: o.fulfilment_method === 'pickup' ? 'ready_for_pickup' : 'out_for_delivery',
                              note: o.fulfilment_method === 'pickup' ? 'Ready for buyer pickup' : 'Dispatched for delivery',
                            })
                          }
                        >
                          {o.fulfilment_method === 'pickup' ? 'Mark Ready for Pickup' : 'Mark Out for Delivery'}
                        </Button>
                      )}
                      {['ready_for_pickup', 'out_for_delivery'].includes(o.order_status) && (
                        <Button
                          size="sm"
                          variant="secondary"
                          loading={quickTransitionMut.isPending}
                          onClick={() =>
                            quickTransitionMut.mutate({ id: o.id, next_status: 'delivered', note: 'Delivered to buyer' })
                          }
                        >
                          Mark Delivered
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <div className="lg:col-span-5 space-y-5">
            {/* Quick Action Tiles */}
            <Card className="p-5 space-y-3">
              <h3 className="font-display font-bold text-base text-cc-text">Quick Farm Tools</h3>
              <div className="grid grid-cols-2 gap-2.5">
                <Link to="/farmer/products/new" className="p-3.5 rounded-xl border border-cc-border hover:border-cc-primary hover:bg-cc-soft/50 transition-colors">
                  <PlusCircle className="w-5 h-5 text-cc-primary mb-1.5" />
                  <div className="font-bold text-xs text-cc-text">Add Produce</div>
                  <div className="text-[11px] text-cc-muted">With AI grade & price</div>
                </Link>
                <Link to="/farmer/ai-insights" className="p-3.5 rounded-xl border border-cc-border hover:border-cc-primary hover:bg-cc-soft/50 transition-colors">
                  <Sparkles className="w-5 h-5 text-cc-primary mb-1.5" />
                  <div className="font-bold text-xs text-cc-text">AI Insights</div>
                  <div className="text-[11px] text-cc-muted">Demand & shortage risks</div>
                </Link>
                <Link to="/farmer/earnings" className="p-3.5 rounded-xl border border-cc-border hover:border-cc-primary hover:bg-cc-soft/50 transition-colors">
                  <IndianRupee className="w-5 h-5 text-cc-primary mb-1.5" />
                  <div className="font-bold text-xs text-cc-text">Earnings Ledger</div>
                  <div className="text-[11px] text-cc-muted">Sales & demo payouts</div>
                </Link>
                <Link to="/farmer/messages" className="p-3.5 rounded-xl border border-cc-border hover:border-cc-primary hover:bg-cc-soft/50 transition-colors">
                  <MessageSquare className="w-5 h-5 text-cc-primary mb-1.5" />
                  <div className="font-bold text-xs text-cc-text">Buyer Messages</div>
                  <div className="text-[11px] text-cc-muted">{data?.unread_messages ?? 0} unread enquiries</div>
                </Link>
              </div>
            </Card>

            {/* Inventory Health */}
            <Card className="p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="font-display font-bold text-base text-cc-text">Inventory Health</h3>
                <Link to="/farmer/inventory" className="text-xs font-semibold text-cc-primary hover:underline">Manage</Link>
              </div>
              <div className="grid grid-cols-3 gap-2 text-center text-xs">
                <div className="p-2.5 rounded-xl bg-emerald-50 border border-emerald-200">
                  <div className="font-display font-extrabold text-base text-emerald-800 tabular-nums">
                    {data?.inventory_summary?.healthy ?? 0}
                  </div>
                  <div className="text-[11px] text-emerald-900">Healthy</div>
                </div>
                <div className="p-2.5 rounded-xl bg-amber-50 border border-amber-200">
                  <div className="font-display font-extrabold text-base text-amber-800 tabular-nums">
                    {data?.inventory_summary?.low_stock ?? 0}
                  </div>
                  <div className="text-[11px] text-amber-900">Low Stock</div>
                </div>
                <div className="p-2.5 rounded-xl bg-red-50 border border-red-200">
                  <div className="font-display font-extrabold text-base text-red-800 tabular-nums">
                    {data?.inventory_summary?.sold_out ?? 0}
                  </div>
                  <div className="text-[11px] text-red-900">Sold Out</div>
                </div>
              </div>

              {data?.low_stock_alerts?.length > 0 && (
                <div className="pt-1 space-y-1.5">
                  <div className="text-xs font-semibold text-amber-900 flex items-center gap-1.5">
                    <AlertTriangle className="w-3.5 h-3.5 text-amber-700" /> Restock recommended:
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {data.low_stock_alerts.map((al: any) => (
                      <Link
                        key={al.product_id}
                        to="/farmer/inventory"
                        className="text-[11px] px-2.5 py-1 rounded-lg bg-amber-50 border border-amber-200 font-semibold text-amber-950"
                      >
                        {al.name}: {formatQty(al.available, al.unit)}
                      </Link>
                    ))}
                  </div>
                </div>
              )}
            </Card>
          </div>
        </div>

        {/* Product Revenue Chart (Real DB Order Data) */}
        <Card className="p-6">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <div>
              <h3 className="font-display text-lg font-bold text-cc-text flex items-center gap-2">
                <TrendingUp className="w-5 h-5 text-cc-primary" /> Produce Sales Revenue (INR)
              </h3>
              <p className="text-xs text-cc-muted">Calculated from actual non-cancelled buyer orders</p>
            </div>
            <Link to="/farmer/earnings" className="text-xs font-semibold text-cc-primary hover:underline">
              Full financial ledger
            </Link>
          </div>
          {data?.product_sales_chart?.length > 0 ? (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.product_sales_chart}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E7DF" />
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v: any) => [formatINR(v), 'Gross Item Sales']} />
                  <Bar dataKey="revenue" fill="#1E5B42" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="text-sm text-cc-muted">
              No completed or active item sales yet—your product revenue breakdown will chart here automatically once orders arrive.
            </p>
          )}
        </Card>

        {/* Recent Orders Overview */}
        <Card className="p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-display text-lg font-bold">Recent Orders</h3>
            <Link to="/farmer/orders" className="text-sm font-semibold text-cc-primary hover:underline">Manage all orders</Link>
          </div>
          {!data?.recent_orders?.length ? (
            <EmptyState
              icon={<Package className="w-6 h-6" />}
              title="No customer orders yet"
              description="Once buyers order your active listings, incoming orders appear here for acceptance and dispatch."
              action={<Link to="/farmer/products/new"><Button>Add a Product Listing</Button></Link>}
            />
          ) : (
            <div className="divide-y divide-cc-border">
              {data.recent_orders.map((o: any) => (
                <div key={o.id} className="py-3.5 flex flex-wrap items-center justify-between gap-2 text-sm">
                  <div>
                    <div className="font-bold">{o.order_number}</div>
                    <div className="text-xs text-cc-muted">
                      {o.items_summary ? `${o.items_summary} · ` : ''}
                      {formatISTDateTime(o.created_at)} · {o.fulfilment_method}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={o.order_status} />
                    <StatusBadge status={o.payment_status} />
                    <span className="font-bold text-cc-primary tabular-nums">{formatINR(o.farmer_net_amount)}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </PortalLayout>
  );
}

export function FarmerOnboardingPage() {
  const { user, refreshUser } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const { data: profile } = useQuery({
    queryKey: ['farmer-profile'],
    queryFn: () => api.get<any>('/farmer/profile'),
  });

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [village, setVillage] = useState('');
  const [district, setDistrict] = useState('');
  const [stateVal, setStateVal] = useState('');
  const [pincode, setPincode] = useState('');
  const [bio, setBio] = useState('');
  const [crops, setCrops] = useState('');
  const [farmName, setFarmName] = useState('');
  const [sizeAcres, setSizeAcres] = useState('');
  const [servicePins, setServicePins] = useState('');
  const [deliveryFee, setDeliveryFee] = useState('40');
  const [minOrderVal, setMinOrderVal] = useState('100');

  React.useEffect(() => {
    if (user?.full_name) setFullName((prev) => prev || user.full_name);
  }, [user]);

  React.useEffect(() => {
    if (profile) {
      if (profile.village) setVillage(profile.village);
      if (profile.district) setDistrict(profile.district);
      if (profile.state) setStateVal(profile.state);
      if (profile.pincode) setPincode(profile.pincode);
      if (profile.bio) setBio(profile.bio);
      if (profile.products_cultivated?.length) setCrops(profile.products_cultivated.join(', '));
      const fm = profile.farms?.[0];
      if (fm) {
        setFarmName(fm.farm_name || '');
        setSizeAcres(fm.size_acres ? String(fm.size_acres) : '');
        setServicePins((fm.serviceable_pincodes || []).join(', '));
        setDeliveryFee(String(fm.delivery_fee ?? 40));
        setMinOrderVal(String(fm.min_order_value ?? 100));
      }
    }
  }, [profile]);

  const saveMut = useMutation({
    mutationFn: () =>
      api.put('/farmer/onboarding', {
        full_name: fullName,
        village,
        district,
        state: stateVal,
        pincode,
        bio,
        products_cultivated: crops.split(',').map((s) => s.trim()).filter(Boolean),
        farm: {
          farm_name: farmName,
          village,
          district,
          state: stateVal,
          pincode,
          size_acres: sizeAcres ? Number(sizeAcres) : null,
          primary_crops: crops.split(',').map((s) => s.trim()).filter(Boolean),
          delivery_available: true,
          pickup_available: true,
          serviceable_pincodes: servicePins.split(',').map((s) => s.trim()).filter(Boolean),
          delivery_fee: Number(deliveryFee || 0),
          min_order_value: Number(minOrderVal || 0),
          prep_time_hours: 12,
        },
      }),
    onSuccess: async () => {
      await refreshUser();
      showToast('Farmer and farm profile saved!', 'success');
      navigate('/farmer/verification');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  return (
    <PortalLayout role="farmer" title="Farmer & Farm Profile">
      <Card className="p-6 max-w-3xl">
        <h2 className="font-display text-xl font-bold">Farm Profile & Delivery Configuration</h2>
        <p className="text-sm text-cc-muted mt-1">Buyers see your village, district, farm name, and delivery coverage (never your private phone).</p>

        <form
          className="mt-6 space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            saveMut.mutate();
          }}
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Full Name *</label>
              <input required value={fullName} onChange={(e) => setFullName(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Farm Name *</label>
              <input required value={farmName} onChange={(e) => setFarmName(e.target.value)} placeholder="e.g., Sahyadri Fresh Farm" className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Village / Locality *</label>
              <input required value={village} onChange={(e) => setVillage(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">District *</label>
              <input required value={district} onChange={(e) => setDistrict(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">State *</label>
              <input required value={stateVal} onChange={(e) => setStateVal(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Farm PIN Code *</label>
              <input required value={pincode} onChange={(e) => setPincode(e.target.value)} placeholder="422209" className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Farm Size (acres, optional)</label>
              <input type="number" step="0.5" value={sizeAcres} onChange={(e) => setSizeAcres(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Products Cultivated (comma-separated)</label>
              <input value={crops} onChange={(e) => setCrops(e.target.value)} placeholder="Tomatoes, Onions, Grapes" className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Serviceable Delivery PINs (comma-separated)</label>
              <input value={servicePins} onChange={(e) => setServicePins(e.target.value)} placeholder="422209, 400001, 411001" className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-semibold mb-1">Delivery Fee (₹)</label>
                <input type="number" value={deliveryFee} onChange={(e) => setDeliveryFee(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Min Order (₹)</label>
                <input type="number" value={minOrderVal} onChange={(e) => setMinOrderVal(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
              </div>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold mb-1">About Your Farm</label>
            <textarea rows={3} value={bio} onChange={(e) => setBio(e.target.value)} className="w-full p-3 rounded-xl border border-cc-border text-sm" />
          </div>

          <Button type="submit" size="lg" loading={saveMut.isPending}>Save Farm Profile</Button>
        </form>
      </Card>
    </PortalLayout>
  );
}

export function FarmerVerificationPage() {
  const { showToast } = useToast();
  const qc = useQueryClient();
  const [docType, setDocType] = useState('farmer_id_card');
  const [file, setFile] = useState<File | null>(null);

  const { data: profile, isLoading } = useQuery({
    queryKey: ['farmer-profile'],
    queryFn: () => api.get<any>('/farmer/profile'),
  });

  const uploadMut = useMutation({
    mutationFn: () => {
      if (!file) throw new Error('Select a file first');
      const fd = new FormData();
      fd.append('doc_type', docType);
      fd.append('file', file);
      return api.upload('/farmer/verification/documents', fd);
    },
    onSuccess: () => {
      setFile(null);
      qc.invalidateQueries({ queryKey: ['farmer-profile'] });
      showToast('Verification document uploaded securely!', 'success');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  const submitMut = useMutation({
    mutationFn: () => api.post('/farmer/verification/submit'),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['farmer-profile'] });
      showToast('Application submitted for admin verification!', 'success');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  return (
    <PortalLayout role="farmer" title="Verification Centre">
      {isLoading ? <Skeleton className="h-64" /> : (
        <div className="max-w-3xl space-y-6">
          <Card className="p-6 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-xl font-bold">Farmer Verification Status</h2>
              <StatusBadge status={profile?.verification_status || 'not_submitted'} />
            </div>
            <p className="text-sm text-cc-muted">
              CropCart never asks for Aadhaar numbers or bank passwords. Upload a land record, farmer ID card, FPO certificate, or farm photo for admin review.
            </p>
            {profile?.verification_notes && (
              <div className="p-3 rounded-xl bg-cc-bg border border-cc-border text-sm">
                <strong>Reviewer Notes:</strong> {profile.verification_notes}
              </div>
            )}
          </Card>

          <Card className="p-6 space-y-4">
            <h3 className="font-display font-bold text-lg">Upload Supporting Document</h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <select value={docType} onChange={(e) => setDocType(e.target.value)} className="h-11 px-3 rounded-xl border border-cc-border text-sm bg-white">
                <option value="farmer_id_card">Farmer ID Card</option>
                <option value="land_record">Land / Cultivation Record</option>
                <option value="fpo_certificate">FPO Membership Certificate</option>
                <option value="organic_certificate">Organic Certification</option>
                <option value="farm_photo">Farm Photograph</option>
              </select>
              <input
                type="file"
                accept=".jpg,.jpeg,.png,.webp,.pdf"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="text-sm file:mr-3 file:py-2 file:px-3 file:rounded-lg file:border-0 file:bg-cc-soft file:text-cc-primary file:font-semibold"
              />
            </div>
            <div className="flex flex-wrap gap-3">
              <Button type="button" variant="outline" loading={uploadMut.isPending} disabled={!file} onClick={() => uploadMut.mutate()}>
                <FileUp className="w-4 h-4" /> Upload Document
              </Button>
              <Button type="button" loading={submitMut.isPending} onClick={() => submitMut.mutate()}>
                <CheckCircle2 className="w-4 h-4" /> Submit Application for Verification
              </Button>
            </div>
          </Card>

          <Card className="p-6 space-y-3">
            <h3 className="font-display font-bold text-lg">Submitted Documents ({profile?.verification_documents?.length || 0})</h3>
            {!profile?.verification_documents?.length ? (
              <p className="text-sm text-cc-muted">No documents uploaded yet.</p>
            ) : (
              <div className="divide-y divide-cc-border">
                {profile.verification_documents.map((d: any) => (
                  <div key={d.id} className="py-3 flex items-center justify-between text-sm">
                    <div>
                      <div className="font-semibold">{d.original_filename}</div>
                      <div className="text-xs text-cc-muted">{d.doc_type.replace(/_/g, ' ')}</div>
                    </div>
                    <StatusBadge status={d.status} />
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}
    </PortalLayout>
  );
}

export function FarmerProductsPage() {
  const { showToast } = useToast();
  const qc = useQueryClient();
  const { data: products, isLoading } = useQuery({
    queryKey: ['farmer-products'],
    queryFn: () => api.get<any[]>('/farmer/products'),
  });

  const toggleStatusMut = useMutation({
    mutationFn: ({ id, listing_status }: { id: number; listing_status: string }) =>
      api.patch(`/farmer/products/${id}`, { listing_status }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['farmer-products'] });
      showToast('Product status updated', 'success');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  return (
    <PortalLayout role="farmer" title="My Products">
      <div className="space-y-5">
        <div className="flex items-center justify-between">
          <p className="text-sm text-cc-muted">Manage your listed crops, grades, and live stock availability.</p>
          <Link to="/farmer/products/new"><Button><PlusCircle className="w-4 h-4" /> Add Product</Button></Link>
        </div>

        {isLoading ? (
          <Skeleton className="h-64" />
        ) : !products?.length ? (
          <EmptyState
            icon={<Package className="w-6 h-6" />}
            title="No produce listed yet"
            description="Add your first harvest listing with photos, AI visual grading, and smart price guidance."
            action={<Link to="/farmer/products/new"><Button>Add Your First Product</Button></Link>}
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {products.map((p) => (
              <Card key={p.id} className="p-4 flex flex-col justify-between space-y-3">
                <div>
                  {p.images[0]?.image_url && (
                    <img src={p.images[0].image_url} alt={p.name} className="aspect-[16/10] w-full rounded-xl object-cover mb-3" />
                  )}
                  <div className="flex items-center justify-between gap-2">
                    <StatusBadge status={p.listing_status} />
                    <GradeBadge grade={p.effective_grade} />
                  </div>
                  <h3 className="font-display font-bold text-base mt-2">{p.name}</h3>
                  <div className="text-sm font-bold text-cc-primary mt-0.5 tabular-nums">
                    {formatINRCompact(p.price_per_unit)}/{p.unit}
                  </div>
                  <div className="text-xs text-cc-muted mt-1">
                    Stock: {formatQty(p.available_quantity, p.unit)} · Reserved: {formatQty(p.reserved_quantity, p.unit)}
                  </div>
                </div>
                <div className="flex gap-2 pt-2 border-t border-cc-border">
                  <Link to={`/farmer/products/${p.id}/edit`} className="flex-1">
                    <Button variant="outline" size="sm" className="w-full">Edit</Button>
                  </Link>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() =>
                      toggleStatusMut.mutate({
                        id: p.id,
                        listing_status: p.listing_status === 'active' ? 'inactive' : 'active',
                      })
                    }
                  >
                    {p.listing_status === 'active' ? 'Deactivate' : 'Activate'}
                  </Button>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>
    </PortalLayout>
  );
}

export function FarmerAddEditProductPage() {
  const { id } = useParams();
  const isEdit = Boolean(id);
  const navigate = useNavigate();
  const { showToast } = useToast();
  const qc = useQueryClient();

  const { data: profile } = useQuery({ queryKey: ['farmer-profile'], queryFn: () => api.get<any>('/farmer/profile') });
  const { data: categories } = useQuery({ queryKey: ['categories'], queryFn: () => api.get<any[]>('/marketplace/categories') });
  const { data: existing } = useQuery({
    queryKey: ['farmer-product-edit', id],
    queryFn: () => api.get<any[]>('/farmer/products').then((all) => all.find((x) => x.id === Number(id))),
    enabled: isEdit,
  });

  const [farmId, setFarmId] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [name, setName] = useState('');
  const [variety, setVariety] = useState('');
  const [description, setDescription] = useState('');
  const [price, setPrice] = useState('');
  const [unit, setUnit] = useState('kg');
  const [availQty, setAvailQty] = useState('100');
  const [minQty, setMinQty] = useState('1');
  const [harvestDate, setHarvestDate] = useState('');
  const [isBulk, setIsBulk] = useState(false);
  const [bulkMin, setBulkMin] = useState('25');
  const [bulkPrice, setBulkPrice] = useState('');
  const [imageUrls, setImageUrls] = useState<string[]>([]);
  const [qaResult, setQaResult] = useState<any>(null);
  const [confirmedGrade, setConfirmedGrade] = useState<'A' | 'B' | 'C' | ''>('');
  const [pricingEst, setPricingEst] = useState<any>(null);

  React.useEffect(() => {
    if (profile?.farms?.[0] && !farmId) setFarmId(String(profile.farms[0].id));
  }, [profile]);

  React.useEffect(() => {
    if (categories?.[0] && !categoryId) setCategoryId(String(categories[0].id));
  }, [categories]);

  React.useEffect(() => {
    if (existing) {
      setFarmId(String(existing.farm_id));
      setCategoryId(String(existing.category_id));
      setName(existing.name);
      setVariety(existing.variety || '');
      setDescription(existing.description);
      setPrice(String(existing.price_per_unit));
      setUnit(existing.unit);
      setAvailQty(String(existing.available_quantity));
      setMinQty(String(existing.min_order_qty));
      setHarvestDate(existing.harvest_date || '');
      setIsBulk(existing.is_bulk_available);
      if (existing.bulk_min_qty) setBulkMin(String(existing.bulk_min_qty));
      if (existing.bulk_price_per_unit) setBulkPrice(String(existing.bulk_price_per_unit));
      setImageUrls(existing.images?.map((im: any) => im.image_url) || []);
      setConfirmedGrade(existing.effective_grade || '');
    }
  }, [existing]);

  const uploadImgMut = useMutation({
    mutationFn: async (file: File) => {
      const fd = new FormData();
      fd.append('folder', 'products');
      fd.append('file', file);
      return api.upload<{ image_url: string }>('/storage/upload/public', fd);
    },
    onSuccess: (res) => {
      setImageUrls((prev) => [...prev, res.image_url]);
      showToast('Image uploaded!', 'success');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  const qualityMut = useMutation({
    mutationFn: async (file: File) => {
      const fd = new FormData();
      fd.append('crop_type', name || 'Tomatoes');
      fd.append('file', file);
      return api.upload<any>('/ai/quality-assess', fd);
    },
    onSuccess: (res) => {
      setQaResult(res);
      setConfirmedGrade(res.suggested_grade);
      if (!imageUrls.includes(res.image_url)) setImageUrls((prev) => [...prev, res.image_url]);
      showToast(`AI suggested Grade ${res.suggested_grade} (Prototype CV Heuristic)`, 'info');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  const pricingMut = useMutation({
    mutationFn: () =>
      api.post<any>('/ai/pricing/recommend', {
        crop_name: name || 'Tomatoes',
        variety: variety || undefined,
        grade: confirmedGrade || 'B',
        unit,
        quantity: Number(availQty || 50),
      }),
    onSuccess: (res) => {
      setPricingEst(res);
      if (!price) setPrice(String(res.suggested_regular_price));
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  const saveMut = useMutation({
    mutationFn: () => {
      const payload = {
        farm_id: Number(farmId),
        category_id: Number(categoryId),
        name,
        variety: variety || null,
        description,
        price_per_unit: Number(price),
        unit,
        available_quantity: Number(availQty),
        min_order_qty: Number(minQty),
        harvest_date: harvestDate || null,
        is_bulk_available: isBulk,
        bulk_min_qty: isBulk ? Number(bulkMin) : null,
        bulk_price_per_unit: isBulk ? Number(bulkPrice) : null,
        ai_grade: qaResult?.suggested_grade || undefined,
        farmer_confirmed_grade: confirmedGrade || undefined,
        quality_assessment_id: qaResult?.id || undefined,
        image_urls: imageUrls,
        submit_for_listing: true,
      };
      return isEdit ? api.patch(`/farmer/products/${id}`, payload) : api.post('/farmer/products', payload);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['farmer-products'] });
      showToast(isEdit ? 'Product updated!' : 'Product listing submitted!', 'success');
      navigate('/farmer/products');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  if (!profile?.farms?.length) {
    return (
      <PortalLayout role="farmer" title={isEdit ? 'Edit Product' : 'Add Product'}>
        <EmptyState
          title="Farm profile required before listing"
          description="Complete your farm onboarding details (location, PIN serviceability) first."
          action={<Link to="/farmer/onboarding"><Button>Complete Farm Onboarding</Button></Link>}
        />
      </PortalLayout>
    );
  }

  return (
    <PortalLayout role="farmer" title={isEdit ? 'Edit Produce Listing' : 'Add New Produce Listing'}>
      <form
        className="grid grid-cols-1 lg:grid-cols-12 gap-6"
        onSubmit={(e) => {
          e.preventDefault();
          saveMut.mutate();
        }}
      >
        <div className="lg:col-span-7 space-y-5">
          <Card className="p-6 space-y-4">
            <h2 className="font-display text-lg font-bold">Produce Information</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Farm *</label>
                <select value={farmId} onChange={(e) => setFarmId(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm bg-white">
                  {profile.farms.map((f: any) => <option key={f.id} value={f.id}>{f.farm_name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Category *</label>
                <select value={categoryId} onChange={(e) => setCategoryId(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm bg-white">
                  {(categories || []).map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Product Name *</label>
                <input required value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g., Nashik Vine Tomatoes" className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Variety</label>
                <input value={variety} onChange={(e) => setVariety(e.target.value)} placeholder="e.g., Vaishali Hybrid" className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Selling Price (₹) *</label>
                <input required type="number" step="0.5" min="1" value={price} onChange={(e) => setPrice(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Unit *</label>
                <select value={unit} onChange={(e) => setUnit(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm bg-white">
                  <option value="kg">kg</option>
                  <option value="quintal">quintal</option>
                  <option value="tonne">tonne</option>
                  <option value="crate">crate</option>
                  <option value="bunch">bunch</option>
                  <option value="piece">piece</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Available Stock ({unit}) *</label>
                <input required type="number" step="0.5" min="0" value={availQty} onChange={(e) => setAvailQty(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Min Order Qty ({unit}) *</label>
                <input required type="number" step="0.5" min="0.5" value={minQty} onChange={(e) => setMinQty(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Harvest Date</label>
                <input type="date" value={harvestDate} onChange={(e) => setHarvestDate(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Confirmed Quality Grade</label>
                <select value={confirmedGrade} onChange={(e) => setConfirmedGrade(e.target.value as any)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm bg-white">
                  <option value="">Not graded</option>
                  <option value="A">Grade A — Premium visual quality</option>
                  <option value="B">Grade B — Good visual quality</option>
                  <option value="C">Grade C — Visible blemishes / budget</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold mb-1">Description *</label>
              <textarea required minLength={10} rows={3} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Describe freshness, packing, harvest timing..." className="w-full p-3 rounded-xl border border-cc-border text-sm" />
            </div>

            <label className="inline-flex items-center gap-2 text-sm font-semibold">
              <input type="checkbox" checked={isBulk} onChange={(e) => setIsBulk(e.target.checked)} />
              Offer discounted bulk tier for restaurants & wholesale buyers
            </label>
            {isBulk && (
              <div className="grid grid-cols-2 gap-3 p-3 rounded-xl bg-cc-bg border border-cc-border">
                <div>
                  <label className="block text-xs font-semibold mb-1">Bulk Min Qty ({unit})</label>
                  <input type="number" value={bulkMin} onChange={(e) => setBulkMin(e.target.value)} className="w-full h-10 px-3 rounded-lg border border-cc-border bg-white text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Bulk Price (₹/{unit})</label>
                  <input required={isBulk} type="number" step="0.5" value={bulkPrice} onChange={(e) => setBulkPrice(e.target.value)} className="w-full h-10 px-3 rounded-lg border border-cc-border bg-white text-sm" />
                </div>
              </div>
            )}
          </Card>

          <Card className="p-6 space-y-3">
            <h3 className="font-display font-bold text-base">Product Photos</h3>
            <label className="inline-flex items-center gap-2 min-h-[44px] px-4 rounded-xl border border-cc-border bg-cc-bg hover:bg-cc-soft cursor-pointer text-sm font-semibold">
              <Upload className="w-4 h-4 text-cc-primary" />
              <span>Upload Produce Photo</span>
              <input
                type="file"
                accept=".jpg,.jpeg,.png,.webp"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) uploadImgMut.mutate(f);
                }}
              />
            </label>
            {imageUrls.length > 0 && (
              <div className="flex flex-wrap gap-2.5 pt-2">
                {imageUrls.map((url, idx) => (
                  <img key={idx} src={url} alt={`Uploaded ${idx + 1}`} className="w-20 h-20 rounded-xl object-cover border border-cc-border" />
                ))}
              </div>
            )}
          </Card>

          <Button type="submit" size="lg" className="w-full" loading={saveMut.isPending}>
            {isEdit ? 'Save Product Changes' : 'Publish Produce Listing'}
          </Button>
        </div>

        {/* AI Quality + Smart Pricing Workbench */}
        <div className="lg:col-span-5 space-y-5">
          <Card className="p-5 space-y-3">
            <div className="flex items-center gap-2 font-display font-bold text-base text-cc-primary">
              <Camera className="w-5 h-5" /> AI Produce Quality Grader
            </div>
            <p className="text-xs text-cc-muted">
              Upload a produce photo to run our prototype CV surface heuristic (Tomatoes, Potatoes, Onions, Apples, Bananas, Mangoes).
            </p>
            <label className="inline-flex items-center justify-center gap-2 w-full min-h-[44px] rounded-xl bg-cc-soft text-cc-primary font-semibold text-sm cursor-pointer hover:bg-cc-secondary/20">
              <Sparkles className="w-4 h-4" />
              <span>{qualityMut.isPending ? 'Analyzing Image...' : 'Analyze Image for Suggested Grade'}</span>
              <input
                type="file"
                accept=".jpg,.jpeg,.png,.webp"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) qualityMut.mutate(f);
                }}
              />
            </label>
            {qaResult && (
              <div className="p-3.5 rounded-xl bg-cc-bg border border-cc-border space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-bold">Suggested Grade: <GradeBadge grade={qaResult.suggested_grade} /></span>
                  <span className="text-cc-muted">Signal: {Math.round((qaResult.confidence_score || 0.7) * 100)}%</span>
                </div>
                <ul className="list-disc pl-4 space-y-0.5 text-cc-text">
                  {qaResult.visual_observations.map((ob: string) => <li key={ob}>{ob}</li>)}
                  {qaResult.detected_defects.map((df: string) => <li key={df} className="text-amber-800">{df}</li>)}
                </ul>
                <p className="text-[11px] text-cc-muted border-t border-cc-border pt-2">{qaResult.disclaimer}</p>
              </div>
            )}
          </Card>

          <Card className="p-5 space-y-3">
            <div className="flex items-center gap-2 font-display font-bold text-base text-cc-primary">
              <IndianRupee className="w-5 h-5" /> AI Smart Pricing Guide
            </div>
            <p className="text-xs text-cc-muted">
              Computes min, regular, and premium INR prices from comparable CropCart listings and order history.
            </p>
            <Button type="button" variant="outline" className="w-full" loading={pricingMut.isPending} onClick={() => pricingMut.mutate()}>
              Get Price Recommendation
            </Button>
            {pricingEst && (
              <div className="p-3.5 rounded-xl bg-cc-bg border border-cc-border space-y-2 text-xs">
                <div className="grid grid-cols-3 gap-2 text-center">
                  <button type="button" onClick={() => setPrice(String(pricingEst.suggested_min_price))} className="p-2 rounded-lg bg-white border border-cc-border hover:border-cc-primary">
                    <div className="text-[10px] text-cc-muted">Min</div>
                    <div className="font-bold text-cc-text">₹{pricingEst.suggested_min_price}</div>
                  </button>
                  <button type="button" onClick={() => setPrice(String(pricingEst.suggested_regular_price))} className="p-2 rounded-lg bg-cc-soft border border-cc-primary">
                    <div className="text-[10px] text-cc-primary font-semibold">Regular</div>
                    <div className="font-bold text-cc-primary">₹{pricingEst.suggested_regular_price}</div>
                  </button>
                  <button type="button" onClick={() => setPrice(String(pricingEst.suggested_premium_price))} className="p-2 rounded-lg bg-white border border-cc-border hover:border-cc-primary">
                    <div className="text-[10px] text-cc-muted">Premium</div>
                    <div className="font-bold text-cc-text">₹{pricingEst.suggested_premium_price}</div>
                  </button>
                </div>
                <p className="text-cc-text">{pricingEst.reasoning}</p>
                <div className="text-[11px] text-cc-muted">
                  Reliability: <strong>{pricingEst.reliability_indicator}</strong> · {pricingEst.data_source}
                </div>
              </div>
            )}
          </Card>
        </div>
      </form>
    </PortalLayout>
  );
}

export function FarmerOrdersPage() {
  const { showToast } = useToast();
  const qc = useQueryClient();

  const { data: orders, isLoading } = useQuery({ queryKey: ['farmer-orders'], queryFn: () => api.get<any[]>('/orders') });
  const { data: quotes } = useQuery({ queryKey: ['farmer-quotes'], queryFn: () => api.get<any[]>('/farmer/quotes') });

  const transitionMut = useMutation({
    mutationFn: ({ id, next_status, note }: any) => api.post(`/orders/${id}/transition`, { next_status, note }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['farmer-orders'] });
      qc.invalidateQueries({ queryKey: ['farmer-dashboard'] });
      showToast('Order status updated!', 'success');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  const quoteRespMut = useMutation({
    mutationFn: ({ id, status, price }: any) =>
      api.patch(`/farmer/quotes/${id}`, { status, farmer_quoted_price: price }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['farmer-quotes'] });
      showToast('Quote response sent!', 'success');
    },
  });

  return (
    <PortalLayout role="farmer" title="Farmer Orders & Quotes">
      <div className="space-y-6">
        <div className="space-y-4">
          <h2 className="font-display text-xl font-bold">Incoming Orders</h2>
          {isLoading ? (
            <Skeleton className="h-48" />
          ) : !orders?.length ? (
            <EmptyState
              title="No incoming orders yet"
              description="When buyers order your produce, you can accept, prepare, and mark delivery or pickup readiness right here."
            />
          ) : (
            orders.map((o) => (
              <Card key={o.id} className="p-5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-cc-border">
                  <div>
                    <div className="font-display font-bold text-base">{o.order_number}</div>
                    <div className="text-xs text-cc-muted">
                      Buyer: {o.buyer_name} · {o.fulfilment_method} · {formatISTDateTime(o.created_at)}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={o.order_status} />
                    <StatusBadge status={o.payment_status} />
                    <span className="font-bold text-cc-primary tabular-nums">{formatINR(o.farmer_net_amount)} net</span>
                  </div>
                </div>

                <div className="text-sm space-y-1">
                  {o.items.map((it: any) => (
                    <div key={it.id} className="flex justify-between">
                      <span>{it.product_name_snapshot} × {formatQty(it.quantity, it.unit_snapshot)}</span>
                      <span className="font-semibold tabular-nums">{formatINR(it.line_total)}</span>
                    </div>
                  ))}
                  {o.buyer_notes && <div className="text-xs text-cc-muted pt-1">Note: {o.buyer_notes}</div>}
                </div>

                <div className="flex flex-wrap gap-2 pt-2">
                  {o.order_status === 'pending_acceptance' && (
                    <>
                      <Button size="sm" onClick={() => transitionMut.mutate({ id: o.id, next_status: 'accepted', note: 'Accepted by farmer' })}>
                        Accept Order
                      </Button>
                      <Button size="sm" variant="danger" onClick={() => transitionMut.mutate({ id: o.id, next_status: 'rejected', note: 'Out of harvest capacity' })}>
                        Reject
                      </Button>
                    </>
                  )}
                  {o.order_status === 'accepted' && (
                    <Button size="sm" onClick={() => transitionMut.mutate({ id: o.id, next_status: 'processing', note: 'Harvesting & packing produce' })}>
                      Start Processing
                    </Button>
                  )}
                  {['accepted', 'processing'].includes(o.order_status) && (
                    <Button
                      size="sm"
                      onClick={() =>
                        transitionMut.mutate({
                          id: o.id,
                          next_status: o.fulfilment_method === 'pickup' ? 'ready_for_pickup' : 'out_for_delivery',
                          note: o.fulfilment_method === 'pickup' ? 'Ready for pickup at farm' : 'Dispatched for delivery',
                        })
                      }
                    >
                      {o.fulfilment_method === 'pickup' ? 'Mark Ready for Pickup' : 'Mark Out for Delivery'}
                    </Button>
                  )}
                  {['ready_for_pickup', 'out_for_delivery'].includes(o.order_status) && (
                    <Button size="sm" variant="secondary" onClick={() => transitionMut.mutate({ id: o.id, next_status: 'delivered', note: 'Delivered / handed over' })}>
                      Mark Delivered
                    </Button>
                  )}
                </div>
              </Card>
            ))
          )}
        </div>

        {quotes && quotes.length > 0 && (
          <Card className="p-5 space-y-3">
            <h2 className="font-display font-bold text-lg">Business Bulk Quote Requests</h2>
            <div className="divide-y divide-cc-border">
              {quotes.map((q) => (
                <div key={q.id} className="py-3 flex flex-wrap items-center justify-between gap-2 text-sm">
                  <div>
                    <div className="font-bold">{q.product_name} · {q.requested_qty} {q.unit}</div>
                    <div className="text-xs text-cc-muted">{q.buyer_name} · PIN {q.delivery_pincode} · Target ₹{q.target_price || 'Open'}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={q.status} />
                    {q.status === 'pending' && (
                      <Button size="sm" onClick={() => quoteRespMut.mutate({ id: q.id, status: 'quoted', price: q.target_price || 35 })}>
                        Quote Target Price
                      </Button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </Card>
        )}
      </div>
    </PortalLayout>
  );
}

export function FarmerInventoryPage() {
  const { showToast } = useToast();
  const qc = useQueryClient();
  const { data: products, isLoading } = useQuery({ queryKey: ['farmer-products'], queryFn: () => api.get<any[]>('/farmer/products') });
  const [draftStock, setDraftStock] = useState<Record<number, string>>({});

  const stockMut = useMutation({
    mutationFn: ({ id, qty }: { id: number; qty: number }) => api.patch(`/farmer/products/${id}/stock`, { available_quantity: qty }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['farmer-products'] });
      showToast('Inventory updated!', 'success');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  return (
    <PortalLayout role="farmer" title="Inventory Management">
      {isLoading ? <Skeleton className="h-48" /> : (
        <Card className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-cc-bg border-b border-cc-border text-xs uppercase text-cc-muted">
              <tr>
                <th className="p-4">Product</th>
                <th className="p-4">Status</th>
                <th className="p-4">Reserved</th>
                <th className="p-4">Available Stock</th>
                <th className="p-4">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-cc-border">
              {(products || []).map((p) => (
                <tr key={p.id}>
                  <td className="p-4 font-semibold">{p.name} ({p.unit})</td>
                  <td className="p-4"><StatusBadge status={p.listing_status} /></td>
                  <td className="p-4 tabular-nums">{formatQty(p.reserved_quantity, p.unit)}</td>
                  <td className="p-4">
                    <input
                      type="number"
                      step="0.5"
                      min="0"
                      value={draftStock[p.id] ?? String(p.available_quantity)}
                      onChange={(e) => setDraftStock((d) => ({ ...d, [p.id]: e.target.value }))}
                      className="w-28 h-10 px-2.5 rounded-lg border border-cc-border tabular-nums"
                    />
                  </td>
                  <td className="p-4">
                    <Button
                      size="sm"
                      onClick={() => stockMut.mutate({ id: p.id, qty: Number(draftStock[p.id] ?? p.available_quantity) })}
                    >
                      Save Stock
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </PortalLayout>
  );
}

export function FarmerEarningsPage() {
  const { data, isLoading } = useQuery({ queryKey: ['farmer-earnings'], queryFn: () => api.get<any>('/farmer/earnings') });

  return (
    <PortalLayout role="farmer" title="Earnings & Payout Ledger">
      {isLoading ? <Skeleton className="h-64" /> : (
        <div className="space-y-6">
          <Card className="p-4 bg-amber-50 border-amber-200 text-xs text-amber-950">
            <strong>Transparency Notice:</strong> {data?.payout_notice}
          </Card>

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="p-5">
              <div className="text-xs text-cc-muted font-semibold">Gross Sales</div>
              <div className="font-display text-2xl font-extrabold text-cc-text mt-1 tabular-nums">{formatINR(data?.gross_sales)}</div>
            </Card>
            <Card className="p-5">
              <div className="text-xs text-cc-muted font-semibold">Platform Commission</div>
              <div className="font-display text-2xl font-extrabold text-cc-muted mt-1 tabular-nums">{formatINR(data?.commission_deducted)}</div>
            </Card>
            <Card className="p-5">
              <div className="text-xs text-cc-muted font-semibold">Net Completed</div>
              <div className="font-display text-2xl font-extrabold text-cc-primary mt-1 tabular-nums">{formatINR(data?.net_earned_completed)}</div>
            </Card>
            <Card className="p-5">
              <div className="text-xs text-cc-muted font-semibold">Demo Settled</div>
              <div className="font-display text-2xl font-extrabold text-emerald-700 mt-1 tabular-nums">{formatINR(data?.demo_settled_total)}</div>
            </Card>
          </div>

          <Card className="p-6">
            <h3 className="font-display font-bold text-lg mb-4">Payout Ledger</h3>
            {!data?.payouts?.length ? (
              <p className="text-sm text-cc-muted">No payout records yet.</p>
            ) : (
              <div className="divide-y divide-cc-border">
                {data.payouts.map((p: any) => (
                  <div key={p.id} className="py-3 flex flex-wrap items-center justify-between gap-2 text-sm">
                    <div>
                      <div className="font-bold">{p.reference_code}</div>
                      <div className="text-xs text-cc-muted">{formatISTDateTime(p.created_at)} · {p.notes || 'Demo payout record'}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={p.status} />
                      <span className="font-bold text-cc-primary tabular-nums">{formatINR(p.net_amount)}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}
    </PortalLayout>
  );
}

export function FarmerAiInsightsPage() {
  const { data, isLoading } = useQuery({ queryKey: ['farmer-demand'], queryFn: () => api.get<any>('/ai/demand/insights') });

  return (
    <PortalLayout role="farmer" title="AI Demand & Pricing Insights">
      {isLoading ? <Skeleton className="h-64" /> : (
        <div className="space-y-6">
          <Card className="p-4 bg-cc-soft border-cc-border text-sm text-cc-primary">
            <strong>Data Sufficiency Note:</strong> {data?.sufficiency_notice}
          </Card>

          <Card className="p-6">
            <h2 className="font-display font-bold text-lg mb-4 flex items-center gap-2">
              <TrendingUp className="w-5 h-5 text-cc-primary" /> Crop Demand Index (Platform History)
            </h2>
            {data?.top_demand_crops?.length > 0 ? (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.top_demand_crops.slice(0, 7)}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E7DF" />
                    <XAxis dataKey="crop_name" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="demand_index" fill="#1E5B42" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="text-sm text-cc-muted">Insufficient orders for demand chart.</p>
            )}
          </Card>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <Card className="p-5 space-y-3">
              <h3 className="font-display font-bold text-base">Potential Stock Shortage Risks</h3>
              {!data?.shortage_alerts?.length ? (
                <p className="text-xs text-cc-muted">No imminent shortage flags right now.</p>
              ) : (
                data.shortage_alerts.map((al: any) => (
                  <div key={al.crop_name} className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs">
                    <div className="font-bold text-amber-950">{al.crop_name} (Risk: {al.risk})</div>
                    <div className="text-amber-900 mt-0.5">{al.note}</div>
                  </div>
                ))
              )}
            </Card>
            <Card className="p-5 space-y-3">
              <h3 className="font-display font-bold text-base">Your Product Velocity</h3>
              {!data?.farmer_specific_insights?.length ? (
                <p className="text-xs text-cc-muted">List products to see product-level insights.</p>
              ) : (
                data.farmer_specific_insights.map((fi: any) => (
                  <div key={fi.product_id} className="p-3 rounded-xl bg-cc-bg border border-cc-border text-xs">
                    <div className="font-bold">{fi.name} ({fi.available_quantity} {fi.unit})</div>
                    <div className="text-cc-muted mt-0.5">{fi.recommendation}</div>
                  </div>
                ))
              )}
            </Card>
          </div>
        </div>
      )}
    </PortalLayout>
  );
}
