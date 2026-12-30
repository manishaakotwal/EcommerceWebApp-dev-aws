from fastapi import APIRouter
from app.api.v1.endpoints import auth, cart, orders, products


api_router = APIRouter() # shows main router of endpoints

api_router.include_router(products.router) # register product routes with the main router
api_router.include_router(auth.router)
api_router.include_router(cart.router)
api_router.include_router(orders.router)