from __future__ import annotations

from typing import Optional

from app.domain.models import Customer, Order, OrderStatus, Product
from app.infrastructure.database import EcommerceDatabase


class EcommerceRepository:
    """Data-access layer. Returns domain models or None. No business logic here."""

    def __init__(self, db: EcommerceDatabase) -> None:
        self._db = db

    async def get_customer(self, customer_id: str) -> Optional[Customer]:
        return await self._db.get_customer(customer_id)

    async def get_customer_orders(self, customer_id: str) -> list[Order]:
        return await self._db.get_customer_orders(customer_id)

    async def get_order(self, order_id: str) -> Optional[Order]:
        return await self._db.get_order(order_id)

    async def get_product(self, product_id: str) -> Optional[Product]:
        return await self._db.get_product(product_id)

    async def search_products(
        self, query: str, category: Optional[str] = None
    ) -> list[Product]:
        return await self._db.search_products(query, category)

    async def update_order_status(self, order_id: str, new_status: OrderStatus) -> bool:
        return await self._db.update_order_status(order_id, new_status)
