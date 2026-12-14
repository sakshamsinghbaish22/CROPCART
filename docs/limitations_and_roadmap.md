# CROPCART — Known Limitations & Future Roadmap

## Current Known Limitations (MVP Stage)
1. **Payments & Farmer Payouts**: Uses a simulated demo payment gateway (`demo_simulator`) and simulated payout ledger (`demo_settled` / `pending`). Real Razorpay checkout + verified webhooks require live/test merchant credentials, and actual bank transfers require a licensed payout integration (e.g. RazorpayX / IMPS/UPI payout API).
2. **AI Produce Quality Assessment**: Uses a modular Pillow pixel/color/blemish heuristic (`prototype_cv_heuristic`) rather than a dataset-trained deep computer vision model. Visual photography cannot verify pesticide residue, internal rot, or food safety.
3. **Market Reference Pricing & Mandi Data**: Uses genuine platform listings and historical order records rather than live external Agmarknet/eNAM feeds.
4. **Demand Forecasting**: Computes trends from existing database orders and stock velocity. With seeded/early data, outputs are clearly marked as demonstration/early-data estimates.
5. **Delivery & Logistics**: Uses PIN-code/radius serviceability rules and farmer-managed or buyer-pickup fulfillment. No live GPS courier tracking or third-party carrier webhook is active without credentials.
6. **External Notifications**: In-app notifications operate fully via the database; Email/SMS/Web Push adapters are interface-ready stubs until provider credentials are supplied.
7. **Localization & Offline Sync**: Primary UI language is English (`en-IN`) with INR/IST formatting; Hindi and regional language translations are planned. PWA caches static shell/assets and provides an offline page, while checkout/payments intentionally require live connectivity.

## Future Commercial Roadmap
1. **Phase 2 — Live Payments & Logistics**: Enable Razorpay Orders/Webhooks, RazorpayX automated farmer settlements, and hyperlocal logistics carrier webhooks (Shiprocket/Porter/Dunzo equivalents).
2. **Phase 3 — Trained Produce CV & Mandi Feeds**: Train MobileNet/EfficientNet crop grading models per produce variety and integrate official Agmarknet/state APMC daily price feeds.
3. **Phase 4 — Multilingual Voice-First UX**: Add Hindi, Marathi, Tamil, Telugu, Kannada, and Punjabi translations plus voice-assisted product listing for farmers.
4. **Phase 5 — FPO & Cold-Chain Support**: Multi-farmer FPO collective storefronts, refrigerated batch tracking, and GST e-invoicing for B2B buyers.
