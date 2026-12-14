import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { CheckCircle2, Download, ShieldAlert, XCircle } from 'lucide-react';
import { api } from '../../lib/api';
import { formatINR, formatINRCompact, formatISTDateTime } from '../../lib/format';
import { PortalLayout } from '../../components/layout/AppShells';
import { Badge, Button, Card, Skeleton, StatusBadge } from '../../components/ui/Primitives';
import { useToast } from '../../components/ui/Toast';

export function AdminDashboardPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['admin-dashboard'],
    queryFn: () => api.get<any>('/admin/dashboard'),
  });

  return (
    <PortalLayout role="admin" title="Platform Analytics & Control">
      {isLoading ? <Skeleton className="h-72" /> : (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-cc-muted">All metrics calculated directly from live CropCart database tables.</p>
            <a href="/api/v1/admin/analytics/export.csv" target="_blank" rel="noreferrer">
              <Button variant="outline" size="sm"><Download className="w-4 h-4" /> Export Orders CSV</Button>
            </a>
          </div>

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="p-5">
              <div className="text-xs text-cc-muted font-semibold">Farmers (Verified / Pending)</div>
              <div className="font-display text-2xl font-extrabold text-cc-primary mt-1 tabular-nums">
                {data?.registered_farmers} ({data?.verified_farmers} / {data?.pending_verifications})
              </div>
            </Card>
            <Card className="p-5">
              <div className="text-xs text-cc-muted font-semibold">Total Buyers</div>
              <div className="font-display text-2xl font-extrabold text-cc-text mt-1 tabular-nums">{data?.total_buyers}</div>
            </Card>
            <Card className="p-5">
              <div className="text-xs text-cc-muted font-semibold">Gross Marketplace Value</div>
              <div className="font-display text-2xl font-extrabold text-cc-primary mt-1 tabular-nums">{formatINRCompact(data?.gmv_inr)}</div>
            </Card>
            <Card className="p-5">
              <div className="text-xs text-cc-muted font-semibold">Active Products / Orders</div>
              <div className="font-display text-2xl font-extrabold text-cc-text mt-1 tabular-nums">
                {data?.active_products} / {data?.total_orders}
              </div>
            </Card>
            <Card className="p-5">
              <div className="text-xs text-cc-muted font-semibold">Platform Revenue</div>
              <div className="font-display text-xl font-bold text-cc-text mt-1 tabular-nums">{formatINR(data?.platform_revenue_inr)}</div>
            </Card>
            <Card className="p-5">
              <div className="text-xs text-cc-muted font-semibold">Completed / Cancelled Orders</div>
              <div className="font-display text-xl font-bold text-cc-text mt-1 tabular-nums">
                {data?.completed_orders} / {data?.cancelled_orders}
              </div>
            </Card>
            <Card className="p-5">
              <div className="text-xs text-cc-muted font-semibold">Refunds Total</div>
              <div className="font-display text-xl font-bold text-cc-text mt-1 tabular-nums">{formatINR(data?.refunds_total_inr)}</div>
            </Card>
            <Card className="p-5">
              <div className="text-xs text-cc-muted font-semibold">Disputes / Open Tickets</div>
              <div className="font-display text-xl font-bold text-red-700 mt-1 tabular-nums">
                {data?.active_disputes} / {data?.open_support_tickets}
              </div>
            </Card>
          </div>

          <Card className="p-6">
            <h2 className="font-display font-bold text-lg mb-4">Orders by Lifecycle Status</h2>
            {data?.orders_by_status?.length > 0 ? (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.orders_by_status}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E7DF" />
                    <XAxis dataKey="status" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#1E5B42" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="text-sm text-cc-muted">No order data available yet.</p>
            )}
          </Card>
        </div>
      )}
    </PortalLayout>
  );
}

export function AdminVerificationsPage() {
  const { showToast } = useToast();
  const qc = useQueryClient();
  const [notesMap, setNotesMap] = useState<Record<number, string>>({});

  const { data: rows, isLoading } = useQuery({
    queryKey: ['admin-verifications'],
    queryFn: () => api.get<any[]>('/admin/farmers/verifications'),
  });

  const decideMut = useMutation({
    mutationFn: ({ id, decision }: { id: number; decision: string }) =>
      api.post(`/admin/farmers/${id}/verify`, {
        decision,
        notes: notesMap[id] || `Administrator marked farmer ${decision}.`,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['admin-verifications'] });
      qc.invalidateQueries({ queryKey: ['admin-dashboard'] });
      showToast('Farmer verification status updated!', 'success');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  return (
    <PortalLayout role="admin" title="Farmer Verification Queue">
      {isLoading ? <Skeleton className="h-64" /> : (
        <div className="space-y-4">
          {(rows || []).map((f) => (
            <Card key={f.farmer_id} className="p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="font-display font-bold text-base">{f.full_name}</div>
                  <div className="text-xs text-cc-muted">
                    {f.village}, {f.district}, {f.state} ({f.pincode}) · {f.phone}
                  </div>
                </div>
                <StatusBadge status={f.verification_status} />
              </div>

              {f.documents?.length > 0 && (
                <div className="flex flex-wrap gap-2 text-xs">
                  {f.documents.map((d: any) => (
                    <a
                      key={d.id}
                      href={d.download_url}
                      target="_blank"
                      rel="noreferrer"
                      className="px-3 py-1.5 rounded-lg bg-cc-soft text-cc-primary font-semibold hover:underline"
                    >
                      View {d.doc_type.replace(/_/g, ' ')} ({d.original_filename})
                    </a>
                  ))}
                </div>
              )}

              <div className="flex flex-col sm:flex-row gap-2 pt-1">
                <input
                  type="text"
                  placeholder="Verification decision notes..."
                  value={notesMap[f.farmer_id] || ''}
                  onChange={(e) => setNotesMap((m) => ({ ...m, [f.farmer_id]: e.target.value }))}
                  className="flex-1 h-10 px-3 rounded-xl border border-cc-border text-xs"
                />
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" onClick={() => decideMut.mutate({ id: f.farmer_id, decision: 'verified' })}>
                    <CheckCircle2 className="w-3.5 h-3.5" /> Approve
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => decideMut.mutate({ id: f.farmer_id, decision: 'correction_requested' })}>
                    Request Correction
                  </Button>
                  <Button size="sm" variant="danger" onClick={() => decideMut.mutate({ id: f.farmer_id, decision: 'rejected' })}>
                    <XCircle className="w-3.5 h-3.5" /> Reject
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() =>
                      decideMut.mutate({
                        id: f.farmer_id,
                        decision: f.verification_status === 'suspended' ? 'restored' : 'suspended',
                      })
                    }
                  >
                    <ShieldAlert className="w-3.5 h-3.5" /> {f.verification_status === 'suspended' ? 'Restore' : 'Suspend'}
                  </Button>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </PortalLayout>
  );
}

export function AdminUsersPage() {
  const { showToast } = useToast();
  const qc = useQueryClient();
  const [role, setRole] = useState('');
  const { data: users, isLoading } = useQuery({
    queryKey: ['admin-users', role],
    queryFn: () => api.get<any[]>(`/admin/users${role ? `?role=${role}` : ''}`),
  });

  const suspendMut = useMutation({
    mutationFn: ({ id, suspend }: { id: number; suspend: boolean }) =>
      api.post(`/admin/users/${id}/suspend`, { suspend, reason: suspend ? 'Suspended by admin review' : 'Restored by admin' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['admin-users'] });
      showToast('User status updated', 'success');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  return (
    <PortalLayout role="admin" title="User & Buyer Management">
      <div className="space-y-4">
        <div className="flex gap-2">
          {['', 'farmer', 'buyer', 'admin'].map((r) => (
            <Button key={r || 'all'} size="sm" variant={role === r ? 'primary' : 'outline'} onClick={() => setRole(r)}>
              {r ? r.toUpperCase() : 'All Users'}
            </Button>
          ))}
        </div>
        {isLoading ? <Skeleton className="h-48" /> : (
          <Card className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-cc-bg border-b border-cc-border text-xs uppercase text-cc-muted">
                <tr>
                  <th className="p-4">Name</th>
                  <th className="p-4">Role</th>
                  <th className="p-4">Phone</th>
                  <th className="p-4">Status</th>
                  <th className="p-4">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-cc-border">
                {(users || []).map((u) => (
                  <tr key={u.id}>
                    <td className="p-4 font-semibold">{u.full_name}<div className="text-xs text-cc-muted font-normal">{u.email}</div></td>
                    <td className="p-4"><Badge>{u.role}{u.buyer_type ? ` (${u.buyer_type})` : ''}</Badge></td>
                    <td className="p-4">{u.phone}</td>
                    <td className="p-4"><StatusBadge status={u.is_suspended ? 'suspended' : 'active'} /></td>
                    <td className="p-4">
                      {u.role !== 'admin' && (
                        <Button
                          size="sm"
                          variant={u.is_suspended ? 'outline' : 'danger'}
                          onClick={() => suspendMut.mutate({ id: u.id, suspend: !u.is_suspended })}
                        >
                          {u.is_suspended ? 'Restore' : 'Suspend'}
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}
      </div>
    </PortalLayout>
  );
}

export function AdminModerationPage() {
  const { showToast } = useToast();
  const qc = useQueryClient();
  const [catName, setCatName] = useState('');
  const [catDesc, setCatDesc] = useState('');

  const { data: products } = useQuery({ queryKey: ['admin-products'], queryFn: () => api.get<any[]>('/admin/products') });
  const { data: categories } = useQuery({ queryKey: ['admin-categories'], queryFn: () => api.get<any[]>('/admin/categories') });

  const modMut = useMutation({
    mutationFn: ({ id, decision }: { id: number; decision: string }) =>
      api.post(`/admin/products/${id}/moderate`, { decision, notes: `Moderated as ${decision}` }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['admin-products'] });
      showToast('Product moderation saved', 'success');
    },
  });

  const addCatMut = useMutation({
    mutationFn: () => api.post('/admin/categories', { name: catName, description: catDesc }),
    onSuccess: () => {
      setCatName('');
      setCatDesc('');
      qc.invalidateQueries({ queryKey: ['admin-categories'] });
      showToast('Category added!', 'success');
    },
  });

  return (
    <PortalLayout role="admin" title="Product Moderation & Categories">
      <div className="space-y-6">
        <Card className="p-5 space-y-3">
          <h2 className="font-display font-bold text-lg">Categories ({categories?.length || 0})</h2>
          <form
            className="flex flex-wrap gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              addCatMut.mutate();
            }}
          >
            <input required value={catName} onChange={(e) => setCatName(e.target.value)} placeholder="New category name" className="h-10 px-3 rounded-xl border border-cc-border text-sm" />
            <input value={catDesc} onChange={(e) => setCatDesc(e.target.value)} placeholder="Description" className="h-10 px-3 rounded-xl border border-cc-border text-sm flex-1" />
            <Button type="submit" size="sm">Add Category</Button>
          </form>
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="font-display font-bold text-lg">Product Listings ({products?.length || 0})</h2>
          <div className="divide-y divide-cc-border">
            {(products || []).map((p) => (
              <div key={p.id} className="py-3 flex flex-wrap items-center justify-between gap-2 text-sm">
                <div>
                  <div className="font-bold">{p.name} — {formatINRCompact(p.price_per_unit)}/{p.unit}</div>
                  <div className="text-xs text-cc-muted">{p.farmer_name} ({p.farm_name}) · {p.category_name}</div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={p.listing_status} />
                  <Button size="sm" onClick={() => modMut.mutate({ id: p.id, decision: 'active' })}>Approve</Button>
                  <Button size="sm" variant="danger" onClick={() => modMut.mutate({ id: p.id, decision: 'rejected' })}>Reject</Button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </PortalLayout>
  );
}

export function AdminOrdersPage() {
  const { data: orders, isLoading } = useQuery({ queryKey: ['admin-orders'], queryFn: () => api.get<any[]>('/orders') });
  return (
    <PortalLayout role="admin" title="All Marketplace Orders">
      {isLoading ? <Skeleton className="h-64" /> : (
        <Card className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-cc-bg border-b border-cc-border text-xs uppercase text-cc-muted">
              <tr>
                <th className="p-4">Order #</th>
                <th className="p-4">Buyer</th>
                <th className="p-4">Farmer</th>
                <th className="p-4">Order Status</th>
                <th className="p-4">Payment</th>
                <th className="p-4">Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-cc-border">
              {(orders || []).map((o) => (
                <tr key={o.id}>
                  <td className="p-4 font-bold">{o.order_number}</td>
                  <td className="p-4">{o.buyer_name}</td>
                  <td className="p-4">{o.farmer_name}</td>
                  <td className="p-4"><StatusBadge status={o.order_status} /></td>
                  <td className="p-4"><StatusBadge status={o.payment_status} /></td>
                  <td className="p-4 font-bold tabular-nums">{formatINR(o.total_amount)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </PortalLayout>
  );
}

export function AdminFinancePage() {
  const { showToast } = useToast();
  const qc = useQueryClient();

  const { data: payments } = useQuery({ queryKey: ['admin-payments'], queryFn: () => api.get<any[]>('/admin/payments') });
  const { data: refunds } = useQuery({ queryKey: ['admin-refunds'], queryFn: () => api.get<any[]>('/admin/refunds') });
  const { data: payouts } = useQuery({ queryKey: ['admin-payouts'], queryFn: () => api.get<any[]>('/admin/payouts') });

  const refundMut = useMutation({
    mutationFn: ({ id, status }: { id: number; status: string }) =>
      api.post(`/admin/refunds/${id}/resolve`, { status, notes: `Refund ${status} by admin` }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['admin-refunds'] });
      showToast('Refund updated!', 'success');
    },
  });

  const payoutMut = useMutation({
    mutationFn: (id: number) => api.post(`/admin/payouts/${id}/settle`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['admin-payouts'] });
      showToast('Demo payout marked settled!', 'success');
    },
  });

  return (
    <PortalLayout role="admin" title="Payments, Refunds & Demo Payouts">
      <div className="space-y-6">
        <Card className="p-5 space-y-3">
          <h2 className="font-display font-bold text-lg">Refund Requests ({refunds?.length || 0})</h2>
          {!refunds?.length ? <p className="text-sm text-cc-muted">No refund requests.</p> : (
            <div className="divide-y divide-cc-border">
              {refunds.map((r) => (
                <div key={r.id} className="py-3 flex flex-wrap items-center justify-between gap-2 text-sm">
                  <div>
                    <div className="font-bold">Order #{r.order_id} · {formatINR(r.amount)}</div>
                    <div className="text-xs text-cc-muted">{r.reason}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={r.status} />
                    {r.status === 'pending' && (
                      <>
                        <Button size="sm" onClick={() => refundMut.mutate({ id: r.id, status: 'processed' })}>Approve Demo Refund</Button>
                        <Button size="sm" variant="danger" onClick={() => refundMut.mutate({ id: r.id, status: 'rejected' })}>Reject</Button>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="font-display font-bold text-lg">Farmer Payout Ledger ({payouts?.length || 0})</h2>
          <div className="divide-y divide-cc-border">
            {(payouts || []).map((p) => (
              <div key={p.id} className="py-3 flex flex-wrap items-center justify-between gap-2 text-sm">
                <div>
                  <div className="font-bold">{p.reference_code} · Net {formatINR(p.net_amount)}</div>
                  <div className="text-xs text-cc-muted">Farmer #{p.farmer_id} · Order #{p.order_id} · Simulated: {String(p.is_simulated)}</div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={p.status} />
                  {p.status !== 'demo_settled' && p.status !== 'on_hold' && (
                    <Button size="sm" variant="outline" onClick={() => payoutMut.mutate(p.id)}>Mark Demo Settled</Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="font-display font-bold text-lg">Recent Payment Records ({payments?.length || 0})</h2>
          <div className="divide-y divide-cc-border">
            {(payments || []).map((pm) => (
              <div key={pm.id} className="py-3 flex items-center justify-between text-sm">
                <div>
                  <div className="font-bold">{pm.provider_payment_id || `Payment #${pm.id}`}</div>
                  <div className="text-xs text-cc-muted">{pm.provider} · {formatISTDateTime(pm.created_at)}</div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={pm.status} />
                  <span className="font-bold tabular-nums">{formatINR(pm.amount)}</span>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </PortalLayout>
  );
}

export function AdminSupportPage() {
  const { showToast } = useToast();
  const qc = useQueryClient();
  const { data: tickets } = useQuery({ queryKey: ['admin-tickets'], queryFn: () => api.get<any[]>('/support/tickets') });
  const { data: disputes } = useQuery({ queryKey: ['admin-disputes'], queryFn: () => api.get<any[]>('/disputes') });

  const ticketMut = useMutation({
    mutationFn: ({ id, status }: { id: number; status: string }) =>
      api.patch(`/admin/support-tickets/${id}`, { status, admin_response: `Ticket marked ${status} by administrator.` }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['admin-tickets'] });
      showToast('Ticket updated!', 'success');
    },
  });

  const disputeMut = useMutation({
    mutationFn: ({ id, refund }: { id: number; refund: boolean }) =>
      api.post(`/admin/disputes/${id}/resolve`, {
        status: refund ? 'resolved_refund' : 'resolved_no_refund',
        refund_eligible: refund,
        admin_notes: refund ? 'Dispute resolved with simulated demo refund.' : 'Dispute resolved without refund after review.',
        execute_demo_refund: refund,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['admin-disputes'] });
      showToast('Dispute resolved!', 'success');
    },
  });

  return (
    <PortalLayout role="admin" title="Support & Dispute Resolution">
      <div className="space-y-6">
        <Card className="p-5 space-y-3">
          <h2 className="font-display font-bold text-lg">Order Disputes ({disputes?.length || 0})</h2>
          {!disputes?.length ? <p className="text-sm text-cc-muted">No open disputes.</p> : (
            <div className="divide-y divide-cc-border">
              {disputes.map((d) => (
                <div key={d.id} className="py-3 flex flex-wrap items-center justify-between gap-2 text-sm">
                  <div>
                    <div className="font-bold">{d.dispute_number} — {d.reason}</div>
                    <div className="text-xs text-cc-muted">Order #{d.order_id} · {d.description}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={d.status} />
                    {d.status === 'open' && (
                      <>
                        <Button size="sm" onClick={() => disputeMut.mutate({ id: d.id, refund: true })}>Resolve + Demo Refund</Button>
                        <Button size="sm" variant="outline" onClick={() => disputeMut.mutate({ id: d.id, refund: false })}>Resolve (No Refund)</Button>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="font-display font-bold text-lg">Support Tickets ({tickets?.length || 0})</h2>
          <div className="divide-y divide-cc-border">
            {(tickets || []).map((t) => (
              <div key={t.id} className="py-3 flex flex-wrap items-center justify-between gap-2 text-sm">
                <div>
                  <div className="font-bold">{t.ticket_number}: {t.subject}</div>
                  <div className="text-xs text-cc-muted">{t.category} · {t.description}</div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={t.status} />
                  {t.status !== 'resolved' && (
                    <Button size="sm" onClick={() => ticketMut.mutate({ id: t.id, status: 'resolved' })}>Mark Resolved</Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </PortalLayout>
  );
}

export function AdminSettingsPage() {
  const { showToast } = useToast();
  const { data: settings } = useQuery({ queryKey: ['admin-settings'], queryFn: () => api.get<any>('/admin/settings') });
  const [commPct, setCommPct] = useState('0');
  const [fixedFee, setFixedFee] = useState('0');
  const [taxEnabled, setTaxEnabled] = useState(false);
  const [taxPct, setTaxPct] = useState('0');

  React.useEffect(() => {
    if (settings) {
      setCommPct(String(settings.commission_config?.percentage ?? 0));
      setFixedFee(String(settings.commission_config?.fixed_fee ?? 0));
      setTaxEnabled(Boolean(settings.tax_config?.enabled));
      setTaxPct(String(settings.tax_config?.rate_pct ?? 0));
    }
  }, [settings]);

  const saveComm = useMutation({
    mutationFn: () => api.put('/admin/settings/commission', { percentage: Number(commPct), fixed_fee: Number(fixedFee) }),
    onSuccess: () => showToast('Commission settings saved!', 'success'),
  });

  const saveTax = useMutation({
    mutationFn: () => api.put('/admin/settings/tax', { enabled: taxEnabled, rate_pct: Number(taxPct), label: 'Configured Tax' }),
    onSuccess: () => showToast('Tax configuration saved!', 'success'),
  });

  return (
    <PortalLayout role="admin" title="Commissions, Tax & Platform Settings">
      <div className="max-w-2xl space-y-6">
        <Card className="p-6 space-y-4">
          <h2 className="font-display font-bold text-lg">Marketplace Commission</h2>
          <p className="text-xs text-cc-muted">Defaults to 0% in development until configured.</p>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Commission %</label>
              <input type="number" step="0.5" value={commPct} onChange={(e) => setCommPct(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Fixed Fee (₹)</label>
              <input type="number" step="1" value={fixedFee} onChange={(e) => setFixedFee(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
            </div>
          </div>
          <Button onClick={() => saveComm.mutate()} loading={saveComm.isPending}>Save Commission Settings</Button>
        </Card>

        <Card className="p-6 space-y-4">
          <h2 className="font-display font-bold text-lg">Configurable Tax Rate</h2>
          <label className="flex items-center gap-2 text-sm font-semibold">
            <input type="checkbox" checked={taxEnabled} onChange={(e) => setTaxEnabled(e.target.checked)} />
            Enable configurable tax calculation on checkout
          </label>
          <div>
            <label className="block text-xs font-semibold mb-1">Tax Rate (%)</label>
            <input type="number" step="0.5" value={taxPct} onChange={(e) => setTaxPct(e.target.value)} className="w-40 h-11 px-3 rounded-xl border border-cc-border text-sm" />
          </div>
          <Button onClick={() => saveTax.mutate()} loading={saveTax.isPending}>Save Tax Settings</Button>
        </Card>
      </div>
    </PortalLayout>
  );
}

export function AdminAuditLogsPage() {
  const { data: logs, isLoading } = useQuery({ queryKey: ['admin-audit-logs'], queryFn: () => api.get<any[]>('/admin/audit-logs') });
  return (
    <PortalLayout role="admin" title="Security & Operational Audit Logs">
      {isLoading ? <Skeleton className="h-64" /> : (
        <Card className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-cc-bg border-b border-cc-border uppercase text-cc-muted">
              <tr>
                <th className="p-3.5">Timestamp (IST)</th>
                <th className="p-3.5">Actor</th>
                <th className="p-3.5">Action</th>
                <th className="p-3.5">Entity</th>
                <th className="p-3.5">IP</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-cc-border">
              {(logs || []).map((l) => (
                <tr key={l.id}>
                  <td className="p-3.5 whitespace-nowrap">{formatISTDateTime(l.created_at)}</td>
                  <td className="p-3.5">{l.actor_role} #{l.actor_id || 'anon'}</td>
                  <td className="p-3.5 font-semibold">{l.action}</td>
                  <td className="p-3.5">{l.entity_type} {l.entity_id ? `#${l.entity_id}` : ''}</td>
                  <td className="p-3.5">{l.ip_address || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </PortalLayout>
  );
}
