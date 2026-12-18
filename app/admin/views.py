from datetime import datetime, timedelta
from typing import Any

from fastapi import HTTPException
from sqlalchemy import inspect as sa_inspect
from sqlalchemy import select
from starlette.datastructures import UploadFile
from starlette.requests import Request
from starlette_admin import RequestAction
from starlette_admin.contrib.sqla import ModelView
from starlette_admin.exceptions import FormValidationError
from starlette_admin.fields import EnumField, FileField, PasswordField, StringField

from app.media import save_image
from app.models import Restaurant, User
from app.roles import (
    OWNER,
    ROLE_LABELS,
    is_management_role,
    manageable_roles,
)
from app.utils import hash_password


def looks_hashed(p: str):
    return p.startswith("$argon2")


class TenantScopedView(ModelView):
    """Base for every ModelView whose model carries a restaurant_id.

    Restricts list/count/detail (and therefore edit/delete, which look the
    row up via get_details_query) to the logged-in admin's own restaurant,
    and auto-assigns restaurant_id on create. restaurant_id itself is never
    a form field, so a restaurant admin can't reassign a row to another tenant.

    Restoranning ichki ma'lumotlari (buyurtma, to'lov, menyu, ombor, xodimlar,
    qurilmalar, jurnal) faqat o'sha restoran admini uchun: platforma egasi bu
    bo'limlarni umuman ko'rmaydi (is_accessible=False). U faqat restoranlar,
    obuna va restoran admin hisoblarini boshqaradi.
    """

    def is_accessible(self, request: Request) -> bool:
        user = getattr(request.state, "user", None)
        return bool(user and not user.is_platform_owner)

    exclude_fields_from_create = ["restaurant_id"]
    exclude_fields_from_edit = ["restaurant_id"]

    def _scope(self, stmt, request: Request):
        user = getattr(request.state, "user", None)
        if user is None:
            # Shouldn't happen (auth middleware runs first) - fail closed.
            return stmt.where(self.model.restaurant_id == -1)
        if user.is_platform_owner:
            return self._owner_scope(stmt)
        return stmt.where(self.model.restaurant_id == user.restaurant_id)

    def _owner_scope(self, stmt):
        # Odatiy holda platforma egasi hech narsa ko'rmaydi (is_accessible ham yopiq)
        return stmt.where(self.model.restaurant_id == -1)

    def get_list_query(self, request: Request):
        return self._scope(super().get_list_query(request), request)

    def get_count_query(self, request: Request):
        return self._scope(super().get_count_query(request), request)

    def get_details_query(self, request: Request):
        return self._scope(super().get_details_query(request), request)

    def can_create(self, request: Request) -> bool:
        user = getattr(request.state, "user", None)
        return bool(user and not user.is_platform_owner)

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
        EnumField("role", choices=list(ROLE_LABELS.items())),
        FileField("img_file", label="Avatar"),
        "created_at",
        "updated_at",
        "restaurant",  # faqat platforma egasiga ko'rinadi (get_fields_list)
        "is_active",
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

    def is_accessible(self, request: Request) -> bool:
        return getattr(request.state, "user", None) is not None

    def can_create(self, request: Request) -> bool:
        return getattr(request.state, "user", None) is not None

    def _scope(self, stmt, request: Request):
        """Har kim faqat o'zidan PASTDAGI rollarni ko'radi (va shuning uchun
        tahrirlaydi/o'chiradi): platforma egasi - restoran egalarini, restoran
        egasi - adminlar va xodimlarni, admin - faqat xodimlarni. O'zini ham
        ko'rmaydi (o'z rolini oshirish yoki o'zini bloklashning oldi olinadi);
        o'z parolini SPA'dagi "Parol" tugmasi bilan almashtiradi."""
        user = getattr(request.state, "user", None)
        stmt = stmt.where(User.is_platform_owner.is_(False))
        if user is None:
            return stmt.where(User.id == -1)
        stmt = stmt.where(User.role.in_(manageable_roles(user)), User.id != user.id)
        if not user.is_platform_owner:
            stmt = stmt.where(User.restaurant_id == user.restaurant_id)
        return stmt

    def get_fields_list(self, request: Request, action: RequestAction = RequestAction.LIST):
        fields = list(super().get_fields_list(request, action))
        user = getattr(request.state, "user", None)
        if not (user and user.is_platform_owner):
            # Restoran ichida restoran tanlanmaydi - hamma narsa o'z restoraniga yoziladi
            fields = [f for f in fields if f.name != "restaurant"]
        if action in (RequestAction.CREATE, RequestAction.EDIT):
            # Rol tanlovida faqat o'zidan pastdagi rollar
            allowed = manageable_roles(user)
            fields = [
                EnumField(
                    "role",
                    label="Rol",
                    choices=[(r, ROLE_LABELS[r]) for r in allowed],
                    required=True,
                )
                if f.name == "role"
                else f
                for f in fields
            ]
        return fields

    async def validate(self, request: Request, data: dict[str, Any]) -> None:
        errors: dict[str, str] = {}
        user = getattr(request.state, "user", None)
        is_create = request.state.action == RequestAction.CREATE

        username = (data.get("username") or "").strip()
        if not username:
            errors["username"] = "Login kiritilishi shart"
        pwd = data.get("password_hash") or ""
        if is_create and not pwd:
            errors["password_hash"] = "Parol kiritilishi shart"
        elif pwd and not looks_hashed(pwd) and len(pwd) < 6:
            errors["password_hash"] = "Parol kamida 6 ta belgidan iborat bo'lishi kerak"
        if not data.get("role"):
            errors["role"] = "Rol tanlanishi shart"

        role = data.get("role")
        if role and role not in manageable_roles(user):
            errors["role"] = "Bu rolni berishga huquqingiz yo'q"

        if user and user.is_platform_owner and data.get("restaurant") is None:
            # Restoransiz foydalanuvchi platforma darajasidagi hisob bo'lib qolardi
            errors["restaurant"] = "Restoran tanlanishi shart"

        if not errors:
            restaurant_id = data["restaurant"].id if user.is_platform_owner else user.restaurant_id
            stmt = select(User.id).where(
                User.restaurant_id == restaurant_id, User.username == username
            )
            if not is_create:
                stmt = stmt.where(User.id != int(request.path_params.get("pk")))
            if request.state.session.scalar(stmt) is not None:
                errors["username"] = "Bu restoranda shunday login bor"

            if role == OWNER:
                stmt = select(User.id).where(
                    User.restaurant_id == restaurant_id,
                    User.role == OWNER,
                    User.is_deleted.is_(False),
                )
                if not is_create:
                    stmt = stmt.where(User.id != int(request.path_params.get("pk")))
                if request.state.session.scalar(stmt) is not None:
                    errors["restaurant"] = (
                        "Bu restoranning egasi bor. Avval eski egani o'chirilgan deb belgilang"
                    )

        if errors:
            raise FormValidationError(errors)
        await super().validate(request, data)

    @staticmethod
    def _sync_admin_flag(obj: Any) -> None:
        # Huquq rolga bog'liq: faqat owner/admin rollari boshqaruvchi. Aks holda masalan
        # ofitsiant roli + admin belgisi qurilmasiz kirish huquqini berib qo'yardi.
        obj.is_admin = is_management_role(obj.role)
        obj.is_platform_owner = False
        if obj.username:
            obj.username = obj.username.strip()

    async def before_create(self, request: Request, data: dict[str, Any], obj: Any) -> None:
        pwd = data.get("password_hash")
        if not looks_hashed(pwd):
            obj.password_hash = hash_password(pwd)
        self._sync_admin_flag(obj)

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

        old_role = sa_inspect(obj).attrs.role.history.deleted
        old_admin = obj.is_admin
        self._sync_admin_flag(obj)
        if (old_role and old_role[0] != obj.role) or old_admin != obj.is_admin:
            # Rol/huquq o'zgardi - eski token bilan eski huquqlarda qolmasin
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
    """Kirishlar va muhim amallar jurnali - faqat o'qish uchun (o'zgartirib bo'lmaydi).
    Faqat restoran egasi ko'radi: unda adminlarning ham kirishlari bor."""

    def is_accessible(self, request: Request) -> bool:
        user = getattr(request.state, "user", None)
        return bool(user and not user.is_platform_owner and user.role == OWNER)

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
        # Faqat yaratishda: restoran egasining hisobi
        StringField("admin_username", label="Restoran egasi: login", required=True),
        PasswordField(
            "admin_password", label="Restoran egasi: parol (kamida 6 belgi)", required=True
        ),
        StringField("admin_first_name", label="Restoran egasi: ismi"),
    ]
    _admin_fields = ["admin_username", "admin_password", "admin_first_name"]
    exclude_fields_from_create = ["id", "created_at", "updated_at"]
    exclude_fields_from_edit = ["id", "created_at", "updated_at", *_admin_fields]
    exclude_fields_from_list = ["id", "updated_at", *_admin_fields]
    exclude_fields_from_detail = _admin_fields

    def is_accessible(self, request: Request) -> bool:
        user = getattr(request.state, "user", None)
        return bool(user and user.is_platform_owner)

    async def validate(self, request: Request, data: dict[str, Any]) -> None:
        errors: dict[str, str] = {}
        is_create = request.state.action == RequestAction.CREATE

        if not (data.get("name") or "").strip():
            errors["name"] = "Restoran nomi kiritilishi shart"

        code = (data.get("code") or "").strip().lower()
        bare = code.replace("-", "")
        if not code or len(code) > 30 or not bare.isascii() or not bare.isalnum():
            errors["code"] = "Kod faqat lotin harfi, raqam va '-' dan iborat (30 belgigacha)"
        else:
            data["code"] = code
            stmt = select(Restaurant.id).where(Restaurant.code == code)
            if not is_create:
                stmt = stmt.where(Restaurant.id != int(request.path_params.get("pk")))
            if request.state.session.scalar(stmt) is not None:
                errors["code"] = "Bu kod band"

        if is_create:
            if not (data.get("admin_username") or "").strip():
                errors["admin_username"] = "Restoran egasining logini kiritilishi shart"
            if len(data.get("admin_password") or "") < 6:
                errors["admin_password"] = "Parol kamida 6 ta belgidan iborat bo'lishi kerak"

        if errors:
            raise FormValidationError(errors)
        await super().validate(request, data)

    async def before_create(self, request: Request, data: dict[str, Any], obj: Any) -> None:
        obj.code = data["code"]
        if not obj.subscription_status:
            obj.subscription_status = "trial"
        if obj.subscription_status == "trial" and obj.trial_ends_at is None:
            obj.trial_ends_at = datetime.now() + timedelta(days=14)
        if obj.is_active is None:
            obj.is_active = True

        session = request.state.session
        session.flush([obj])  # restoran id kerak
        session.add(
            User(
                restaurant_id=obj.id,
                username=data["admin_username"].strip(),
                password_hash=hash_password(data["admin_password"]),
                first_name=(data.get("admin_first_name") or "").strip() or None,
                role=OWNER,
                is_admin=True,
                is_active=True,
            )
        )

    async def before_edit(self, request: Request, data: dict[str, Any], obj: Any) -> None:
        obj.code = data["code"]
