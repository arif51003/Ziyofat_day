from typing import Any

from fastapi import HTTPException
from sqlalchemy import inspect as sa_inspect
from starlette.datastructures import UploadFile
from starlette.requests import Request
from starlette_admin.contrib.sqla import ModelView
from starlette_admin.exceptions import FormValidationError
from starlette_admin.fields import EnumField, FileField

from app.media import save_image
from app.utils import hash_password


def looks_hashed(p: str):
    return p.startswith("$argon2")


class TenantScopedView(ModelView):
    """Base for every ModelView whose model carries a restaurant_id.

    Restricts list/count/detail (and therefore edit/delete, which look the
    row up via get_details_query) to the logged-in admin's own restaurant,
    and auto-assigns restaurant_id on create. Platform-owner accounts
    (is_platform_owner=True, not tied to a restaurant) bypass the filter
    and see everything. restaurant_id itself is never a form field, so a
    restaurant admin can't reassign a row to another tenant.
    """

    exclude_fields_from_create = ["restaurant_id"]
    exclude_fields_from_edit = ["restaurant_id"]

    def _scope(self, stmt, request: Request):
        user = getattr(request.state, "user", None)
        if user is None:
            # Shouldn't happen (auth middleware runs first) - fail closed.
            return stmt.where(self.model.restaurant_id == -1)
        if user.is_platform_owner:
            return stmt
        return stmt.where(self.model.restaurant_id == user.restaurant_id)

    def get_list_query(self, request: Request):
        return self._scope(super().get_list_query(request), request)

    def get_count_query(self, request: Request):
        return self._scope(super().get_count_query(request), request)

    def get_details_query(self, request: Request):
        return self._scope(super().get_details_query(request), request)

    async def before_create(self, request: Request, data: dict[str, Any], obj: Any) -> None:
        user = getattr(request.state, "user", None)
        if user is not None and not user.is_platform_owner:
            obj.restaurant_id = user.restaurant_id


class UserAdminView(TenantScopedView):
    fields = [
        "id",
        "username",
        "first_name",
        "last_name",
        "password_hash",
        EnumField(
            "role",
            choices=[
                ("waiter", "Ofitsiant"),
                ("kitchen", "Oshxona"),
                ("cashier", "Kassir"),
                ("admin", "Admin"),
            ],
        ),
        FileField("img_file", label="Avatar"),
        "created_at",
        "updated_at",
        "is_active",
        "is_admin",
        "is_deleted",
        "last_login_at",
    ]
    exclude_fields_from_list = [
        "id",
        "username",
        "password_hash",
        "created_at",
        "is_deleted",
        "updated_at",
    ]
    exclude_fields_from_create = [
        "id",
        "avatar_id",
        "is_deleted",
        "created_at",
        "updated_at",
        "last_login_at",
    ]
    exclude_fields_from_edit = ["id", "avatar_id", "created_at", "updated_at", "last_login_at"]

    async def before_create(self, request: Request, data: dict[str, Any], obj: Any) -> None:
        pwd = data.get("password_hash")
        if not pwd:
            raise FormValidationError({"password_hash": "Parol kiritilishi shart"})
        if not looks_hashed(pwd):
            obj.password_hash = hash_password(pwd)

        await _attach_image(request, data, obj, "avatar_id")

        data.pop("img_file", None)
        await super().before_create(request, data, obj)

    async def before_edit(self, request: Request, data: dict[str, Any], obj: Any) -> None:
        pwd = data.get("password_hash")
        if not pwd:
            # Bo'sh qoldirilsa eski parol saqlanadi (forma uni "" bilan almashtirib qo'ygan)
            old = sa_inspect(obj).attrs.password_hash.history.deleted
            if old:
                obj.password_hash = old[0]
        elif not looks_hashed(pwd):
            obj.password_hash = hash_password(pwd)
            # Yangi parol - xodimning barcha qurilmalardagi sessiyalari darhol bekor bo'ladi
            obj.token_version = (obj.token_version or 0) + 1

        await _attach_image(request, data, obj, "avatar_id")

        data.pop("img_file", None)


def extract_upload(v) -> UploadFile | None:
    if v is None:
        return None
    if isinstance(v, UploadFile):
        return v
    if isinstance(v, tuple):
        for item in v:
            if isinstance(item, UploadFile):
                return item
    return None


async def _attach_image(request: Request, data: dict[str, Any], obj: Any, attr: str) -> None:
    """Save the uploaded "img_file" (if any) and point obj.<attr> at it."""
    up = extract_upload(data.get("img_file"))
    if up and up.filename:
        try:
            media = save_image(request.state.session, up.filename, await up.read())
        except HTTPException as e:
            raise FormValidationError({"img_file": e.detail}) from e
        setattr(obj, attr, media.id)


class MenuCategoryView(TenantScopedView):
    fields = ["id", "name", "sort_order", "created_at", "updated_at"]
    exclude_fields_from_create = ["id", "created_at", "updated_at"]
    exclude_fields_from_edit = ["id", "created_at", "updated_at"]
    exclude_fields_from_detail = ["id", "sort_order", "created_at", "updated_at"]


class MenuItemView(TenantScopedView):
    fields = [
        "id",
        "name",
        "category",  # <-- shu dropdown chiqadi
        FileField("img_file", label="Image file"),
        "station",
        "base_price",
        "description",
        "is_active",
        "created_at",
        "updated_at",
    ]

    exclude_fields_from_create = ["id", "updated_at", "created_at"]
    exclude_fields_from_edit = ["id", "updated_at", "created_at"]
    exclude_fields_from_detail = [
        "id",
        "station",
        "base_price",
        "description",
        "is_active",
        "created_at",
        "updated_at",
    ]

    async def before_create(self, request: Request, data: dict[str, Any], obj: Any) -> None:
        # category -> category_id
        cat = data.get("category")
        if cat is not None:
            obj.category_id = cat.id if hasattr(cat, "id") else int(cat)

        # file upload
        await _attach_image(request, data, obj, "img_id")

        data.pop("img_file", None)
        await super().before_create(request, data, obj)

    async def before_edit(self, request: Request, data: dict[str, Any], obj: Any) -> None:
        # category -> category_id (agar editda category o'zgartirilsa)
        if "category" in data:
            cat = data.get("category")
            if cat is not None:
                obj.category_id = cat.id if hasattr(cat, "id") else int(cat)

        # file upload (agar yangi rasm yuklansa)
        await _attach_image(request, data, obj, "img_id")

        data.pop("img_file", None)


class TableViews(TenantScopedView):
    fields = [
        "id",
        "table_no",
        "capacity",
        EnumField(
            "status",
            choices=[
                ("free", "Free"),
                ("occupied", "Occupied"),
                ("reserved", "Reserved"),
            ],
        ),
        "created_at",
        "updated_at",
    ]
    exclude_fields_from_create = ["updated_at", "created_at", "id", "status"]
    exclude_fields_from_edit = ["updated_at", "created_at", "id"]
    exclude_fields_from_list = ["updated_at", "created_at", "id"]


class PaymentView(TenantScopedView):
    fields = [
        "id",
        "order",
        "cashier_id",
        "method",
        "paid_at",
        "receipt_no",
        "created_at",
        "updated_at",
    ]
    exclude_fields_from_list = [
        "id",
        "updated_at",
    ]


class OrdersView(TenantScopedView):
    pass


class OrderItemView(TenantScopedView):
    pass


class MenuVariantView(TenantScopedView):
    pass


class AuditLogView(TenantScopedView):
    """Kirishlar va muhim amallar jurnali - faqat o'qish uchun (o'zgartirib bo'lmaydi)."""

    fields = ["created_at", "user_id", "action", "entity", "entity_id", "meta"]

    def can_create(self, request: Request) -> bool:
        return False

    def can_edit(self, request: Request) -> bool:
        return False

    def can_delete(self, request: Request) -> bool:
        return False


class IngredientsView(TenantScopedView):
    pass


class MenuIngredientsView(TenantScopedView):
    pass


class IngredientStockView(TenantScopedView):
    pass


class StockMovementsView(TenantScopedView):
    pass


class DeviceView(TenantScopedView):
    """Faollashtirilgan qurilmalar. Yangi qurilma faqat qurilmaning o'zida
    "Qurilmani faollashtirish" orqali qo'shiladi; bu yerda nomini o'zgartirish,
    faolsizlantirish (yo'qolgan/o'g'irlangan qurilma) yoki o'chirish mumkin."""

    fields = ["id", "name", "is_active", "last_used_at", "created_at"]
    exclude_fields_from_edit = ["id", "last_used_at", "created_at"]
    exclude_fields_from_list = ["id"]

    def can_create(self, request: Request) -> bool:
        return False


class RestaurantView(ModelView):
    """Not tenant-scoped - only the platform owner can see or manage this."""

    fields = [
        "id",
        "name",
        "code",
        "phone",
        EnumField(
            "subscription_status",
            choices=[
                ("trial", "Trial"),
                ("active", "Active"),
                ("expired", "Expired"),
                ("suspended", "Suspended"),
            ],
        ),
        "trial_ends_at",
        "subscription_ends_at",
        "is_active",
        "created_at",
        "updated_at",
    ]
    exclude_fields_from_create = ["id", "created_at", "updated_at"]
    exclude_fields_from_edit = ["id", "created_at", "updated_at"]

    def is_accessible(self, request: Request) -> bool:
        user = getattr(request.state, "user", None)
        return bool(user and user.is_platform_owner)
