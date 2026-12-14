import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Bot, Camera, CheckCircle2, HelpCircle, IndianRupee, Mail, ShieldCheck, Sparkles, TrendingUp } from 'lucide-react';
import { MainLayout } from '../../components/layout/AppShells';
import { Badge, Button, Card } from '../../components/ui/Primitives';
import { useToast } from '../../components/ui/Toast';

export function AboutPage() {
  return (
    <MainLayout>
      <div className="max-w-4xl mx-auto px-4 sm:px-6 py-12 space-y-6">
        <Badge tone="green">About CropCart</Badge>
        <h1 className="font-display text-3xl sm:text-4xl font-extrabold text-cc-text">
          Empowering Farmers. Connecting Communities.
        </h1>
        <p className="text-base text-cc-muted leading-relaxed">
          CropCart is an Indian agritech marketplace built to bridge the gap between growers and buyers. Farmers keep full control of their pricing and stock while buyers—from families to restaurants and grocery retailers—discover verified farms, clear produce grades, and transparent fulfilment.
        </p>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
          <Card className="p-6">
            <h2 className="font-display font-bold text-lg text-cc-primary">For Farmers</h2>
            <p className="mt-2 text-sm text-cc-muted leading-relaxed">
              Reach consumers and bulk buyers directly, track real inventory, receive order updates, view demand insights, and keep a clear ledger of every order and payout.
            </p>
          </Card>
          <Card className="p-6">
            <h2 className="font-display font-bold text-lg text-cc-primary">For Buyers</h2>
            <p className="mt-2 text-sm text-cc-muted leading-relaxed">
              Know exactly which village and farm your produce comes from, compare unit-consistent prices, buy across multiple farmers in one cart, and leave verified purchase reviews.
            </p>
          </Card>
        </div>
      </div>
    </MainLayout>
  );
}

export function HowItWorksPage() {
  return (
    <MainLayout>
      <div className="max-w-5xl mx-auto px-4 sm:px-6 py-12 space-y-8">
        <div>
          <Badge tone="green">Workflow</Badge>
          <h1 className="font-display text-3xl font-extrabold text-cc-text mt-2">How CropCart Works</h1>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <Card className="p-6 space-y-3">
            <h2 className="font-display font-bold text-xl text-cc-primary">Farmer Journey</h2>
            <ul className="space-y-2.5 text-sm text-cc-text">
              <li className="flex gap-2"><CheckCircle2 className="w-4 h-4 text-cc-secondary shrink-0 mt-0.5" /> Register with Indian mobile number and complete farm profile.</li>
              <li className="flex gap-2"><CheckCircle2 className="w-4 h-4 text-cc-secondary shrink-0 mt-0.5" /> Submit verification documents for admin review (zero Aadhaar/bank passwords collected).</li>
              <li className="flex gap-2"><CheckCircle2 className="w-4 h-4 text-cc-secondary shrink-0 mt-0.5" /> Upload produce photos, run prototype CV quality grading, and set your selling price & stock.</li>
              <li className="flex gap-2"><CheckCircle2 className="w-4 h-4 text-cc-secondary shrink-0 mt-0.5" /> Accept incoming orders, update preparation & dispatch, and track earnings.</li>
            </ul>
          </Card>
          <Card className="p-6 space-y-3">
            <h2 className="font-display font-bold text-xl text-cc-primary">Buyer & Business Journey</h2>
            <ul className="space-y-2.5 text-sm text-cc-text">
              <li className="flex gap-2"><CheckCircle2 className="w-4 h-4 text-cc-secondary shrink-0 mt-0.5" /> Search produce by crop, grade, location, or verified status.</li>
              <li className="flex gap-2"><CheckCircle2 className="w-4 h-4 text-cc-secondary shrink-0 mt-0.5" /> Compare farmers using matching units (never mixing kg and quintal prices).</li>
              <li className="flex gap-2"><CheckCircle2 className="w-4 h-4 text-cc-secondary shrink-0 mt-0.5" /> Checkout across multiple farmers in one unified cart with stock reservation protection.</li>
              <li className="flex gap-2"><CheckCircle2 className="w-4 h-4 text-cc-secondary shrink-0 mt-0.5" /> Request bulk quotes (for business buyers), track delivery or pickup, and rate completed orders.</li>
            </ul>
          </Card>
        </div>
      </div>
    </MainLayout>
  );
}

export function AiFeaturesPage() {
  return (
    <MainLayout>
      <div className="max-w-5xl mx-auto px-4 sm:px-6 py-12 space-y-8">
        <div>
          <Badge tone="yellow">Explainable AI</Badge>
          <h1 className="font-display text-3xl font-extrabold text-cc-text mt-2">
            Honest, Data-Grounded Agricultural Intelligence
          </h1>
          <p className="mt-2 text-sm text-cc-muted max-w-2xl">
            Every AI capability in CropCart clearly distinguishes between trained models, prototype visual heuristics, and live database estimates—and never fabricates prices or food safety claims.
          </p>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {[
            {
              icon: Camera,
              title: 'Prototype Visual Quality Grading',
              desc: 'Evaluates visible color vibrancy, blemish pixel ratios, and image sharpness for Tomatoes, Potatoes, Onions, Apples, Bananas, and Mangoes. Farmers always confirm or adjust the final grade.',
            },
            {
              icon: IndianRupee,
              title: 'Smart Pricing Engine',
              desc: 'Calculates suggested Min, Regular, and Premium INR price bands per unit using real comparable platform listings and order records, clearly displaying sample size and reliability.',
            },
            {
              icon: TrendingUp,
              title: 'Demand & Shortage Forecasting',
              desc: 'Aggregates real platform orders and remaining inventory to spotlight rising demand crops, low-stock warnings, and slow-moving listings.',
            },
            {
              icon: Bot,
              title: 'CropCart AI Assistant & Matching',
              desc: 'Matches buyers with farmers using transparent proximity, grade, and rating scores, and answers stock/order/catalog questions straight from verified DB records.',
            },
          ].map((item) => (
            <Card key={item.title} className="p-6">
              <div className="w-10 h-10 rounded-xl bg-cc-soft text-cc-primary flex items-center justify-center mb-3">
                <item.icon className="w-5 h-5" />
              </div>
              <h2 className="font-display font-bold text-lg text-cc-text">{item.title}</h2>
              <p className="mt-2 text-sm text-cc-muted leading-relaxed">{item.desc}</p>
            </Card>
          ))}
        </div>
      </div>
    </MainLayout>
  );
}

export function FaqPage() {
  const faqs = [
    ['Are payments real in this version?', 'In the current MVP build, CropCart uses a clearly labelled Simulated Demo Payment Gateway so you can test successful, failed, and refunded checkout flows without real money transfers. Razorpay gateway & webhook interfaces are ready for merchant credentials.'],
    ['How does multi-farmer checkout work?', 'You can add produce from any number of farmers into one cart. At checkout, CropCart validates stock atomically, creates one shared Checkout Group, and generates separate seller Orders so each farmer sees and fulfils only their items.'],
    ['Are farmers verified automatically?', 'No. Newly registered farmers start as Not Submitted and must submit profile and document records for Administrator review before receiving a Verified badge.'],
    ['How are AI grades generated?', 'The current quality service runs a transparent Pillow computer-vision heuristic evaluating surface color, blemishes, and sharpness. Visual photos cannot assess pesticide residue or internal condition.'],
  ];
  return (
    <MainLayout>
      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-12 space-y-6">
        <h1 className="font-display text-3xl font-extrabold text-cc-text">Frequently Asked Questions</h1>
        <div className="space-y-4">
          {faqs.map(([q, a]) => (
            <Card key={q} className="p-5">
              <h2 className="font-display font-bold text-base text-cc-primary flex items-center gap-2">
                <HelpCircle className="w-4 h-4 shrink-0" />
                {q}
              </h2>
              <p className="mt-2 text-sm text-cc-muted leading-relaxed">{a}</p>
            </Card>
          ))}
        </div>
      </div>
    </MainLayout>
  );
}

export function ContactPage() {
  const { showToast } = useToast();
  const [sent, setSent] = useState(false);
  return (
    <MainLayout>
      <div className="max-w-2xl mx-auto px-4 sm:px-6 py-12">
        <Card className="p-6 sm:p-8">
          <h1 className="font-display text-2xl font-extrabold text-cc-text">Contact CropCart</h1>
          <p className="mt-1 text-sm text-cc-muted">Questions about farmer onboarding, bulk purchasing, or platform partnerships?</p>
          {sent ? (
            <div className="mt-6 p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-sm text-emerald-900">
              Thank you! For authenticated order or account assistance, please also use the <Link to="/support" className="font-bold underline">In-App Support Centre</Link>.
            </div>
          ) : (
            <form
              className="mt-6 space-y-4"
              onSubmit={(e) => {
                e.preventDefault();
                setSent(true);
                showToast('Enquiry noted. Logged-in users can also open tracked tickets in Support.', 'success');
              }}
            >
              <input required placeholder="Your Name" className="w-full h-11 px-3.5 rounded-xl border border-cc-border text-sm" />
              <input required type="email" placeholder="Email Address" className="w-full h-11 px-3.5 rounded-xl border border-cc-border text-sm" />
              <textarea required rows={4} placeholder="How can we help?" className="w-full p-3.5 rounded-xl border border-cc-border text-sm" />
              <Button type="submit">
                <Mail className="w-4 h-4" /> Send Message
              </Button>
            </form>
          )}
        </Card>
      </div>
    </MainLayout>
  );
}

export function PolicyPage({ kind }: { kind: 'terms' | 'privacy' | 'refund' | 'delivery' }) {
  const content: Record<string, { title: string; points: string[] }> = {
    terms: {
      title: 'Terms & Conditions (Draft MVP Policy)',
      points: [
        'CropCart operates as an agricultural marketplace connecting independent Indian farmers and buyers.',
        'Farmers set their own product listings, available stock, and selling prices, and remain responsible for accurate produce grading and descriptions.',
        'This draft policy is provided for product development and demonstration and must undergo formal legal review prior to commercial operation.',
      ],
    },
    privacy: {
      title: 'Privacy Policy (Draft MVP Policy)',
      points: [
        'CropCart collects only essential profile, location (village/district/state/PIN), and transaction records needed to operate marketplace fulfilment.',
        'CropCart never requests or stores Aadhaar numbers, bank account passwords, or payment card numbers/CVVs.',
        'Private verification documents and dispute evidence are stored separately and accessible solely to the submitting user and authorized administrators.',
      ],
    },
    refund: {
      title: 'Refund Policy (Draft MVP Policy)',
      points: [
        'Orders cancelled prior to farmer dispatch or rejected by the farmer are eligible for inventory restoration and refund review.',
        'In development mode, refunds are recorded via the simulated payment gateway ledger and clearly marked as demonstration transactions.',
        'Buyers and farmers may open order disputes with supporting evidence for administrator review.',
      ],
    },
    delivery: {
      title: 'Delivery & Pickup Policy (Draft MVP Policy)',
      points: [
        'Farmers configure delivery PIN serviceability, minimum order values, preparation lead times, and delivery fees or farm pickup availability.',
        'Buyers verify PIN serviceability before checkout, and all delivery charges are displayed transparently prior to confirmation.',
        'Live GPS tracking is not claimed where third-party courier integrations are inactive.',
      ],
    },
  };
  const doc = content[kind];
  return (
    <MainLayout>
      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-12">
        <Card className="p-6 sm:p-8 space-y-4">
          <div className="flex items-center gap-2 text-cc-primary text-xs font-bold uppercase tracking-wider">
            <ShieldCheck className="w-4 h-4" /> Draft Platform Policy
          </div>
          <h1 className="font-display text-2xl sm:text-3xl font-extrabold text-cc-text">{doc.title}</h1>
          <ul className="space-y-3 pt-2 text-sm text-cc-text leading-relaxed list-disc pl-5">
            {doc.points.map((pt) => (
              <li key={pt}>{pt}</li>
            ))}
          </ul>
        </Card>
      </div>
    </MainLayout>
  );
}
