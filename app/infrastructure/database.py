from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from app.domain.models import Customer, Order, OrderStatus, Product


class EcommerceDatabase:
    """In-memory mock data store. Replace with SQLAlchemy session in production."""

    def __init__(self) -> None:
        self.customers: dict[str, Customer] = {
            "cust_123": Customer(
                id="cust_123",
                name="Alice Johnson",
                email="alice@example.com",
                tier="gold",
                total_orders=15,
                total_spent=2450.50,
            ),
            "cust_456": Customer(
                id="cust_456",
                name="Bob Smith",
                email="bob@example.com",
                tier="silver",
                total_orders=8,
                total_spent=890.25,
            ),
        }

        self.products: dict[str, Product] = {
            "prod_001": Product(
                id="prod_001",
                name="Wireless Headphones",
                price=199.99,
                stock=25,
                category="electronics",
                description="High-quality wireless headphones with noise cancellation",
            ),
            "prod_002": Product(
                id="prod_002",
                name="Coffee Maker",
                price=89.99,
                stock=12,
                category="appliances",
                description="Programmable coffee maker with thermal carafe",
            ),
            "prod_003": Product(
                id="prod_003",
                name="Running Shoes",
                price=129.99,
                stock=0,
                category="clothing",
                description="Lightweight running shoes with advanced cushioning",
            ),
        }

        self.orders: dict[str, Order] = {
            "order_789": Order(
                id="order_789",
                customer_id="cust_123",
                products=[
                    {"product_id": "prod_001", "quantity": 1, "price": 199.99},
                    {"product_id": "prod_002", "quantity": 1, "price": 89.99},
                ],
                total=289.98,
                status=OrderStatus.SHIPPED,
                created_at=datetime.now() - timedelta(days=3),
                estimated_delivery=datetime.now() + timedelta(days=2),
            ),
            "order_790": Order(
                id="order_790",
                customer_id="cust_456",
                products=[{"product_id": "prod_003", "quantity": 1, "price": 129.99}],
                total=129.99,
                status=OrderStatus.PROCESSING,
                created_at=datetime.now() - timedelta(days=1),
                estimated_delivery=datetime.now() + timedelta(days=5),
            ),
        }

    async def get_customer(self, customer_id: str) -> Optional[Customer]:
        return self.customers.get(customer_id)

    async def get_customer_orders(self, customer_id: str) -> list[Order]:
        return [o for o in self.orders.values() if o.customer_id == customer_id]

    async def get_order(self, order_id: str) -> Optional[Order]:
        return self.orders.get(order_id)

    async def get_product(self, product_id: str) -> Optional[Product]:
        return self.products.get(product_id)

    async def search_products(
        self, query: str, category: Optional[str] = None
    ) -> list[Product]:
        results: list[Product] = []
        for product in self.products.values():
            match = (
                query.lower() in product.name.lower()
                or query.lower() in product.description.lower()
            )
            if match and (category is None or product.category == category):
                results.append(product)
        return results

    async def update_order_status(self, order_id: str, new_status: OrderStatus) -> bool:
        if order_id in self.orders:
            self.orders[order_id].status = new_status
            return True
        return False
