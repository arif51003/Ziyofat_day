from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.dependencies import cashier_user, db_dep
from app.models import Order, OrderItem, Payment
from app.schemas.cashier import (
    CashierOrderItemResponse,
    CashierOrderSummaryResponse,
    CashierUnpaidOrderResponse,
    CreatePaymentRequest,
    PaymentResponse,
    CloseOrderResponse,
)

router = APIRouter(prefix="/cashier", tags=["Cashier"])


def _billable_total(order: Order) -> int:
    """Faqat oshxonaga yuborilgan itemlar hisobga olinadi. "new" itemlarni
    ofitsiant hali o'zgartirishi/o'chirishi mumkin - ular uchun pul olinsa,
    o'chirilgach buyurtma ortiqcha to'langan holda qotib qolardi."""
    return sum(item.qty * item.unit_price for item in order.items if item.status != "new")

@router.get("/orders/unpaid", response_model=list[CashierUnpaidOrderResponse])
def get_unpaid_orders(user: cashier_user, db: db_dep):

    stmt = (
        select(Order)
        .where(Order.restaurant_id == user.restaurant_id, Order.status == "submitted")
        .options(
            selectinload(Order.table),
            selectinload(Order.items),
            selectinload(Order.payments),
        )
        .order_by(Order.submitted_at.asc(), Order.id.asc())
    )
    orders = db.scalars(stmt).all()

    result: list[CashierUnpaidOrderResponse] = []

    for order in orders:
        total_amount = _billable_total(order)
        paid_amount = sum(payment.amount for payment in order.payments)
        remaining_amount = total_amount - paid_amount

        result.append(
            CashierUnpaidOrderResponse(
                id=order.id,
                table_id=order.table_id,
                table_no=order.table.table_no if order.table else None,
                waiter_id=order.waiter_id,
                status=order.status,
                submitted_at=order.submitted_at,
                total_amount=total_amount,
                paid_amount=paid_amount,
                remaining_amount=remaining_amount,
            )
        )

    return result


@router.get("/orders/paid", response_model=list[CashierUnpaidOrderResponse])
def get_paid_orders(user: cashier_user, db: db_dep):

    stmt = (
        select(Order)
        .where(Order.restaurant_id == user.restaurant_id, Order.status == "closed")
        .options(
            selectinload(Order.table),
            selectinload(Order.items),
            selectinload(Order.payments),
        )
        .order_by(Order.closed_at.desc(), Order.id.desc())
        .limit(50)
    )
    orders = db.scalars(stmt).all()

    result: list[CashierUnpaidOrderResponse] = []

    for order in orders:
        total_amount = _billable_total(order)
        paid_amount = sum(payment.amount for payment in order.payments)
        remaining_amount = total_amount - paid_amount

        result.append(
            CashierUnpaidOrderResponse(
                id=order.id,
                table_id=order.table_id,
                table_no=order.table.table_no if order.table else None,
                waiter_id=order.waiter_id,
                status=order.status,
                submitted_at=order.submitted_at,
                total_amount=total_amount,
                paid_amount=paid_amount,
                remaining_amount=remaining_amount,
            )
        )

    return result


@router.get("/orders/{order_id}/summary", response_model=CashierOrderSummaryResponse)
def get_order_summary(order_id: int, user: cashier_user, db: db_dep):

    stmt = (
        select(Order)
        .where(Order.id == order_id, Order.restaurant_id == user.restaurant_id)
        .options(
            selectinload(Order.table),
            selectinload(Order.items).selectinload(OrderItem.menu_item),
            selectinload(Order.items).selectinload(OrderItem.variant),
            selectinload(Order.payments),
        )
    )
    order = db.scalar(stmt)

    if not order:
        raise HTTPException(status_code=404, detail="Order topilmadi")

    items: list[CashierOrderItemResponse] = []

    for item in order.items:
        subtotal = item.qty * item.unit_price

        items.append(
            CashierOrderItemResponse(
                id=item.id,
                menu_item_id=item.menu_item_id,
                menu_item_name=item.menu_item.name if item.menu_item else None,
                variant_id=item.variant_id,
                variant_name=item.variant.name if item.variant else None,
                qty=item.qty,
                unit_price=item.unit_price,
                subtotal=subtotal,
                status=item.status,
                note=item.note,
            )
        )

    total_amount = _billable_total(order)
    paid_amount = sum(payment.amount for payment in order.payments)
    remaining_amount = total_amount - paid_amount

    return CashierOrderSummaryResponse(
        id=order.id,
        table_id=order.table_id,
        table_no=order.table.table_no if order.table else None,
        waiter_id=order.waiter_id,
        status=order.status,
        opened_at=order.opened_at,
        submitted_at=order.submitted_at,
        closed_at=order.closed_at,
        items=items,
        total_amount=total_amount,
        paid_amount=paid_amount,
        remaining_amount=remaining_amount,
    )
    
    
@router.post("/orders/{order_id}/pay", response_model=PaymentResponse, status_code=201)
def create_payment(order_id: int, data: CreatePaymentRequest, user: cashier_user, db: db_dep):

    if data.method not in ["cash", "card", "mixed"]:
        raise HTTPException(status_code=400, detail="Noto'g'ri payment method")

    if data.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount 0 dan katta bo'lishi kerak")

    stmt = (
        select(Order)
        .where(Order.id == order_id, Order.restaurant_id == user.restaurant_id)
        .options(
            selectinload(Order.items),
            selectinload(Order.payments),
        )
        # Bloklaymiz: ikki kassir bir vaqtda to'lov kiritib, ortiqcha to'lay olmaydi
        .with_for_update(of=Order)
    )
    order = db.scalar(stmt)

    if not order:
        raise HTTPException(status_code=404, detail="Order topilmadi")

    if order.status != "submitted":
        raise HTTPException(
            status_code=400,
            detail="Faqat submitted orderga payment qilish mumkin",
        )

    total_amount = _billable_total(order)
    paid_amount = sum(payment.amount for payment in order.payments)
    remaining_amount = total_amount - paid_amount

    if remaining_amount <= 0:
        raise HTTPException(status_code=400, detail="Bu order allaqachon to'langan")

    if data.amount > remaining_amount:
        raise HTTPException(
            status_code=400,
            detail=f"Ortiqcha to'lov. Qolgan summa: {remaining_amount}",
        )

    payment = Payment(
        restaurant_id=user.restaurant_id,
        order_id=order.id,
        cashier_id=user.id,
        method=data.method,
        amount=data.amount,
        paid_at=datetime.now(),
        receipt_no=f"RCPT-{uuid4().hex[:12].upper()}",
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    return PaymentResponse.model_validate(payment)


@router.post("/orders/{order_id}/close", response_model=CloseOrderResponse)
def close_order(order_id: int, user: cashier_user, db: db_dep):

    stmt = (
        select(Order)
        .where(Order.id == order_id, Order.restaurant_id == user.restaurant_id)
        .options(
            selectinload(Order.items),
            selectinload(Order.payments),
            selectinload(Order.table),
        )
        .with_for_update(of=Order)
    )
    order = db.scalar(stmt)

    if not order:
        raise HTTPException(status_code=404, detail="Order topilmadi")

    if order.status != "submitted":
        raise HTTPException(
            status_code=400,
            detail="Faqat submitted orderni close qilish mumkin",
        )

    if any(item.status == "new" for item in order.items):
        raise HTTPException(
            status_code=400,
            detail="Buyurtmada oshxonaga yuborilmagan itemlar bor. Avval ofitsiant ularni yuborsin yoki o'chirsin",
        )

    total_amount = _billable_total(order)
    paid_amount = sum(payment.amount for payment in order.payments)
    remaining_amount = total_amount - paid_amount

    if remaining_amount != 0:
        raise HTTPException(
            status_code=400,
            detail=f"Orderni yopib bo'lmaydi. Qolgan summa: {remaining_amount}",
        )

    order.status = "closed"
    order.closed_at = datetime.now()

    if order.table:
        order.table.status = "free"

    db.commit()
    db.refresh(order)

    return CloseOrderResponse(
        order_id=order.id,
        status=order.status,
        closed_at=order.closed_at
    )