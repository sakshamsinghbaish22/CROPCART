import hashlib
import hmac
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from app.core.config import get_settings

settings = get_settings()


@dataclass
class PaymentAttemptResult:
    provider: str
    provider_order_id: str
    provider_payment_id: Optional[str]
    status: str  # paid | failed | pending
    is_simulated: bool
    failure_reason: Optional[str] = None


class PaymentGateway(ABC):
    @abstractmethod
    def process_payment(
        self,
        *,
        amount: Decimal,
        currency: str,
        reference: str,
        simulate_outcome: str = "success",
    ) -> PaymentAttemptResult: ...

    @abstractmethod
    def refund_payment(
        self,
        *,
        provider_payment_id: str,
        amount: Decimal,
        reason: str,
    ) -> tuple[str, str]: ...


class DemoSimulatorGateway(PaymentGateway):
    """Clearly labelled simulated payment provider for development and demonstration."""

    def process_payment(
        self,
        *,
        amount: Decimal,
        currency: str,
        reference: str,
        simulate_outcome: str = "success",
    ) -> PaymentAttemptResult:
        order_ref = f"demo_ord_{uuid.uuid4().hex[:14]}"
        if simulate_outcome == "fail":
            return PaymentAttemptResult(
                provider="demo_simulator",
                provider_order_id=order_ref,
                provider_payment_id=None,
                status="failed",
                is_simulated=True,
                failure_reason="Simulated payment failure triggered by user/test scenario (no real charge attempted).",
            )
        return PaymentAttemptResult(
            provider="demo_simulator",
            provider_order_id=order_ref,
            provider_payment_id=f"demo_pay_{uuid.uuid4().hex[:14]}",
            status="paid",
            is_simulated=True,
        )

    def refund_payment(
        self,
        *,
        provider_payment_id: str,
        amount: Decimal,
        reason: str,
    ) -> tuple[str, str]:
        return f"demo_rfnd_{uuid.uuid4().hex[:12]}", "processed"


class RazorpayGateway(PaymentGateway):
    """Modular Razorpay payment integration interface (requires RAZORPAY_KEY_ID & SECRET)."""

    def __init__(self) -> None:
        if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
            raise RuntimeError("Razorpay credentials are not configured.")

    def process_payment(
        self,
        *,
        amount: Decimal,
        currency: str,
        reference: str,
        simulate_outcome: str = "success",
    ) -> PaymentAttemptResult:
        # In live production mode, create Razorpay order via Razorpay Orders API and return pending checkout intent
        return PaymentAttemptResult(
            provider="razorpay",
            provider_order_id=f"order_rzp_pending_{uuid.uuid4().hex[:10]}",
            provider_payment_id=None,
            status="pending",
            is_simulated=False,
        )

    def refund_payment(
        self,
        *,
        provider_payment_id: str,
        amount: Decimal,
        reason: str,
    ) -> tuple[str, str]:
        raise NotImplementedError("Enable Razorpay REST client for live gateway refunds.")

    @staticmethod
    def verify_webhook_signature(payload_body: bytes, signature: str) -> bool:
        if not settings.RAZORPAY_WEBHOOK_SECRET:
            return False
        expected = hmac.new(
            settings.RAZORPAY_WEBHOOK_SECRET.encode("utf-8"),
            payload_body,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)


def get_payment_gateway() -> PaymentGateway:
    if (
        settings.PAYMENT_PROVIDER == "razorpay"
        and settings.RAZORPAY_KEY_ID
        and settings.RAZORPAY_KEY_SECRET
    ):
        return RazorpayGateway()
    return DemoSimulatorGateway()
