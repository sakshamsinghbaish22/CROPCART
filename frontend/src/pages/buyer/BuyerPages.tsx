import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertCircle,
  ArrowRight,
  Briefcase,
  CheckCircle2,
  CreditCard,
  Heart,
  PackageCheck,
  ShoppingBag,
  ShoppingCart,
  Star,
  Trash2,
  XCircle,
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
  Modal,
  Skeleton,
  StatusBadge,
} from '../../components/ui/Primitives';
import { useToast } from '../../components/ui/Toast';

export function BuyerDashboardPage() {
  const { user } = useAuth();
  const { data, isLoading } = useQuery({
    queryKey: ['buyer-dashboard'],
    queryFn: () => api.get<any>('/buyer/dashboard'),
  });

  return (
    <PortalLayout role="buyer" title="Buyer Home">
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-2xl font-extrabold text-cc-text">
              Namaste, {user?.full_name}
            </h2>
            <p className="text-sm text-cc-muted">
              {user?.buyer_type === 'business'
                ? 'Manage bulk farm orders, quote requests, and deliveries.'
                : 'Browse fresh Indian produce and track your direct-from-farm orders.'}
            </p>
          </div>
          <Link to="/marketplace">
            <Button>Explore Fresh Produce <ArrowRight className="w-4 h-4" /></Button>
          </Link>
        </div>

        {isLoading ? (
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-28" />)}
          </div>
        ) : (
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="p-5">
              <div className="text-xs font-semibold text-cc-muted">Total Orders</div>
              <div className="font-display text-2xl font-extrabold text-cc-primary mt-1 tabular-nums">{data?.total_orders ?? 0}</div>
            </Card>
            <Card className="p-5">
              <div className="text-xs font-semibold text-cc-muted">Active Orders</div>
              <div className="font-display text-2xl font-extrabold text-cc-text mt-1 tabular-nums">{data?.active_orders_count ?? 0}</div>
            </Card>
            <Card className="p-5">
              <div className="text-xs font-semibold text-cc-muted">Saved Items</div>
              <div className="font-display text-2xl font-extrabold text-cc-text mt-1 tabular-nums">{data?.saved_items_count ?? 0}</div>
            </Card>
            <Card className="p-5">
              <div className="text-xs font-semibold text-cc-muted">Total Spent</div>
              <div className="font-display text-2xl font-extrabold text-cc-primary mt-1 tabular-nums">{formatINRCompact(data?.total_spent_inr)}</div>
            </Card>
          </div>
        )}

        <Card className="p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-display text-lg font-bold">Recent Orders</h3>
            <Link to="/buyer/orders" className="text-sm font-semibold text-cc-primary hover:underline">View all</Link>
          </div>
          {!data?.recent_orders?.length ? (
            <EmptyState
              icon={<ShoppingBag className="w-6 h-6" />}
              title="No orders placed yet"
              description="Explore the CropCart marketplace and order directly from verified Indian farmers."
              action={<Link to="/marketplace"><Button>Browse Marketplace</Button></Link>}
            />
          ) : (
            <div className="divide-y divide-cc-border">
              {data.recent_orders.map((o: any) => (
                <div key={o.id} className="py-3.5 flex flex-wrap items-center justify-between gap-3 text-sm">
                  <div>
                    <div className="font-bold text-cc-text">{o.order_number}</div>
                    <div className="text-xs text-cc-muted">{formatISTDateTime(o.created_at)} · {o.fulfilment_method}</div>
                  </div>
                  <div className="flex items-center gap-2.5">
                    <StatusBadge status={o.order_status} />
                    <StatusBadge status={o.payment_status} />
                    <span className="font-bold text-cc-primary tabular-nums">{formatINR(o.total_amount)}</span>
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

export function BuyerOnboardingPage() {
  const { user, refreshUser } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const { data: profileData } = useQuery({
    queryKey: ['buyer-profile'],
    queryFn: () => api.get<any>('/buyer/profile'),
  });

  const [buyerType, setBuyerType] = useState<'consumer' | 'business'>(user?.buyer_type || 'consumer');
  const [address, setAddress] = useState('');
  const [city, setCity] = useState('');
  const [district, setDistrict] = useState('');
  const [stateVal, setStateVal] = useState('');
  const [pincode, setPincode] = useState('');
  const [businessName, setBusinessName] = useState('');
  const [businessType, setBusinessType] = useState('restaurant');
  const [monthlyVol, setMonthlyVol] = useState('');

  React.useEffect(() => {
    if (profileData?.buyer_profile) {
      const bp = profileData.buyer_profile;
      setBuyerType(profileData.buyer_type || 'consumer');
      if (bp.default_address_line) setAddress(bp.default_address_line);
      if (bp.city) setCity(bp.city);
      if (bp.district) setDistrict(bp.district);
      if (bp.state) setStateVal(bp.state);
      if (bp.pincode) setPincode(bp.pincode);
    }
    if (profileData?.business_profile) {
      setBusinessName(profileData.business_profile.business_name || '');
      setBusinessType(profileData.business_profile.business_type || 'restaurant');
      setMonthlyVol(profileData.business_profile.typical_monthly_volume || '');
    }
  }, [profileData]);

  const saveMut = useMutation({
    mutationFn: () =>
      api.put('/buyer/onboarding', {
        buyer_type: buyerType,
        default_address_line: address,
        city,
        district,
        state: stateVal,
        pincode,
        business_name: buyerType === 'business' ? businessName : undefined,
        business_type: businessType,
        typical_monthly_volume: monthlyVol,
      }),
    onSuccess: async () => {
      await refreshUser();
      showToast('Buyer profile saved!', 'success');
      navigate('/buyer/dashboard');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  return (
    <PortalLayout role="buyer" title="Buyer Profile & Onboarding">
      <Card className="p-6 max-w-2xl">
        <h2 className="font-display text-xl font-bold text-cc-text">Complete Your Delivery Profile</h2>
        <p className="text-sm text-cc-muted mt-1">Used to verify farm delivery PIN codes and speed up checkout.</p>

        <form
          className="mt-6 space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            saveMut.mutate();
          }}
        >
          <div className="grid grid-cols-2 gap-3">
            <button
              type="button"
              onClick={() => setBuyerType('consumer')}
              className={`min-h-[44px] rounded-xl border text-sm font-semibold ${buyerType === 'consumer' ? 'bg-cc-primary text-white border-cc-primary' : 'bg-white border-cc-border'}`}
            >
              Individual Consumer
            </button>
            <button
              type="button"
              onClick={() => setBuyerType('business')}
              className={`min-h-[44px] rounded-xl border text-sm font-semibold ${buyerType === 'business' ? 'bg-cc-primary text-white border-cc-primary' : 'bg-white border-cc-border'}`}
            >
              Business / Bulk Buyer
            </button>
          </div>

          {buyerType === 'business' && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 p-4 rounded-xl bg-cc-bg border border-cc-border">
              <div>
                <label className="block text-xs font-semibold mb-1">Business Name *</label>
                <input required value={businessName} onChange={(e) => setBusinessName(e.target.value)} className="w-full h-10 px-3 rounded-lg border border-cc-border bg-white text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Business Type</label>
                <select value={businessType} onChange={(e) => setBusinessType(e.target.value)} className="w-full h-10 px-3 rounded-lg border border-cc-border bg-white text-sm">
                  <option value="restaurant">Restaurant</option>
                  <option value="grocery_store">Grocery Store</option>
                  <option value="retailer">Retailer</option>
                  <option value="bulk_purchaser">Bulk Purchaser</option>
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold mb-1">Estimated Monthly Volume</label>
                <input value={monthlyVol} onChange={(e) => setMonthlyVol(e.target.value)} placeholder="e.g. 500 kg vegetables / month" className="w-full h-10 px-3 rounded-lg border border-cc-border bg-white text-sm" />
              </div>
            </div>
          )}

          <div>
            <label className="block text-sm font-semibold mb-1">Street / House / Plot Address *</label>
            <input required value={address} onChange={(e) => setAddress(e.target.value)} className="w-full h-11 px-3.5 rounded-xl border border-cc-border text-sm" />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-sm font-semibold mb-1">City / Town *</label>
              <input required value={city} onChange={(e) => setCity(e.target.value)} className="w-full h-11 px-3.5 rounded-xl border border-cc-border text-sm" />
            </div>
            <div>
              <label className="block text-sm font-semibold mb-1">District *</label>
              <input required value={district} onChange={(e) => setDistrict(e.target.value)} className="w-full h-11 px-3.5 rounded-xl border border-cc-border text-sm" />
            </div>
            <div>
              <label className="block text-sm font-semibold mb-1">State *</label>
              <input required value={stateVal} onChange={(e) => setStateVal(e.target.value)} className="w-full h-11 px-3.5 rounded-xl border border-cc-border text-sm" />
            </div>
            <div>
              <label className="block text-sm font-semibold mb-1">6-Digit PIN Code *</label>
              <input required value={pincode} onChange={(e) => setPincode(e.target.value)} className="w-full h-11 px-3.5 rounded-xl border border-cc-border text-sm" />
            </div>
          </div>

          <Button type="submit" size="lg" loading={saveMut.isPending}>Save Profile</Button>
        </form>
      </Card>
    </PortalLayout>
  );
}

export function CartPage() {
  const qc = useQueryClient();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const { data: cart, isLoading } = useQuery({
    queryKey: ['cart'],
    queryFn: () => api.get<any>('/cart'),
  });

  const updateMut = useMutation({
    mutationFn: ({ id, quantity, fulfilment_preference }: any) =>
      api.patch(`/cart/items/${id}`, { quantity, fulfilment_preference }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['cart'] }),
    onError: (err: any) => showToast(err.message, 'error'),
  });

  const removeMut = useMutation({
    mutationFn: (id: number) => api.delete(`/cart/items/${id}`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['cart'] });
      showToast('Item removed from cart', 'info');
    },
  });

  return (
    <PortalLayout role="buyer" title="Shopping Cart">
      {isLoading ? (
        <Skeleton className="h-64" />
      ) : !cart?.farmer_groups?.length ? (
        <EmptyState
          icon={<ShoppingCart className="w-6 h-6" />}
          title="Your CropCart is empty"
          description="Add fresh produce from one or more farmers to start a multi-farmer checkout."
          action={<Link to="/marketplace"><Button>Explore Produce</Button></Link>}
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-8 space-y-5">
            {cart.warnings?.length > 0 && (
              <Card className="p-4 border-amber-300 bg-amber-50 text-amber-950 text-sm">
                {cart.warnings.map((w: string) => <div key={w}>{w}</div>)}
              </Card>
            )}
            {cart.farmer_groups.map((grp: any) => (
              <Card key={grp.farmer_id} className="p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-cc-border">
                  <div>
                    <div className="font-display font-bold text-base text-cc-primary">{grp.farm_name}</div>
                    <div className="text-xs text-cc-muted">Farmer: {grp.farmer_name} · PIN {grp.farm_pincode}</div>
                  </div>
                  <div className="text-sm font-bold tabular-nums">Subtotal: {formatINR(grp.farmer_subtotal)}</div>
                </div>

                <div className="divide-y divide-cc-border">
                  {grp.items.map((item: any) => (
                    <div key={item.id} className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                      <div className="flex items-center gap-3">
                        {item.image_url && (
                          <img src={item.image_url} alt={item.product_name} className="w-16 h-16 rounded-xl object-cover border border-cc-border shrink-0" />
                        )}
                        <div>
                          <Link to={`/products/${item.product_id}`} className="font-bold text-sm text-cc-text hover:text-cc-primary">
                            {item.product_name}
                          </Link>
                          <div className="text-xs text-cc-muted">
                            {formatINRCompact(item.unit_price)}/{item.unit} · Avail: {formatQty(item.available_quantity, item.unit)}
                          </div>
                          {item.is_bulk_price_applied && <Badge tone="blue">Bulk discount active</Badge>}
                        </div>
                      </div>

                      <div className="flex items-center gap-2.5">
                        <input
                          type="number"
                          min={item.min_order_qty}
                          max={item.available_quantity}
                          step="0.5"
                          defaultValue={item.quantity}
                          onBlur={(e) => {
                            const val = Number(e.target.value);
                            if (val > 0 && val !== item.quantity) {
                              updateMut.mutate({ id: item.id, quantity: val });
                            }
                          }}
                          className="w-20 h-10 px-2.5 rounded-xl border border-cc-border text-sm tabular-nums"
                        />
                        <span className="font-bold text-sm tabular-nums w-24 text-right">
                          {formatINR(item.line_total)}
                        </span>
                        <button
                          type="button"
                          onClick={() => removeMut.mutate(item.id)}
                          aria-label={`Remove ${item.product_name}`}
                          className="min-w-[40px] min-h-[40px] rounded-xl text-cc-muted hover:text-red-600 hover:bg-red-50 flex items-center justify-center"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </Card>
            ))}
          </div>

          <div className="lg:col-span-4">
            <Card className="p-6 space-y-4 sticky top-20">
              <h2 className="font-display text-lg font-bold">Order Summary</h2>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between text-cc-muted">
                  <span>Farmers in cart</span>
                  <span className="font-semibold text-cc-text">{cart.farmer_count}</span>
                </div>
                <div className="flex justify-between text-cc-muted">
                  <span>Produce subtotal</span>
                  <span className="font-bold text-cc-text tabular-nums">{formatINR(cart.subtotal)}</span>
                </div>
                <div className="text-xs text-cc-muted pt-1">
                  Delivery fees & pickup options are calculated per farmer at checkout.
                </div>
              </div>
              <Button size="lg" className="w-full" onClick={() => navigate('/checkout')}>
                Proceed to Multi-Farmer Checkout <ArrowRight className="w-4 h-4" />
              </Button>
            </Card>
          </div>
        </div>
      )}
    </PortalLayout>
  );
}

export function CheckoutPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const { data: cart } = useQuery({ queryKey: ['cart'], queryFn: () => api.get<any>('/cart') });
  const { data: profileData } = useQuery({ queryKey: ['buyer-profile'], queryFn: () => api.get<any>('/buyer/profile') });

  const [recipientName, setRecipientName] = useState(user?.full_name || '');
  const [phone, setPhone] = useState(user?.phone || '');
  const [addressLine, setAddressLine] = useState('');
  const [city, setCity] = useState('');
  const [district, setDistrict] = useState('');
  const [stateVal, setStateVal] = useState('');
  const [pincode, setPincode] = useState('');
  const [buyerNotes, setBuyerNotes] = useState('');
  const [fulfilmentMap, setFulfilmentMap] = useState<Record<string, string>>({});

  const [checkoutError, setCheckoutError] = useState('');

  React.useEffect(() => {
    if (user) {
      setRecipientName((prev) => prev || user.full_name || '');
      setPhone((prev) => prev || user.phone || '');
    }
  }, [user]);

  React.useEffect(() => {
    const bp = profileData?.buyer_profile;
    if (bp) {
      if (bp.default_address_line) setAddressLine(bp.default_address_line);
      if (bp.city) setCity(bp.city);
      if (bp.district) setDistrict(bp.district);
      if (bp.state) setStateVal(bp.state);
      if (bp.pincode) setPincode(bp.pincode);
    }
  }, [profileData]);

  const checkoutMut = useMutation({
    mutationFn: () => {
      setCheckoutError('');
      return api.post<any>(
        '/checkout',
        {
          shipping_address: {
            recipient_name: recipientName,
            phone,
            address_line: addressLine,
            city,
            district,
            state: stateVal,
            pincode,
          },
          fulfilment_by_farmer: fulfilmentMap,
          buyer_notes: buyerNotes || undefined,
          idempotency_key: `chk_${user?.id}_${Date.now()}`,
        }
      );
    },
    onSuccess: (group) => {
      qc.invalidateQueries({ queryKey: ['cart'] });
      qc.invalidateQueries({ queryKey: ['orders'] });
      showToast(`Created ${group.orders.length} seller order(s)! Proceed with demo payment.`, 'success');
      navigate(`/payment-result?groupId=${group.id}`);
    },
    onError: (err: any) => {
      setCheckoutError(err.message || 'Checkout validation failed');
      showToast(err.message || 'Checkout validation failed', 'error');
    },
  });

  if (!cart?.farmer_groups?.length) {
    return (
      <PortalLayout role="buyer" title="Multi-Farmer Checkout">
        <EmptyState
          title="No items in cart for checkout"
          description="Add products to your cart before proceeding to checkout."
          action={<Link to="/marketplace"><Button>Browse Produce</Button></Link>}
        />
      </PortalLayout>
    );
  }

  const estDelivery = cart.farmer_groups.reduce((sum: number, g: any) => {
    const method = fulfilmentMap[String(g.farmer_id)] || 'delivery';
    return sum + (method === 'pickup' ? 0 : Number(g.delivery_fee || 0));
  }, 0);

  return (
    <PortalLayout role="buyer" title="Multi-Farmer Checkout">
      <form
        className="grid grid-cols-1 lg:grid-cols-12 gap-6"
        onSubmit={(e) => {
          e.preventDefault();
          checkoutMut.mutate();
        }}
      >
        <div className="lg:col-span-7 space-y-5">
          <Card className="p-6 space-y-4">
            <h2 className="font-display text-lg font-bold">1. Delivery / Contact Details</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Recipient Name *</label>
                <input required value={recipientName} onChange={(e) => setRecipientName(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Mobile (+91) *</label>
                <input required value={phone} onChange={(e) => setPhone(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold mb-1">Address Line *</label>
                <input required value={addressLine} onChange={(e) => setAddressLine(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">City *</label>
                <input required value={city} onChange={(e) => setCity(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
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
                <label className="block text-xs font-semibold mb-1">PIN Code *</label>
                <input required value={pincode} onChange={(e) => setPincode(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Order Notes (optional)</label>
              <textarea rows={2} value={buyerNotes} onChange={(e) => setBuyerNotes(e.target.value)} placeholder="Delivery gate instructions or crate packing preferences..." className="w-full p-3 rounded-xl border border-cc-border text-sm" />
            </div>
          </Card>

          <Card className="p-6 space-y-4">
            <h2 className="font-display text-lg font-bold">2. Fulfilment by Farmer ({cart.farmer_groups.length} Seller Orders)</h2>
            {cart.farmer_groups.map((g: any) => {
              const selected = fulfilmentMap[String(g.farmer_id)] || 'delivery';
              return (
                <div key={g.farmer_id} className="p-4 rounded-xl border border-cc-border bg-cc-bg space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-sm text-cc-primary">{g.farm_name} ({g.farmer_name})</span>
                    <span className="font-bold text-sm tabular-nums">{formatINR(g.farmer_subtotal)}</span>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {g.delivery_available && (
                      <button
                        type="button"
                        onClick={() => setFulfilmentMap((m) => ({ ...m, [String(g.farmer_id)]: 'delivery' }))}
                        className={`px-3 py-2 rounded-lg text-xs font-semibold border ${
                          selected === 'delivery' ? 'bg-cc-primary text-white border-cc-primary' : 'bg-white border-cc-border'
                        }`}
                      >
                        Farmer Delivery ({formatINRCompact(g.delivery_fee)})
                      </button>
                    )}
                    {g.pickup_available && (
                      <button
                        type="button"
                        onClick={() => setFulfilmentMap((m) => ({ ...m, [String(g.farmer_id)]: 'pickup' }))}
                        className={`px-3 py-2 rounded-lg text-xs font-semibold border ${
                          selected === 'pickup' ? 'bg-cc-primary text-white border-cc-primary' : 'bg-white border-cc-border'
                        }`}
                      >
                        Farm Pickup (₹0)
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </Card>
        </div>

        <div className="lg:col-span-5">
          <Card className="p-6 space-y-4 sticky top-20">
            <h2 className="font-display text-lg font-bold">Checkout Total Breakdown</h2>
            {checkoutError && (
              <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-800" role="alert">
                {checkoutError}
              </div>
            )}
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-cc-muted">Items Subtotal</span>
                <span className="font-semibold tabular-nums">{formatINR(cart.subtotal)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-cc-muted">Estimated Delivery</span>
                <span className="font-semibold tabular-nums">{formatINR(estDelivery)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-cc-muted">Configured Tax</span>
                <span className="font-semibold tabular-nums">₹0.00</span>
              </div>
              <div className="pt-3 border-t border-cc-border flex justify-between text-base font-extrabold text-cc-primary">
                <span>Grand Total</span>
                <span className="tabular-nums">{formatINR(Number(cart.subtotal) + estDelivery)}</span>
              </div>
            </div>
            <p className="text-xs text-cc-muted bg-cc-soft p-3 rounded-xl">
              Inventory is atomically reserved for 15 minutes when you confirm checkout. Each farmer receives an independent order for their items.
            </p>
            <Button type="submit" size="lg" className="w-full" loading={checkoutMut.isPending}>
              Confirm Checkout & Reserve Stock
            </Button>
          </Card>
        </div>
      </form>
    </PortalLayout>
  );
}

export function PaymentResultPage() {
  const [params] = useSearchParams();
  const groupId = params.get('groupId');
  const { showToast } = useToast();
  const qc = useQueryClient();
  const [lastResult, setLastResult] = useState<any>(null);

  const { data: group, isLoading, refetch } = useQuery({
    queryKey: ['checkout-group', groupId],
    queryFn: () => api.get<any>(`/checkout/groups/${groupId}`),
    enabled: Boolean(groupId),
  });

  const payMut = useMutation({
    mutationFn: (outcome: 'success' | 'fail') =>
      api.post<any>('/payments/demo/pay', {
        checkout_group_id: Number(groupId),
        outcome,
        method_label: 'Demo UPI / Card Simulator',
        idempotency_key: `pay_${groupId}_${outcome}_${Date.now()}`,
      }),
    onSuccess: (res) => {
      setLastResult(res);
      qc.invalidateQueries({ queryKey: ['orders'] });
      refetch();
      showToast(
        res.status === 'paid' ? 'Simulated payment succeeded!' : 'Simulated payment failed (no money charged).',
        res.status === 'paid' ? 'success' : 'error'
      );
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  return (
    <PortalLayout role="buyer" title="Simulated Demo Payment">
      {isLoading ? (
        <Skeleton className="h-64" />
      ) : !group ? (
        <EmptyState title="Checkout group not found" description="Open an existing unpaid checkout from My Orders." action={<Link to="/buyer/orders"><Button>Go to Orders</Button></Link>} />
      ) : (
        <div className="max-w-3xl space-y-6">
          <Card className="p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <Badge tone="yellow">SIMULATED DEMO PAYMENT — NO REAL MONEY TRANSFERRED</Badge>
                <h2 className="font-display text-2xl font-extrabold text-cc-text mt-2">
                  Checkout Group {group.group_number}
                </h2>
              </div>
              <StatusBadge status={group.payment_status} />
            </div>

            <div className="p-4 rounded-xl bg-cc-bg border border-cc-border flex items-center justify-between">
              <span className="text-sm font-medium text-cc-muted">Total Payable (INR)</span>
              <span className="font-display text-2xl font-extrabold text-cc-primary tabular-nums">{formatINR(group.grand_total)}</span>
            </div>

            {group.payment_status !== 'paid' ? (
              <div className="flex flex-wrap gap-3 pt-2">
                <Button size="lg" loading={payMut.isPending} onClick={() => payMut.mutate('success')}>
                  <CheckCircle2 className="w-4 h-4" /> Simulate Successful Demo Payment
                </Button>
                <Button size="lg" variant="danger" loading={payMut.isPending} onClick={() => payMut.mutate('fail')}>
                  <XCircle className="w-4 h-4" /> Simulate Failed Payment
                </Button>
              </div>
            ) : (
              <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-sm text-emerald-900 flex items-center gap-2">
                <CreditCard className="w-5 h-5 shrink-0" />
                <span>Simulated demo payment completed! Your split farmer orders are now awaiting farmer acceptance.</span>
              </div>
            )}

            {lastResult && (
              <div className="p-4 rounded-xl border border-cc-border bg-white text-xs space-y-1">
                <div><strong>Provider:</strong> {lastResult.provider} (Simulated: {String(lastResult.is_simulated)})</div>
                <div><strong>Reference:</strong> {lastResult.provider_payment_id || lastResult.provider_order_id}</div>
                {lastResult.failure_reason && <div className="text-red-700"><strong>Reason:</strong> {lastResult.failure_reason}</div>}
              </div>
            )}
          </Card>

          <Card className="p-6 space-y-3">
            <h3 className="font-display font-bold text-lg">Generated Seller Orders ({group.orders.length})</h3>
            {group.orders.map((o: any) => (
              <div key={o.id} className="p-4 rounded-xl border border-cc-border flex flex-wrap items-center justify-between gap-2 text-sm">
                <div>
                  <div className="font-bold">{o.order_number}</div>
                  <div className="text-xs text-cc-muted">{o.items.length} item(s) · {o.fulfilment_method}</div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={o.order_status} />
                  <span className="font-bold text-cc-primary tabular-nums">{formatINR(o.total_amount)}</span>
                </div>
              </div>
            ))}
            <div className="pt-2">
              <Link to="/buyer/orders"><Button variant="outline">Track All Orders</Button></Link>
            </div>
          </Card>
        </div>
      )}
    </PortalLayout>
  );
}

export function BuyerOrdersPage() {
  const { showToast } = useToast();
  const qc = useQueryClient();
  const navigate = useNavigate();

  const [selectedOrder, setSelectedOrder] = useState<any>(null);
  const [reviewOrder, setReviewOrder] = useState<any>(null);
  const [rating, setRating] = useState(5);
  const [reviewTitle, setReviewTitle] = useState('');
  const [reviewComment, setReviewComment] = useState('');
  const [disputeOrder, setDisputeOrder] = useState<any>(null);
  const [disputeReason, setDisputeReason] = useState('');
  const [disputeDesc, setDisputeDesc] = useState('');

  const { data: orders, isLoading } = useQuery({
    queryKey: ['orders'],
    queryFn: () => api.get<any[]>('/orders'),
  });

  const transitionMut = useMutation({
    mutationFn: ({ id, next_status, note }: any) => api.post(`/orders/${id}/transition`, { next_status, note }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['orders'] });
      showToast('Order updated!', 'success');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  const reviewMut = useMutation({
    mutationFn: () =>
      api.post('/reviews', {
        order_id: reviewOrder.id,
        product_id: reviewOrder.items[0].product_id,
        rating,
        title: reviewTitle,
        comment: reviewComment,
      }),
    onSuccess: () => {
      setReviewOrder(null);
      setReviewTitle('');
      setReviewComment('');
      showToast('Verified purchase review published!', 'success');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  const disputeMut = useMutation({
    mutationFn: () => {
      const fd = new FormData();
      fd.append('order_id', String(disputeOrder.id));
      fd.append('reason', disputeReason);
      fd.append('description', disputeDesc);
      return api.upload('/disputes', fd);
    },
    onSuccess: () => {
      setDisputeOrder(null);
      setDisputeReason('');
      setDisputeDesc('');
      qc.invalidateQueries({ queryKey: ['orders'] });
      showToast('Dispute opened for administrator review.', 'info');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  return (
    <PortalLayout role="buyer" title="My Orders & Tracking">
      {isLoading ? (
        <Skeleton className="h-64" />
      ) : !orders?.length ? (
        <EmptyState
          icon={<PackageCheck className="w-6 h-6" />}
          title="No orders yet"
          description="Your order history and real-time farmer fulfilment steps appear here once you checkout."
          action={<Link to="/marketplace"><Button>Start Shopping</Button></Link>}
        />
      ) : (
        <div className="space-y-4">
          {orders.map((o) => (
            <Card key={o.id} className="p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-cc-border">
                <div>
                  <div className="font-display font-bold text-base text-cc-text">{o.order_number}</div>
                  <div className="text-xs text-cc-muted">
                    {o.farm_name} ({o.farmer_name}) · {formatISTDateTime(o.created_at)}
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={o.order_status} />
                  <StatusBadge status={o.payment_status} />
                  <span className="font-display font-extrabold text-cc-primary tabular-nums">{formatINR(o.total_amount)}</span>
                </div>
              </div>

              <div className="space-y-2 text-sm">
                {o.items.map((i: any) => (
                  <div key={i.id} className="flex items-center justify-between">
                    <span>{i.product_name_snapshot} × {formatQty(i.quantity, i.unit_snapshot)}</span>
                    <span className="font-semibold tabular-nums">{formatINR(i.line_total)}</span>
                  </div>
                ))}
              </div>

              <div className="flex flex-wrap gap-2 pt-1">
                <Button size="sm" variant="outline" onClick={() => setSelectedOrder(o)}>View Timeline</Button>
                {o.payment_status !== 'paid' && !['cancelled', 'rejected'].includes(o.order_status) && (
                  <Button size="sm" onClick={() => navigate(`/payment-result?groupId=${o.checkout_group_id}`)}>
                    Complete Demo Payment
                  </Button>
                )}
                {['pending_acceptance', 'accepted'].includes(o.order_status) && (
                  <Button
                    size="sm"
                    variant="danger"
                    onClick={() => transitionMut.mutate({ id: o.id, next_status: 'cancelled', note: 'Cancelled by buyer' })}
                  >
                    Cancel Order
                  </Button>
                )}
                {['delivered', 'ready_for_pickup'].includes(o.order_status) && (
                  <Button
                    size="sm"
                    onClick={() => transitionMut.mutate({ id: o.id, next_status: 'completed', note: 'Confirmed received by buyer' })}
                  >
                    Confirm Received
                  </Button>
                )}
                {['delivered', 'completed'].includes(o.order_status) && o.items[0]?.product_id && (
                  <Button size="sm" variant="accent" onClick={() => setReviewOrder(o)}>
                    <Star className="w-3.5 h-3.5" /> Write Verified Review
                  </Button>
                )}
                {o.payment_status === 'paid' && !['disputed', 'cancelled'].includes(o.order_status) && (
                  <Button size="sm" variant="ghost" onClick={() => setDisputeOrder(o)}>
                    <AlertCircle className="w-3.5 h-3.5" /> Raise Dispute
                  </Button>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* Timeline Modal */}
      <Modal open={Boolean(selectedOrder)} onClose={() => setSelectedOrder(null)} title={`Order ${selectedOrder?.order_number || ''}`}>
        {selectedOrder && (
          <div className="space-y-4 text-sm">
            <div className="p-3 rounded-xl bg-cc-bg text-xs space-y-1">
              <div><strong>Fulfilment:</strong> {selectedOrder.fulfilment_method}</div>
              {selectedOrder.delivery_record?.tracking_note && (
                <div><strong>Tracking Note:</strong> {selectedOrder.delivery_record.tracking_note}</div>
              )}
              {selectedOrder.delivery_record?.pickup_instructions && (
                <div><strong>Pickup Instructions:</strong> {selectedOrder.delivery_record.pickup_instructions}</div>
              )}
            </div>
            <div className="space-y-3 border-l-2 border-cc-secondary pl-4">
              {(selectedOrder.status_history || []).map((ev: any, idx: number) => (
                <div key={idx}>
                  <div className="font-bold text-xs text-cc-primary">{ev.status.replace(/_/g, ' ').toUpperCase()}</div>
                  <div className="text-xs text-cc-text">{ev.note}</div>
                  <div className="text-[11px] text-cc-muted">{formatISTDateTime(ev.timestamp)}</div>
                </div>
              ))}
            </div>
          </div>
        )}
      </Modal>

      {/* Review Modal */}
      <Modal open={Boolean(reviewOrder)} onClose={() => setReviewOrder(null)} title="Submit Verified Purchase Review">
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            reviewMut.mutate();
          }}
        >
          <div>
            <label className="block text-xs font-semibold mb-1">Rating (1-5)</label>
            <select value={rating} onChange={(e) => setRating(Number(e.target.value))} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm">
              {[5, 4, 3, 2, 1].map((n) => <option key={n} value={n}>{n} Stars</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Review Title</label>
            <input required value={reviewTitle} onChange={(e) => setReviewTitle(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Feedback</label>
            <textarea required rows={3} value={reviewComment} onChange={(e) => setReviewComment(e.target.value)} className="w-full p-3 rounded-xl border border-cc-border text-sm" />
          </div>
          <Button type="submit" className="w-full" loading={reviewMut.isPending}>Publish Verified Review</Button>
        </form>
      </Modal>

      {/* Dispute Modal */}
      <Modal open={Boolean(disputeOrder)} onClose={() => setDisputeOrder(null)} title={`Raise Dispute (${disputeOrder?.order_number || ''})`}>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            disputeMut.mutate();
          }}
        >
          <div>
            <label className="block text-xs font-semibold mb-1">Reason *</label>
            <input required value={disputeReason} onChange={(e) => setDisputeReason(e.target.value)} placeholder="e.g. Quantity mismatch or damaged produce" className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Detailed Description *</label>
            <textarea required rows={3} value={disputeDesc} onChange={(e) => setDisputeDesc(e.target.value)} className="w-full p-3 rounded-xl border border-cc-border text-sm" />
          </div>
          <Button type="submit" variant="danger" className="w-full" loading={disputeMut.isPending}>Submit Dispute</Button>
        </form>
      </Modal>
    </PortalLayout>
  );
}

export function BuyerSavedPage() {
  const { data, isLoading } = useQuery({ queryKey: ['buyer-saved'], queryFn: () => api.get<any>('/buyer/saved') });
  return (
    <PortalLayout role="buyer" title="Saved Produce & Farmers">
      {isLoading ? (
        <Skeleton className="h-48" />
      ) : !data?.products?.length && !data?.farmers?.length ? (
        <EmptyState icon={<Heart className="w-6 h-6" />} title="No saved items yet" description="Tap the heart icon on any product or farmer profile to bookmark them here." action={<Link to="/marketplace"><Button>Explore Produce</Button></Link>} />
      ) : (
        <div className="space-y-6">
          {data.products?.length > 0 && (
            <Card className="p-5 space-y-3">
              <h2 className="font-display font-bold text-lg">Saved Products</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {data.products.map((p: any) => (
                  <Link key={p.product_id} to={`/products/${p.product_id}`} className="p-3.5 rounded-xl border border-cc-border hover:border-cc-primary flex items-center gap-3">
                    {p.image_url && <img src={p.image_url} alt={p.name} className="w-14 h-14 rounded-lg object-cover" />}
                    <div>
                      <div className="font-bold text-sm">{p.name}</div>
                      <div className="text-xs text-cc-primary font-semibold">{formatINRCompact(p.price_per_unit)}/{p.unit}</div>
                      <div className="text-xs text-cc-muted">{p.farmer_name} · {p.district}</div>
                    </div>
                  </Link>
                ))}
              </div>
            </Card>
          )}
          {data.farmers?.length > 0 && (
            <Card className="p-5 space-y-3">
              <h2 className="font-display font-bold text-lg">Saved Farmers</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {data.farmers.map((f: any) => (
                  <Link key={f.farmer_id} to={`/farmers/${f.farmer_id}`} className="p-4 rounded-xl border border-cc-border hover:border-cc-primary flex items-center justify-between">
                    <div>
                      <div className="font-bold text-sm">{f.farmer_name}</div>
                      <div className="text-xs text-cc-muted">{f.farm_name} · {f.district}, {f.state}</div>
                    </div>
                    <StatusBadge status={f.verification_status} />
                  </Link>
                ))}
              </div>
            </Card>
          )}
        </div>
      )}
    </PortalLayout>
  );
}

export function BuyerBusinessHubPage() {
  const { showToast } = useToast();
  const qc = useQueryClient();
  const [productId, setProductId] = useState('');
  const [qty, setQty] = useState('50');
  const [targetPrice, setTargetPrice] = useState('');
  const [pincode, setPincode] = useState('400001');
  const [notes, setNotes] = useState('');

  const { data: bulkProds } = useQuery({
    queryKey: ['bulk-products'],
    queryFn: () => api.get<{ items: any[] }>('/marketplace/products?bulk_only=true&page_size=30'),
  });
  const { data: quotes, isLoading } = useQuery({
    queryKey: ['buyer-quotes'],
    queryFn: () => api.get<any[]>('/buyer/quotes'),
  });

  const quoteMut = useMutation({
    mutationFn: () =>
      api.post('/buyer/quotes', {
        product_id: Number(productId),
        requested_qty: Number(qty),
        target_price: targetPrice ? Number(targetPrice) : undefined,
        delivery_pincode: pincode,
        notes,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['buyer-quotes'] });
      setNotes('');
      showToast('Bulk quote request sent to farmer!', 'success');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  return (
    <PortalLayout role="buyer" title="Business & Bulk Purchasing Hub">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="p-6 lg:col-span-5 space-y-4">
          <div className="flex items-center gap-2 text-cc-primary font-display font-bold text-lg">
            <Briefcase className="w-5 h-5" /> Request a Bulk Quote
          </div>
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              quoteMut.mutate();
            }}
          >
            <div>
              <label className="block text-xs font-semibold mb-1">Bulk Product *</label>
              <select required value={productId} onChange={(e) => setProductId(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm bg-white">
                <option value="">Select bulk-enabled produce...</option>
                {(bulkProds?.items || []).map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.farmer_name}) — Bulk {formatINRCompact(p.bulk_price_per_unit || p.price_per_unit)}/{p.unit}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Quantity *</label>
                <input required type="number" min="1" value={qty} onChange={(e) => setQty(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Target Price (₹/unit)</label>
                <input type="number" step="0.5" value={targetPrice} onChange={(e) => setTargetPrice(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Delivery PIN Code *</label>
              <input required value={pincode} onChange={(e) => setPincode(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Requirements / Notes</label>
              <textarea rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} className="w-full p-3 rounded-xl border border-cc-border text-sm" />
            </div>
            <Button type="submit" className="w-full" loading={quoteMut.isPending}>Send Quote Request</Button>
          </form>
        </Card>

        <Card className="p-6 lg:col-span-7 space-y-4">
          <h2 className="font-display font-bold text-lg">Your Bulk Quote Requests</h2>
          {isLoading ? <Skeleton className="h-40" /> : !quotes?.length ? (
            <p className="text-sm text-cc-muted">No quote requests sent yet.</p>
          ) : (
            <div className="divide-y divide-cc-border">
              {quotes.map((q) => (
                <div key={q.id} className="py-3.5 space-y-1 text-sm">
                  <div className="flex items-center justify-between">
                    <span className="font-bold">{q.product_name} · {q.requested_qty} {q.unit}</span>
                    <StatusBadge status={q.status} />
                  </div>
                  <div className="text-xs text-cc-muted">Farmer: {q.farmer_name} · PIN: {q.delivery_pincode}</div>
                  {q.farmer_quoted_price && (
                    <div className="text-xs font-semibold text-cc-primary">
                      Farmer Quoted: {formatINRCompact(q.farmer_quoted_price)}/{q.unit} {q.farmer_notes ? `(${q.farmer_notes})` : ''}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </PortalLayout>
  );
}
