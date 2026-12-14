from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from app.models.user import Farm


@dataclass
class ServiceabilityResult:
    fulfilment_method: str
    serviceable: bool
    delivery_fee: Decimal
    estimated_prep_hours: int
    logistics_provider: str
    message: str


def check_farm_serviceability(
    farm: Farm,
    *,
    buyer_pincode: Optional[str],
    fulfilment_method: str,
    subtotal: Decimal,
) -> ServiceabilityResult:
    if fulfilment_method == "pickup":
        if not farm.pickup_available:
            return ServiceabilityResult(
                fulfilment_method="pickup",
                serviceable=False,
                delivery_fee=Decimal("0.00"),
                estimated_prep_hours=farm.prep_time_hours,
                logistics_provider="buyer_pickup",
                message=f"{farm.farm_name} does not currently support farm pickup.",
            )
        return ServiceabilityResult(
            fulfilment_method="pickup",
            serviceable=True,
            delivery_fee=Decimal("0.00"),
            estimated_prep_hours=farm.prep_time_hours,
            logistics_provider="buyer_pickup",
            message=f"Pickup available at {farm.farm_name}, {farm.village or farm.district} ({farm.pincode}).",
        )

    # Delivery requested
    if not farm.delivery_available:
        return ServiceabilityResult(
            fulfilment_method="delivery",
            serviceable=False,
            delivery_fee=Decimal("0.00"),
            estimated_prep_hours=farm.prep_time_hours,
            logistics_provider="farmer_managed",
            message=f"{farm.farm_name} offers farm pickup only.",
        )

    if subtotal < Decimal(str(farm.min_order_value)):
        return ServiceabilityResult(
            fulfilment_method="delivery",
            serviceable=False,
            delivery_fee=Decimal(str(farm.delivery_fee)),
            estimated_prep_hours=farm.prep_time_hours,
            logistics_provider="farmer_managed",
            message=f"Minimum order value for delivery from {farm.farm_name} is ₹{farm.min_order_value}.",
        )

    serviceable_pins = [str(p).strip() for p in (farm.serviceable_pincodes or []) if str(p).strip()]
    pin = (buyer_pincode or "").strip()

    if serviceable_pins and pin:
        # Match exact PIN or same 3-digit postal region prefix when farm permits regional delivery
        same_prefix = pin[:3] == str(farm.pincode)[:3]
        if pin not in serviceable_pins and not same_prefix:
            return ServiceabilityResult(
                fulfilment_method="delivery",
                serviceable=False,
                delivery_fee=Decimal(str(farm.delivery_fee)),
                estimated_prep_hours=farm.prep_time_hours,
                logistics_provider="farmer_managed",
                message=f"Delivery to PIN {pin} is outside {farm.farm_name}'s serviceable area ({', '.join(serviceable_pins[:5])}). Pickup may still be available.",
            )

    return ServiceabilityResult(
        fulfilment_method="delivery",
        serviceable=True,
        delivery_fee=Decimal(str(farm.delivery_fee)),
        estimated_prep_hours=farm.prep_time_hours,
        logistics_provider="farmer_managed",
        message=f"Farmer-managed delivery available to PIN {pin or farm.pincode} within ~{farm.prep_time_hours}h prep + transit.",
    )
