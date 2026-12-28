import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Building2, Sprout, ShoppingBag, ArrowRight, Eye, EyeOff } from 'lucide-react';
import { useAuth } from '../../lib/auth';
import { MainLayout } from '../../components/layout/AppShells';
import { Badge, Button, Card } from '../../components/ui/Primitives';
import { useToast } from '../../components/ui/Toast';

const loginSchema = z.object({
  identifier: z.string().min(3, 'Enter your mobile number or email'),
  password: z.string().min(1, 'Enter your password'),
});

const registerSchema = z.object({
  full_name: z.string().min(2, 'Full name is required'),
  phone: z
    .string()
    .transform((v) => v.replace(/[\s\-()]/g, ''))
    .pipe(z.string().regex(/^(?:\+91|91|0)?[6-9]\d{9}$/, 'Enter a valid 10-digit Indian mobile number')),
  email: z.string().email('Enter a valid email').optional().or(z.literal('')),
  password: z.string().min(8, 'Password must be at least 8 characters'),
  role: z.enum(['buyer', 'farmer']),
  buyer_type: z.enum(['consumer', 'business']).optional(),
  business_name: z.string().optional(),
  business_type: z.string().optional(),
  pincode: z.string().regex(/^[1-9]\d{5}$/, 'Enter a valid 6-digit PIN code').optional().or(z.literal('')),
});

const DEMO_ACCOUNTS = [
  { label: 'Farmer (Ramesh)', id: 'ramesh.farmer@cropcart.demo', role: 'Farmer' },
  { label: 'Consumer (Ananya)', id: 'ananya.buyer@cropcart.demo', role: 'Buyer' },
  { label: 'Business (Spice Garden)', id: 'spicegarden.b2b@cropcart.demo', role: 'B2B' },
];

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const { showToast } = useToast();
  const [errorMsg, setErrorMsg] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [selectedDemo, setSelectedDemo] = useState<string | null>(null);

  const requestedNext = params.get('next');
  const requestedFarmer = params.get('role') === 'farmer';

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof loginSchema>>({
    resolver: zodResolver(loginSchema),
  });

  React.useEffect(() => {
    if (requestedFarmer) {
      setSelectedDemo('ramesh.farmer@cropcart.demo');
      setValue('identifier', 'ramesh.farmer@cropcart.demo', { shouldDirty: true });
      setValue('password', 'CropCart@2026', { shouldDirty: true });
    }
  }, [requestedFarmer, setValue]);

  const navigateByRole = (user: { role: string }) => {
    if (requestedNext && requestedNext.startsWith(`/${user.role}`)) {
      navigate(requestedNext);
    } else if (user.role === 'farmer') navigate('/farmer/dashboard');
    else if (user.role === 'admin') navigate('/admin/dashboard');
    else navigate('/buyer/dashboard');
  };

  const onSubmit = async (vals: z.infer<typeof loginSchema>) => {
    setErrorMsg('');
    try {
      const user = await login(vals.identifier.trim(), vals.password);
      showToast(`Welcome back, ${user.full_name}`, 'success');
      navigateByRole(user);
    } catch (err: any) {
      const msg = err.message || 'Login failed.';
      if (msg.toLowerCase().includes('invalid credentials')) {
        setErrorMsg(
          'No matching account found or incorrect password. If you are new to CropCart, click "Create an account" below to register—or select a Demo Account preset.'
        );
      } else {
        setErrorMsg(msg);
      }
    }
  };

  return (
    <MainLayout>
      <div className="max-w-md mx-auto px-4 py-12">
        <Card className="p-6 sm:p-8">
          <h1 className="font-display text-2xl font-extrabold text-cc-text">Sign in to CropCart</h1>
          <p className="mt-1 text-sm text-cc-muted">Access your farm storefront, buyer orders, or admin console.</p>

          {errorMsg && (
            <div className="mt-4 p-3 rounded-xl bg-red-50 border border-red-200 text-sm text-red-800" role="alert">
              {errorMsg}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4">
            <div>
              <label className="block text-sm font-semibold text-cc-text mb-1.5" htmlFor="login-id">
                Mobile Number or Email
              </label>
              <input
                id="login-id"
                type="text"
                placeholder="+919820011223 or email"
                {...register('identifier')}
                className="w-full h-11 px-3.5 rounded-xl border border-cc-border text-sm focus:outline-none focus:ring-2 focus:ring-cc-primary"
              />
              {errors.identifier && <p className="mt-1 text-xs text-red-600">{errors.identifier.message}</p>}
            </div>

            <div>
              <label className="block text-sm font-semibold text-cc-text mb-1.5" htmlFor="login-pw">
                Password
              </label>
              <div className="relative">
                <input
                  id="login-pw"
                  type={showPw ? 'text' : 'password'}
                  autoComplete="current-password"
                  {...register('password')}
                  className="w-full h-11 pl-3.5 pr-11 rounded-xl border border-cc-border text-sm focus:outline-none focus:ring-2 focus:ring-cc-primary"
                />
                <button
                  type="button"
                  onClick={() => setShowPw((v) => !v)}
                  aria-label={showPw ? 'Hide password' : 'Show password'}
                  className="absolute right-2 top-1/2 -translate-y-1/2 w-9 h-9 rounded-lg flex items-center justify-center text-cc-muted hover:text-cc-text hover:bg-cc-soft"
                >
                  {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              {errors.password && <p className="mt-1 text-xs text-red-600">{errors.password.message}</p>}
            </div>

            <Button type="submit" className="w-full" size="lg" loading={isSubmitting}>
              Sign In
            </Button>
          </form>

          {/* Development Demo Account Selector */}
          <div className="mt-6 pt-5 border-t border-cc-border">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold uppercase tracking-wider text-cc-muted">Demo Accounts (Dev)</span>
              <Badge tone="yellow">Password: CropCart@2026</Badge>
            </div>
            <p className="text-xs text-cc-muted mb-2.5">
              Click a preset below to fill credentials, then click <strong>Sign In</strong>:
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.id}
                  type="button"
                  onClick={() => {
                    setErrorMsg('');
                    setSelectedDemo(acc.id);
                    setValue('identifier', acc.id, { shouldValidate: true, shouldDirty: true });
                    setValue('password', 'CropCart@2026', { shouldValidate: true, shouldDirty: true });
                  }}
                  className={`text-left p-2.5 rounded-xl border text-xs transition-colors ${
                    selectedDemo === acc.id
                      ? 'border-cc-primary bg-cc-soft ring-2 ring-cc-primary/20'
                      : 'border-cc-border hover:bg-cc-soft'
                  }`}
                >
                  <div className="font-bold text-cc-primary">{acc.label}</div>
                  <div className="text-[11px] text-cc-muted truncate">{acc.role} preset</div>
                </button>
              ))}
            </div>
            <p className="mt-2.5 text-[11px] text-cc-muted">
              Administrator (Saksham Singh): sign in above using your dedicated admin mobile/email and password.
            </p>
          </div>

          <p className="mt-6 text-center text-sm text-cc-muted">
            New to CropCart?{' '}
            <Link to="/register" className="font-semibold text-cc-primary hover:underline">
              Create an account
            </Link>
          </p>
        </Card>
      </div>
    </MainLayout>
  );
}

export function RegisterPage() {
  const { register: registerUser } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const { showToast } = useToast();
  const [errorMsg, setErrorMsg] = useState('');
  const [showRegPw, setShowRegPw] = useState(false);

  const initialRole = params.get('role') === 'farmer' ? 'farmer' : 'buyer';

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof registerSchema>>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      role: initialRole,
      buyer_type: 'consumer',
      business_type: 'restaurant',
    },
  });

  const role = watch('role');
  const buyerType = watch('buyer_type');

  const onSubmit = async (vals: z.infer<typeof registerSchema>) => {
    setErrorMsg('');
    try {
      const payload = {
        ...vals,
        email: vals.email || null,
        pincode: vals.pincode || null,
      };
      const user = await registerUser(payload);
      showToast('Account created successfully!', 'success');
      if (user.role === 'farmer') navigate('/farmer/onboarding');
      else navigate('/buyer/onboarding');
    } catch (err: any) {
      setErrorMsg(err.message || 'Registration failed.');
    }
  };

  return (
    <MainLayout>
      <div className="max-w-lg mx-auto px-4 py-10">
        <Card className="p-6 sm:p-8">
          <h1 className="font-display text-2xl font-extrabold text-cc-text">Join CropCart</h1>
          <p className="mt-1 text-sm text-cc-muted">Fresh from Farms. Direct to You.</p>

          {errorMsg && (
            <div className="mt-4 p-3 rounded-xl bg-red-50 border border-red-200 text-sm text-red-800" role="alert">
              {errorMsg}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4">
            {/* Role Toggle */}
            <div className="grid grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => setValue('role', 'buyer')}
                className={`p-3.5 rounded-xl border text-left transition-all ${
                  role === 'buyer' ? 'border-cc-primary bg-cc-soft ring-2 ring-cc-primary/20' : 'border-cc-border hover:bg-cc-bg'
                }`}
              >
                <ShoppingBag className="w-5 h-5 text-cc-primary mb-1.5" />
                <div className="font-display font-bold text-sm">I want to Buy</div>
                <div className="text-xs text-cc-muted">Consumer or Business</div>
              </button>
              <button
                type="button"
                onClick={() => setValue('role', 'farmer')}
                className={`p-3.5 rounded-xl border text-left transition-all ${
                  role === 'farmer' ? 'border-cc-primary bg-cc-soft ring-2 ring-cc-primary/20' : 'border-cc-border hover:bg-cc-bg'
                }`}
              >
                <Sprout className="w-5 h-5 text-cc-primary mb-1.5" />
                <div className="font-display font-bold text-sm">I am a Farmer</div>
                <div className="text-xs text-cc-muted">Sell farm produce</div>
              </button>
            </div>

            {role === 'buyer' && (
              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={() => setValue('buyer_type', 'consumer')}
                  className={`min-h-[44px] px-3 rounded-xl border text-xs font-semibold ${
                    buyerType === 'consumer' ? 'bg-cc-primary text-white border-cc-primary' : 'bg-white border-cc-border'
                  }`}
                >
                  Individual Consumer
                </button>
                <button
                  type="button"
                  onClick={() => setValue('buyer_type', 'business')}
                  className={`min-h-[44px] px-3 rounded-xl border text-xs font-semibold inline-flex items-center justify-center gap-1.5 ${
                    buyerType === 'business' ? 'bg-cc-primary text-white border-cc-primary' : 'bg-white border-cc-border'
                  }`}
                >
                  <Building2 className="w-4 h-4" /> Business / Restaurant
                </button>
              </div>
            )}

            <div>
              <label className="block text-sm font-semibold mb-1" htmlFor="reg-name">Full Name</label>
              <input id="reg-name" {...register('full_name')} placeholder="e.g., Priya Kulkarni" className="w-full h-11 px-3.5 rounded-xl border border-cc-border text-sm" />
              {errors.full_name && <p className="mt-1 text-xs text-red-600">{errors.full_name.message}</p>}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-sm font-semibold mb-1" htmlFor="reg-phone">Mobile (+91)</label>
                <input id="reg-phone" {...register('phone')} placeholder="+919876543210" className="w-full h-11 px-3.5 rounded-xl border border-cc-border text-sm" />
                {errors.phone && <p className="mt-1 text-xs text-red-600">{errors.phone.message}</p>}
              </div>
              <div>
                <label className="block text-sm font-semibold mb-1" htmlFor="reg-pin">PIN Code (optional)</label>
                <input id="reg-pin" {...register('pincode')} placeholder="400001" className="w-full h-11 px-3.5 rounded-xl border border-cc-border text-sm" />
                {errors.pincode && <p className="mt-1 text-xs text-red-600">{errors.pincode.message}</p>}
              </div>
            </div>

            {role === 'buyer' && buyerType === 'business' && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 p-3.5 rounded-xl bg-cc-bg border border-cc-border">
                <div>
                  <label className="block text-xs font-semibold mb-1">Business Name</label>
                  <input {...register('business_name')} placeholder="Fresh Kitchen Pvt Ltd" className="w-full h-10 px-3 rounded-lg border border-cc-border bg-white text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Business Type</label>
                  <select {...register('business_type')} className="w-full h-10 px-3 rounded-lg border border-cc-border bg-white text-sm">
                    <option value="restaurant">Restaurant / Cafe</option>
                    <option value="grocery_store">Grocery Store</option>
                    <option value="retailer">Retailer</option>
                    <option value="bulk_purchaser">Bulk Purchaser</option>
                    <option value="institutional">Institutional Buyer</option>
                  </select>
                </div>
              </div>
            )}

            <div>
              <label className="block text-sm font-semibold mb-1" htmlFor="reg-email">
                Email {role === 'farmer' ? '(Optional)' : '(Optional)'}
              </label>
              <input id="reg-email" type="email" {...register('email')} placeholder="you@example.com" className="w-full h-11 px-3.5 rounded-xl border border-cc-border text-sm" />
              {errors.email && <p className="mt-1 text-xs text-red-600">{errors.email.message}</p>}
            </div>

            <div>
              <label className="block text-sm font-semibold mb-1" htmlFor="reg-pw">Password (min 8 chars)</label>
              <div className="relative">
                <input id="reg-pw" type={showRegPw ? 'text' : 'password'} autoComplete="new-password" {...register('password')} className="w-full h-11 pl-3.5 pr-11 rounded-xl border border-cc-border text-sm" />
                <button
                  type="button"
                  onClick={() => setShowRegPw((v) => !v)}
                  aria-label={showRegPw ? 'Hide password' : 'Show password'}
                  className="absolute right-2 top-1/2 -translate-y-1/2 w-9 h-9 rounded-lg flex items-center justify-center text-cc-muted hover:text-cc-text hover:bg-cc-soft"
                >
                  {showRegPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              {errors.password && <p className="mt-1 text-xs text-red-600">{errors.password.message}</p>}
            </div>

            <Button type="submit" size="lg" className="w-full" loading={isSubmitting}>
              Create CropCart Account <ArrowRight className="w-4 h-4" />
            </Button>
          </form>

          <p className="mt-6 text-center text-sm text-cc-muted">
            Already registered?{' '}
            <Link to="/login" className="font-semibold text-cc-primary hover:underline">
              Sign in
            </Link>
          </p>
        </Card>
      </div>
    </MainLayout>
  );
}
