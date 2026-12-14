from fastapi import APIRouter

from app.api.v1 import (
    admin,
    ai,
    auth,
    buyer,
    cart,
    checkout,
    engagement,
    farmer,
    marketplace,
    orders,
    payments,
    storage,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(storage.router)
api_router.include_router(farmer.router)
api_router.include_router(buyer.router)
api_router.include_router(marketplace.router)
api_router.include_router(cart.router)
api_router.include_router(checkout.router)
api_router.include_router(orders.router)
api_router.include_router(payments.router)
api_router.include_router(ai.router)
api_router.include_router(engagement.router)
api_router.include_router(admin.router)
