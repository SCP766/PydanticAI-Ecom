from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel


class OrderStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class Product(BaseModel):
    id: str
    name: str
    price: float
    stock: int
    category: str
    description: str


class Order(BaseModel):
    id: str
    customer_id: str
    products: list[dict[str, str | float | int]]
    total: float
    status: OrderStatus
    created_at: datetime
    estimated_delivery: Optional[datetime] = None


class Customer(BaseModel):
    id: str
    name: str
    email: str
    tier: str
    total_orders: int
    total_spent: float
