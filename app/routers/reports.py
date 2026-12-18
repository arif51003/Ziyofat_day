from collections import defaultdict
from datetime import date, datetime, timedelta

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.dependencies import admin_user, db_dep, owner_user
from app.models import Device, Ingredient, MenuIngredient, Order, User
from app.roles import OWNER, STAFF_ROLES
from app.schemas.reports import RevenueBucket, RevenueReportResponse

router = APIRouter(prefix="/reports", tags=["Reports"])


def _bucket_key(when: datetime, period: str) -> str:
    return when.strftime("%Y-%m") if period == "monthly" else when.strftime("%Y-%m-%d")


@router.get("/revenue", response_model=RevenueReportResponse)
def get_revenue_report(
    admin: owner_user,  # foyda/tannarx - faqat restoran egasi
    db: db_dep,
    period: str = "daily",
    days: int = 30,
):
    if period not in ("daily", "monthly"):
        raise HTTPException(status_code=400, detail="period 'daily' yoki 'monthly' bo'lishi kerak")

    if days <= 0 or days > 366:
        raise HTTPException(status_code=400, detail="days 1 dan 366 gacha bo'lishi kerak")

    to_date = date.today()
    from_date = to_date - timedelta(days=days - 1)
    range_start = datetime.combine(from_date, datetime.min.time())
    range_end = datetime.combine(to_date, datetime.max.time())

    stmt = (
        select(Order)
        .where(
            Order.restaurant_id == admin.restaurant_id,
            Order.status == "closed",
            Order.closed_at >= range_start,
            Order.closed_at <= range_end,
        )
        .options(
            selectinload(Order.items),
            selectinload(Order.payments),
        )
        .order_by(Order.closed_at.asc())
    )
    orders = db.scalars(stmt).all()

    # Tannarx savdo paytida order_item.unit_cost ga muzlatilgan. U bo'sh bo'lgan
    # (hech qachon submit qilinmagan, masalan qo'lda kiritilgan) itemlar uchungina
    # joriy ingredient narxidan hisoblaymiz.
    legacy_menu_item_ids = {
        item.menu_item_id for order in orders for item in order.items if item.unit_cost is None
    }

    recipes_by_menu_item: dict[int, list[MenuIngredient]] = defaultdict(list)
    cost_by_ingredient: dict[int, int] = {}
    if legacy_menu_item_ids:
        recipes = db.scalars(
            select(MenuIngredient).where(MenuIngredient.menu_item_id.in_(legacy_menu_item_ids))
        ).all()
        for recipe in recipes:
            recipes_by_menu_item[recipe.menu_item_id].append(recipe)

        ingredient_ids = {r.ingredient_id for r in recipes}
        if ingredient_ids:
            ingredients = db.scalars(
                select(Ingredient).where(Ingredient.id.in_(ingredient_ids))
            ).all()
            cost_by_ingredient = {ing.id: ing.cost_price for ing in ingredients}

    def item_cost(item) -> int:
        if item.unit_cost is not None:
            return item.unit_cost * item.qty
        return round(
            sum(
                recipe.qty_required * (cost_by_ingredient.get(recipe.ingredient_id) or 0)
                for recipe in recipes_by_menu_item.get(item.menu_item_id, [])
            )
            * item.qty
        )

    buckets: dict[str, dict[str, int]] = {}

    for order in orders:
        key = _bucket_key(order.closed_at, period)
        bucket = buckets.setdefault(key, {"orders_count": 0, "revenue": 0, "cost": 0})

        bucket["orders_count"] += 1
        bucket["revenue"] += sum(item.qty * item.unit_price for item in order.items)
        bucket["cost"] += sum(item_cost(item) for item in order.items)

    bucket_list = [
        RevenueBucket(
            period=key,
            orders_count=data["orders_count"],
            revenue=data["revenue"],
            cost=data["cost"],
            profit=data["revenue"] - data["cost"],
        )
        for key, data in sorted(buckets.items())
    ]

    return RevenueReportResponse(
        period_type=period,
        from_date=from_date.isoformat(),
        to_date=to_date.isoformat(),
        buckets=bucket_list,
        total_orders=sum(b.orders_count for b in bucket_list),
        total_revenue=sum(b.revenue for b in bucket_list),
        total_cost=sum(b.cost for b in bucket_list),
        total_profit=sum(b.profit for b in bucket_list),
    )


@router.get("/staff-activity")
def get_staff_activity(admin: admin_user, db: db_dep, days: int = 30):
    """Xodimlar va ularning oxirgi kirishi. `days` kundan beri kirmagan faol
    xodimlar `stale=True` bilan belgilanadi - ishdan ketgan bo'lsa admin ularni
    /admin panelda faol emas qilishi kerak."""
    if days <= 0 or days > 366:
        raise HTTPException(status_code=400, detail="days 1 dan 366 gacha bo'lishi kerak")

    threshold = datetime.now() - timedelta(days=days)
    stmt = select(User).where(
        User.restaurant_id == admin.restaurant_id,
        User.is_deleted.is_(False),
        User.id != admin.id,
    )
    if admin.role != OWNER:
        # Admin (menejer) faqat o'zidan pastdagi xodimlarni ko'radi
        stmt = stmt.where(User.role.in_(STAFF_ROLES))
    users = db.scalars(stmt.order_by(User.last_login_at.asc().nulls_first(), User.username)).all()

    devices = db.scalars(
        select(Device).where(Device.restaurant_id == admin.restaurant_id).order_by(Device.id)
    ).all()

    return {
        "days": days,
        "staff": [
            {
                "id": u.id,
                "username": u.username,
                "full_name": " ".join(x for x in (u.first_name, u.last_name) if x) or None,
                "role": u.role,
                "is_active": u.is_active,
                "last_login_at": u.last_login_at,
                "stale": u.is_active and (u.last_login_at is None or u.last_login_at < threshold),
            }
            for u in users
        ],
        "devices": [
            {
                "id": d.id,
                "name": d.name,
                "is_active": d.is_active,
                "created_at": d.created_at,
                "last_used_at": d.last_used_at,
            }
            for d in devices
        ],
    }
