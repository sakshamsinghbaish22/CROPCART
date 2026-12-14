import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bell, CheckCheck, HelpCircle, MessageSquare, Send, Settings } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { formatISTDateTime } from '../../lib/format';
import { PortalLayout } from '../../components/layout/AppShells';
import { Button, Card, EmptyState, Skeleton, StatusBadge } from '../../components/ui/Primitives';
import { useToast } from '../../components/ui/Toast';

export function MessagesPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [body, setBody] = useState('');

  const { data: convs, isLoading } = useQuery({
    queryKey: ['conversations'],
    queryFn: () => api.get<any[]>('/messages/conversations'),
  });

  const { data: thread } = useQuery({
    queryKey: ['conversation-thread', activeConvId],
    queryFn: () => api.get<any>(`/messages/conversations/${activeConvId}`),
    enabled: Boolean(activeConvId),
  });

  const sendMut = useMutation({
    mutationFn: () => api.post(`/messages/conversations/${activeConvId}/send`, { body }),
    onSuccess: () => {
      setBody('');
      qc.invalidateQueries({ queryKey: ['conversation-thread', activeConvId] });
      qc.invalidateQueries({ queryKey: ['conversations'] });
    },
  });

  const portalRole = user?.role === 'farmer' ? 'farmer' : user?.role === 'admin' ? 'admin' : 'buyer';

  return (
    <PortalLayout role={portalRole} title="Messages">
      {isLoading ? <Skeleton className="h-64" /> : !convs?.length ? (
        <EmptyState
          icon={<MessageSquare className="w-6 h-6" />}
          title="No conversations yet"
          description="Buyers can start enquiries directly from any CropCart product page."
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
          <Card className="md:col-span-4 divide-y divide-cc-border overflow-hidden">
            {convs.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => setActiveConvId(c.id)}
                className={`w-full text-left p-4 hover:bg-cc-soft transition-colors ${activeConvId === c.id ? 'bg-cc-soft' : ''}`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-bold text-sm">{c.other_party_name}</span>
                  {c.unread_count > 0 && (
                    <span className="px-2 py-0.5 rounded-full bg-cc-primary text-white text-[10px] font-bold">{c.unread_count}</span>
                  )}
                </div>
                <div className="text-xs font-medium text-cc-primary mt-0.5">{c.subject}</div>
                <div className="text-xs text-cc-muted truncate mt-1">{c.last_message}</div>
              </button>
            ))}
          </Card>

          <Card className="md:col-span-8 p-5 flex flex-col min-h-[400px]">
            {!activeConvId ? (
              <div className="flex-1 flex items-center justify-center text-sm text-cc-muted">
                Select a conversation to read and reply.
              </div>
            ) : (
              <>
                <div className="pb-3 border-b border-cc-border font-display font-bold text-base">
                  {thread?.conversation?.subject}
                </div>
                <div className="flex-1 overflow-y-auto py-4 space-y-3">
                  {(thread?.messages || []).map((m: any) => (
                    <div key={m.id} className={`flex flex-col ${m.is_mine ? 'items-end' : 'items-start'}`}>
                      <div className={`max-w-[80%] px-4 py-2.5 rounded-2xl text-sm ${m.is_mine ? 'bg-cc-primary text-white' : 'bg-cc-soft text-cc-text'}`}>
                        {m.body}
                      </div>
                      <span className="text-[10px] text-cc-muted mt-1">{formatISTDateTime(m.created_at)}</span>
                    </div>
                  ))}
                </div>
                <form
                  className="pt-3 border-t border-cc-border flex gap-2"
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (body.trim()) sendMut.mutate();
                  }}
                >
                  <input
                    value={body}
                    onChange={(e) => setBody(e.target.value)}
                    placeholder="Write a message..."
                    className="flex-1 h-11 px-3.5 rounded-xl border border-cc-border text-sm"
                  />
                  <Button type="submit" loading={sendMut.isPending}><Send className="w-4 h-4" /></Button>
                </form>
              </>
            )}
          </Card>
        </div>
      )}
    </PortalLayout>
  );
}

export function NotificationsPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({ queryKey: ['notifications'], queryFn: () => api.get<any>('/notifications') });
  const { data: prefs } = useQuery({ queryKey: ['notif-prefs'], queryFn: () => api.get<any>('/notifications/preferences') });

  const readAllMut = useMutation({
    mutationFn: () => api.post('/notifications/read-all'),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications'] }),
  });

  const prefMut = useMutation({
    mutationFn: (patch: any) => api.patch('/notifications/preferences', patch),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notif-prefs'] }),
  });

  const portalRole = user?.role === 'farmer' ? 'farmer' : user?.role === 'admin' ? 'admin' : 'buyer';

  return (
    <PortalLayout role={portalRole} title="Notifications & Preferences">
      <div className="max-w-4xl space-y-6">
        <div className="flex items-center justify-between">
          <span className="text-sm text-cc-muted">Unread: {data?.unread_count || 0}</span>
          <Button size="sm" variant="outline" onClick={() => readAllMut.mutate()}>
            <CheckCheck className="w-4 h-4" /> Mark All Read
          </Button>
        </div>

        {isLoading ? <Skeleton className="h-48" /> : !data?.items?.length ? (
          <EmptyState icon={<Bell className="w-6 h-6" />} title="All caught up" description="No notifications at the moment." />
        ) : (
          <Card className="divide-y divide-cc-border">
            {data.items.map((n: any) => (
              <div key={n.id} className={`p-4 flex items-start justify-between gap-3 ${!n.is_read ? 'bg-cc-soft/40' : ''}`}>
                <div>
                  <div className="font-bold text-sm">{n.title}</div>
                  <div className="text-xs text-cc-muted mt-0.5">{n.message}</div>
                  <div className="text-[11px] text-cc-muted mt-1">{formatISTDateTime(n.created_at)}</div>
                </div>
                {!n.is_read && <span className="w-2.5 h-2.5 rounded-full bg-cc-primary mt-1.5 shrink-0" />}
              </div>
            ))}
          </Card>
        )}

        {prefs && (
          <Card className="p-5 space-y-3">
            <h2 className="font-display font-bold text-base">Notification Preferences</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-sm">
              {[
                ['order_updates', 'In-App Order Updates'],
                ['messages', 'In-App New Messages'],
                ['verification_and_account', 'Verification & Account Alerts'],
                ['ai_and_demand', 'AI & Demand Insights'],
              ].map(([k, label]) => (
                <label key={k} className="flex items-center gap-2 p-2.5 rounded-xl border border-cc-border">
                  <input
                    type="checkbox"
                    checked={Boolean(prefs[k])}
                    onChange={(e) => prefMut.mutate({ [k]: e.target.checked })}
                  />
                  <span>{label}</span>
                </label>
              ))}
            </div>
            <p className="text-xs text-cc-muted">External Email/SMS/Push transports activate automatically when provider credentials are configured.</p>
          </Card>
        )}
      </div>
    </PortalLayout>
  );
}

export function SupportAndDisputesPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const qc = useQueryClient();

  const [category, setCategory] = useState('order_issue');
  const [subject, setSubject] = useState('');
  const [description, setDescription] = useState('');
  const [file, setFile] = useState<File | null>(null);

  const { data: tickets } = useQuery({ queryKey: ['support-tickets'], queryFn: () => api.get<any[]>('/support/tickets') });
  const { data: disputes } = useQuery({ queryKey: ['my-disputes'], queryFn: () => api.get<any[]>('/disputes') });

  const createMut = useMutation({
    mutationFn: () => {
      const fd = new FormData();
      fd.append('category', category);
      fd.append('subject', subject);
      fd.append('description', description);
      if (file) fd.append('evidence', file);
      return api.upload('/support/tickets', fd);
    },
    onSuccess: () => {
      setSubject('');
      setDescription('');
      setFile(null);
      qc.invalidateQueries({ queryKey: ['support-tickets'] });
      showToast('Support ticket submitted!', 'success');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  const portalRole = user?.role === 'farmer' ? 'farmer' : user?.role === 'admin' ? 'admin' : 'buyer';

  return (
    <PortalLayout role={portalRole} title="Customer Support & Disputes">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="p-6 lg:col-span-5 space-y-4">
          <div className="font-display font-bold text-lg flex items-center gap-2">
            <HelpCircle className="w-5 h-5 text-cc-primary" /> Open a Support Ticket
          </div>
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              createMut.mutate();
            }}
          >
            <select value={category} onChange={(e) => setCategory(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm bg-white">
              <option value="order_issue">Order & Fulfilment Issue</option>
              <option value="delivery_question">Delivery / Pickup Question</option>
              <option value="payment_refund">Payment or Demo Refund</option>
              <option value="account_help">Account & Verification</option>
            </select>
            <input required value={subject} onChange={(e) => setSubject(e.target.value)} placeholder="Subject *" className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
            <textarea required minLength={10} rows={3} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Describe your issue..." className="w-full p-3 rounded-xl border border-cc-border text-sm" />
            <input type="file" accept=".jpg,.jpeg,.png,.webp,.pdf" onChange={(e) => setFile(e.target.files?.[0] || null)} className="text-xs" />
            <Button type="submit" className="w-full" loading={createMut.isPending}>Submit Support Ticket</Button>
          </form>
        </Card>

        <div className="lg:col-span-7 space-y-5">
          <Card className="p-5 space-y-3">
            <h2 className="font-display font-bold text-lg">Your Support Tickets</h2>
            {!tickets?.length ? <p className="text-sm text-cc-muted">No support tickets submitted.</p> : (
              <div className="divide-y divide-cc-border">
                {tickets.map((t) => (
                  <div key={t.id} className="py-3 text-sm space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-bold">{t.ticket_number}: {t.subject}</span>
                      <StatusBadge status={t.status} />
                    </div>
                    <p className="text-xs text-cc-muted">{t.description}</p>
                    {t.admin_response && <div className="text-xs text-cc-primary font-semibold">Admin: {t.admin_response}</div>}
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card className="p-5 space-y-3">
            <h2 className="font-display font-bold text-lg">Your Order Disputes</h2>
            {!disputes?.length ? <p className="text-sm text-cc-muted">No order disputes raised.</p> : (
              <div className="divide-y divide-cc-border">
                {disputes.map((d) => (
                  <div key={d.id} className="py-3 text-sm space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-bold">{d.dispute_number} — {d.reason}</span>
                      <StatusBadge status={d.status} />
                    </div>
                    {d.admin_notes && <div className="text-xs text-cc-primary">Resolution: {d.admin_notes}</div>}
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      </div>
    </PortalLayout>
  );
}

export function AccountSettingsPage() {
  const { user, refreshUser, logout } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [email, setEmail] = useState(user?.email || '');
  const [currPw, setCurrPw] = useState('');
  const [newPw, setNewPw] = useState('');

  React.useEffect(() => {
    if (user) {
      setFullName((prev) => prev || user.full_name || '');
      setEmail((prev) => prev || user.email || '');
    }
  }, [user]);

  const updateMut = useMutation({
    mutationFn: () => api.patch('/auth/me', { full_name: fullName, email: email || null }),
    onSuccess: async () => {
      await refreshUser();
      showToast('Account details updated', 'success');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  const pwMut = useMutation({
    mutationFn: () => api.post('/auth/change-password', { current_password: currPw, new_password: newPw }),
    onSuccess: () => {
      setCurrPw('');
      setNewPw('');
      showToast('Password updated', 'success');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  const deleteMut = useMutation({
    mutationFn: () => api.delete('/auth/me'),
    onSuccess: async () => {
      await logout();
      showToast('Account deactivated and anonymized.', 'info');
      navigate('/');
    },
    onError: (err: any) => showToast(err.message, 'error'),
  });

  const portalRole = user?.role === 'farmer' ? 'farmer' : user?.role === 'admin' ? 'admin' : 'buyer';

  return (
    <PortalLayout role={portalRole} title="Account Settings">
      <div className="max-w-2xl space-y-6">
        <Card className="p-6 space-y-4">
          <div className="flex items-center gap-2 font-display font-bold text-lg">
            <Settings className="w-5 h-5 text-cc-primary" /> Profile Details
          </div>
          <div className="space-y-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Full Name</label>
              <input value={fullName} onChange={(e) => setFullName(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Email</label>
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} className="w-full h-11 px-3 rounded-xl border border-cc-border text-sm" />
            </div>
            <Button onClick={() => updateMut.mutate()} loading={updateMut.isPending}>Save Changes</Button>
          </div>
        </Card>

        <Card className="p-6 space-y-4">
          <h2 className="font-display font-bold text-lg">Change Password</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input type="password" value={currPw} onChange={(e) => setCurrPw(e.target.value)} placeholder="Current password" className="h-11 px-3 rounded-xl border border-cc-border text-sm" />
            <input type="password" value={newPw} onChange={(e) => setNewPw(e.target.value)} placeholder="New password (min 8 chars)" className="h-11 px-3 rounded-xl border border-cc-border text-sm" />
          </div>
          <Button variant="outline" onClick={() => pwMut.mutate()} loading={pwMut.isPending}>Update Password</Button>
        </Card>

        {user?.role !== 'admin' && (
          <Card className="p-6 border-red-200 bg-red-50/40 space-y-3">
            <h2 className="font-display font-bold text-base text-red-900">Deactivate & Anonymize Account</h2>
            <p className="text-xs text-red-800">Permanently disables login and anonymizes your personal identifiers when no active orders are pending.</p>
            <Button variant="danger" size="sm" onClick={() => deleteMut.mutate()} loading={deleteMut.isPending}>
              Deactivate My Account
            </Button>
          </Card>
        )}
      </div>
    </PortalLayout>
  );
}
