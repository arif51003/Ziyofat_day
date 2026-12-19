from pathlib import Path

from starlette_admin.contrib.sqla import Admin

from app.admin.auth import PlatformAuthProvider, RestaurantAuthProvider
from app.config import settings
from app.database import engine
from app.models import (
    AuditLog,
    Device,
    DiningTable,
    Ingredient,
    IngredientStock,
    MenuCategory,
    MenuIngredient,
    MenuItem,
    MenuItemVariant,
    Order,
    OrderItem,
    Payment,
    Restaurant,
    StockMovements,
    User,
)

from .views import (
    AuditLogView,
    DeviceView,
    IngredientStockView,
    IngredientsView,
    MenuCategoryView,
    MenuIngredientsView,
    MenuItemView,
    MenuVariantView,
    OrderItemView,
    OrdersView,
    PaymentView,
    RestaurantView,
    StockMovementsView,
    TableViews,
    UserAdminView,
)

# common/base.html - ikkala panel uchun (tashqi shriftsiz); FileSystemLoader ro'yxat qabul qiladi
TEMPLATES = Path(__file__).parent / "templates"

# Restoran egasi va adminlari: menyu, xodimlar, ombor, buyurtmalar, qurilmalar
admin = Admin(
    engine=engine,
    title="ZIYOFAT ADMIN",
    base_url="/admin",
    route_name="admin",
    templates_dir=[str(TEMPLATES / "restaurant"), str(TEMPLATES / "common")],
    auth_provider=RestaurantAuthProvider(login_path="/login", logout_path="/logout"),
)

admin.add_view(UserAdminView(User, icon="fa fa-users"))
admin.add_view(DeviceView(Device, icon="fa fa-tablet", label="Qurilmalar"))
admin.add_view(MenuCategoryView(MenuCategory, icon="fa fa-list"))
admin.add_view(MenuItemView(MenuItem, icon="fa fa-utensils"))
admin.add_view(TableViews(DiningTable, icon="fa fa-chair"))
admin.add_view(PaymentView(Payment, icon="fa fa-usd"))
admin.add_view(OrdersView(Order, icon="fa fa-shopping-basket"))
admin.add_view(OrderItemView(OrderItem, icon="fa fa-coffee"))
admin.add_view(MenuVariantView(MenuItemVariant, icon="fa fa-tasks"))
admin.add_view(AuditLogView(AuditLog, icon="fa fa-camera"))
admin.add_view(MenuIngredientsView(MenuIngredient))
admin.add_view(IngredientsView(Ingredient))
admin.add_view(IngredientStockView(IngredientStock))
admin.add_view(StockMovementsView(StockMovements))

# Platforma egasi: restoranlar, obuna va restoran egalari. Manzili maxfiy (.env).
platform_admin = Admin(
    engine=engine,
    title="ZIYOFAT PLATFORMA",
    base_url=settings.PLATFORM_ADMIN_PATH,
    route_name="platform",
    templates_dir=[str(TEMPLATES / "common")],
    auth_provider=PlatformAuthProvider(login_path="/login", logout_path="/logout"),
)

platform_admin.add_view(RestaurantView(Restaurant, icon="fa fa-building"))
platform_admin.add_view(UserAdminView(User, icon="fa fa-users", label="Restoran egalari"))
