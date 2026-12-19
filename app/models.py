from datetime import datetime

from fastapi import Request
from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class BaseModel(Base):
    __abstract__ = True

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), onupdate=func.now()
    )


class Restaurant(BaseModel):
    __tablename__ = "restaurants"

    name: Mapped[str] = mapped_column(String(100))
    code: Mapped[str] = mapped_column(String(30), unique=True)  # login uchun restoran kodi
    phone: Mapped[str] = mapped_column(String(20), nullable=True)

    # trial | active | expired | suspended
    subscription_status: Mapped[str] = mapped_column(String(20), default="trial")
    trial_ends_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    subscription_ends_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    users: Mapped[list["User"]] = relationship("User", back_populates="restaurant")

    def __repr__(self):
        return self.name

    def __admin_repr__(self, request: Request):
        return self.name


class User(BaseModel):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("restaurant_id", "username", name="uq_user_restaurant_username"),
        # Har restoranda bitta (o'chirilmagan) restoran egasi
        Index(
            "uq_restaurant_owner",
            "restaurant_id",
            unique=True,
            postgresql_where=text("role = 'owner' AND is_deleted = false"),
        ),
        # Platforma egalari (restaurant_id NULL) orasida login yagona. UNIQUE
        # (restaurant_id, username) NULL'larni teng deb hisoblamaydi, shuning uchun alohida.
        Index(
            "uq_platform_owner_username",
            "username",
            unique=True,
            postgresql_where=text("restaurant_id IS NULL"),
        ),
    )

    # NULL faqat platforma egasi (is_platform_owner) uchun - u hech qaysi restoranga tegishli emas
    restaurant_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("restaurants.id"), nullable=True
    )
    username: Mapped[str] = mapped_column(String(50))
    password_hash: Mapped[str] = mapped_column(String(255))
    first_name: Mapped[str] = mapped_column(String(50), nullable=True)
    last_name: Mapped[str] = mapped_column(String(50), nullable=True)
    role: Mapped[str] = mapped_column(String(20))
    avatar_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("media.id", ondelete="SET NULL"), nullable=True
    )

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    is_platform_owner: Mapped[bool] = mapped_column(Boolean, default=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)

    # Parol o'zgarganda oshiriladi: JWT ichidagi "ver" bunga teng bo'lmasa token yaroqsiz
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_login_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    restaurant: Mapped["Restaurant"] = relationship("Restaurant", back_populates="users")
    orders: Mapped[list["Order"]] = relationship("Order", back_populates="waiter")
    avatar: Mapped["Media"] = relationship("Media", foreign_keys=[avatar_id])
    stock_movements: Mapped[list["StockMovements"]] = relationship(
        "StockMovements", back_populates="user"
    )

    def __admin_repr__(self, request: Request):
        return self.username

    def __repr__(self):
        return self.username


class Device(BaseModel):
    """Restoran admini bir marta faollashtirgan qurilma (planshet, kassa kompyuteri).
    Xodimlar (waiter/kitchen/cashier) faqat shunday qurilmadan kira oladi va
    restoran qurilmadan aniqlanadi - xodim restoran kodini yozmaydi."""

    __tablename__ = "devices"

    restaurant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("restaurants.id"))
    name: Mapped[str] = mapped_column(String(50))
    # Qurilma tokenining SHA-256 xeshi; tokenning o'zi faqat qurilmada saqlanadi
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    activated_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=True)
    last_used_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    restaurant: Mapped["Restaurant"] = relationship("Restaurant")

    def __admin_repr__(self, request: Request):
        return self.name

    def __repr__(self):
        return self.name


class DiningTable(BaseModel):
    __tablename__ = "dining_table"
    __table_args__ = (UniqueConstraint("restaurant_id", "table_no", name="uq_table_restaurant_no"),)

    restaurant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("restaurants.id"))
    table_no: Mapped[str] = mapped_column(String(3))
    capacity: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10), nullable=True, default="free")

    orders = relationship("Order", back_populates="table")

    def __repr__(self):
        return self.table_no

    def __admin_repr__(self, request: Request):
        return self.table_no


class MenuCategory(BaseModel):
    __tablename__ = "menu_category"

    restaurant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("restaurants.id"))
    name: Mapped[str] = mapped_column(String(50))
    sort_order: Mapped[int] = mapped_column(Integer)

    items = relationship("MenuItem", back_populates="category")

    def __admin_repr__(self, request: Request):
        return self.name


class MenuItem(BaseModel):
    __tablename__ = "menu_item"

    restaurant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("restaurants.id"))
    category_id: Mapped[int] = mapped_column(ForeignKey("menu_category.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(50))
    img_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("media.id", ondelete="SET NULL"), nullable=True
    )
    description: Mapped[str] = mapped_column(String(100))
    base_price: Mapped[int] = mapped_column(BigInteger)
    station: Mapped[str] = mapped_column(String(50))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    category = relationship("MenuCategory", back_populates="items")
    variants = relationship("MenuItemVariant", back_populates="menu_item")
    img: Mapped["Media"] = relationship("Media", foreign_keys=[img_id])
    ingredients: Mapped[list["MenuIngredient"]] = relationship(
        "MenuIngredient", back_populates="menu_item"
    )
    order_item = relationship("OrderItem", back_populates="menu_item")

    def __admin_repr__(self, request: Request):
        return self.name

    def __repr__(self):
        return self.name


class MenuItemVariant(BaseModel):
    __tablename__ = "menu_item_variant"

    restaurant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("restaurants.id"))
    menu_item_id: Mapped[int] = mapped_column(ForeignKey("menu_item.id"))
    name: Mapped[str] = mapped_column(String(50))
    price_delta: Mapped[int] = mapped_column(BigInteger)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    menu_item = relationship("MenuItem", back_populates="variants")
    order_item = relationship("OrderItem", back_populates="variant")

    def __admin_repr__(self, request: Request):
        return self.name

    def __repr__(self):
        return self.name


class Order(BaseModel):
    __tablename__ = "orders"

    restaurant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("restaurants.id"))
    table_id: Mapped[int] = mapped_column(ForeignKey("dining_table.id"))
    waiter_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(20))
    opened_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    submitted_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    closed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str] = mapped_column(String, nullable=True)

    table = relationship("DiningTable", back_populates="orders")
    waiter = relationship("User", back_populates="orders")
    items = relationship("OrderItem", back_populates="order")
    payments = relationship("Payment", back_populates="order")

    def __admin_repr__(self, request: Request):
        return self.id

    def __repr__(self):
        return f"{self.id} {self.table_id}"


class OrderItem(BaseModel):
    __tablename__ = "order_item"

    restaurant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("restaurants.id"))
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))
    menu_item_id: Mapped[int] = mapped_column(ForeignKey("menu_item.id"))
    variant_id: Mapped[int] = mapped_column(ForeignKey("menu_item_variant.id"), nullable=True)
    qty: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[int] = mapped_column(BigInteger)
    # 1 dona uchun tannarx, oshxonaga yuborilgan paytdagi ingredient narxlari bilan
    # muzlatib qo'yiladi - keyin narx o'zgarsa ham o'tgan hisobotlar o'zgarmaydi.
    unit_cost: Mapped[int] = mapped_column(BigInteger, nullable=True)
    status: Mapped[str] = mapped_column(String(20))
    note: Mapped[str] = mapped_column(String, nullable=True)

    sent_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    ready_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    served_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    order = relationship("Order", back_populates="items")
    menu_item = relationship("MenuItem", back_populates="order_item")
    variant = relationship("MenuItemVariant", back_populates="order_item")


class Payment(BaseModel):
    __tablename__ = "payment"

    restaurant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("restaurants.id"))
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))
    cashier_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=True)
    method: Mapped[str] = mapped_column(String(10))
    amount: Mapped[int] = mapped_column(BigInteger)
    paid_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    receipt_no: Mapped[str] = mapped_column(String(50), unique=True)

    order = relationship("Order", back_populates="payments")


class AuditLog(BaseModel):
    __tablename__ = "audit_log"

    restaurant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("restaurants.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    entity: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[int] = mapped_column(BigInteger)
    action: Mapped[str] = mapped_column(String(100))
    meta: Mapped[dict] = mapped_column(JSON)


class Media(Base):
    __tablename__ = "media"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    url: Mapped[str] = mapped_column(String(150))


class TokenBlacklist(Base):
    __tablename__ = "token_blacklist"

    token: Mapped[str] = mapped_column(String(200), primary_key=True)


class Ingredient(BaseModel):
    __tablename__ = "ingredients"

    restaurant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("restaurants.id"))
    name: Mapped[str] = mapped_column(String(50))
    uom: Mapped[str] = mapped_column(String(10))
    min_stock: Mapped[int] = mapped_column(BigInteger)
    cost_price: Mapped[int] = mapped_column(BigInteger, default=0)  # 1 uom birligining tan narxi
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    menu_ingredients: Mapped[list["MenuIngredient"]] = relationship(back_populates="ingredient")

    stock: Mapped["IngredientStock"] = relationship(back_populates="ingredient", uselist=False)

    stock_movements: Mapped[list["StockMovements"]] = relationship(back_populates="ingredient")

    def __repr__(self):
        return self.name


class MenuIngredient(BaseModel):
    __tablename__ = "menu_ingredient"

    restaurant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("restaurants.id"))
    menu_item_id: Mapped[int] = mapped_column(ForeignKey("menu_item.id"))
    ingredient_id: Mapped[int] = mapped_column(ForeignKey("ingredients.id"))
    qty_required: Mapped[float] = mapped_column(Float)

    ingredient: Mapped["Ingredient"] = relationship(back_populates="menu_ingredients")

    menu_item = relationship("MenuItem", back_populates="ingredients")

    def __repr__(self):
        return f"{self.menu_item_id} {self.ingredient_id}"


class IngredientStock(BaseModel):
    __tablename__ = "ingredient_stock"

    restaurant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("restaurants.id"))
    ingredient_id: Mapped[int] = mapped_column(ForeignKey("ingredients.id"), unique=True)
    qty_on_hand: Mapped[float] = mapped_column(Float)

    ingredient: Mapped["Ingredient"] = relationship(back_populates="stock")

    def __repr__(self):
        return f"{self.ingredient_id} {self.qty_on_hand}"


class StockMovements(BaseModel):
    __tablename__ = "stock_movements"

    restaurant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("restaurants.id"))
    ingredient_id: Mapped[int] = mapped_column(ForeignKey("ingredients.id"))
    status: Mapped[str] = mapped_column(String(5))
    qty: Mapped[float] = mapped_column(Float)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))

    ingredient: Mapped["Ingredient"] = relationship(back_populates="stock_movements")

    user: Mapped["User"] = relationship("User", back_populates="stock_movements")

    def __repr__(self):
        return f"{self.created_by} {self.ingredient_id}"
