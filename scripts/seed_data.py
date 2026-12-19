"""
Ziyofat Day uchun test (demo) ma'lumotlar: bir nechta to'liq to'ldirilgan restoran.

Har bir restoranda: ega va menejer, ofitsiant/oshxona/kassirlar, stollar, menyu
(retsept, variantlar), ombor (kirim va sarf harakatlari bilan), oxirgi kunlardagi
yopilgan va to'langan buyurtmalar tarixi (hisobotlar uchun) hamda hozir faol
buyurtmalar (ochiq, oshxonada, tayyor).

Ishlatish:
    uv run python scripts/seed_data.py            # yangi restoranlarni QO'SHADI, mavjudlariga tegmaydi
    uv run python scripts/seed_data.py --wipe     # DIQQAT: barcha restoranlarni o'chirib, qaytadan yaratadi

Odatiy rejimda kodi bazada allaqachon bor restoran o'tkazib yuboriladi, shuning uchun
skriptni qayta ishga tushirish xavfsiz. --wipe platforma egasi hisob(lar)idan
boshqa hamma narsani (restoranlar, xodimlar, qurilmalar, buyurtmalar) o'chiradi.

Parollar: <login>123 (masalan admin -> admin123). Har restoranda "admin" (ega) va
"menejer" (admin) bor - login restoran ichida yagona, kirishda restoran kodi beriladi.
"""

import argparse
import random
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import event, select, text

from app.constants import NON_KITCHEN_STATIONS
from app.database import SessionLocal
from app.models import (
    AuditLog,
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
from app.utils import hash_password

ALL_CATEGORIES = [
    ("Salatlar", 1),
    ("Sho'rvalar", 2),
    ("Issiq taomlar", 3),
    ("Fast-food", 4),
    ("Ichimliklar", 5),
    ("Shirinliklar", 6),
]

# Har restoran: menyusi (kategoriyalar), narx koeffitsiyenti, xodimlari, obunasi va
# buyurtmalar tarixi hajmi bilan farq qiladi.
RESTAURANTS = [
    {
        "code": "ziyofat",
        "name": "Ziyofat Milliy Taomlar",
        "phone": "+998901234567",
        "subscription": ("active", 365),
        "categories": [c for c, _ in ALL_CATEGORIES],
        "price_factor": 1.0,
        "tables": [
            ("1", 2),
            ("2", 2),
            ("3", 4),
            ("4", 4),
            ("5", 4),
            ("6", 6),
            ("7", 6),
            ("8", 8),
            ("9", 4),
            ("10", 2),
        ],
        "owner": ("Sardor", "Aliyev"),
        "manager": ("Kamola", "Ergasheva"),
        "waiters": [
            ("aziz", "Aziz", "Karimov"),
            ("malika", "Malika", "Yusupova"),
            ("javlon", "Javlon", "Toshpo'latov"),
        ],
        "kitchen": [("botir", "Botir", "Nazarov"), ("dilnoza", "Dilnoza", "Qosimova")],
        "cashiers": [("shahnoza", "Shahnoza", "Rashidova"), ("otabek", "Otabek", "Yo'ldoshev")],
        "history_days": 45,
        "orders_per_day": (4, 9),
    },
    {
        "code": "lazzat",
        "name": "Lazzat Fast-Food",
        "phone": "+998935557711",
        "subscription": ("trial", 10),
        "categories": ["Fast-food", "Salatlar", "Ichimliklar", "Shirinliklar"],
        "price_factor": 0.9,
        "tables": [("1", 2), ("2", 2), ("3", 4), ("4", 4), ("5", 4), ("6", 6)],
        "owner": ("Jasur", "Raximov"),
        "manager": ("Nilufar", "Saidova"),
        "waiters": [("sherzod", "Sherzod", "Olimov"), ("madina", "Madina", "Haydarova")],
        "kitchen": [("rustam", "Rustam", "Mirzayev")],
        "cashiers": [("gulnora", "Gulnora", "Abdullayeva")],
        "history_days": 12,
        "orders_per_day": (6, 12),
    },
    {
        "code": "bahor",
        "name": "Bahor Choyxonasi",
        "phone": "+998977001020",
        "subscription": ("active", 90),
        "categories": ["Sho'rvalar", "Issiq taomlar", "Salatlar", "Ichimliklar"],
        "price_factor": 0.85,
        "tables": [("1", 4), ("2", 4), ("3", 6), ("4", 6), ("5", 8), ("6", 8), ("7", 10), ("8", 4)],
        "owner": ("Baxtiyor", "Usmonov"),
        "manager": ("Zarina", "Tursunova"),
        "waiters": [("farrux", "Farrux", "Qodirov"), ("sevara", "Sevara", "Ismoilova")],
        "kitchen": [("ulug'bek", "Ulug'bek", "Hamidov"), ("lola", "Lola", "Karimova")],
        "cashiers": [("anvar", "Anvar", "Sobirov")],
        "history_days": 30,
        "orders_per_day": (3, 7),
    },
    {
        # Obunasi tugagan restoran: kirish rad etilishini sinash uchun
        "code": "oqsaroy",
        "name": "Oqsaroy Restorani",
        "phone": "+998909998877",
        "subscription": ("expired", -3),
        "categories": [c for c, _ in ALL_CATEGORIES],
        "price_factor": 1.3,
        "tables": [("1", 4), ("2", 4), ("3", 6), ("4", 6), ("5", 10), ("6", 12)],
        "owner": ("Davron", "Nematov"),
        "manager": ("Shaxlo", "Rahimova"),
        "waiters": [("akmal", "Akmal", "Jo'rayev")],
        "kitchen": [("hasan", "Hasan", "Valiyev")],
        "cashiers": [("dilshod", "Dilshod", "Bakirov")],
        "history_days": 20,
        "orders_per_day": (2, 5),
    },
]

VARIANTS = [
    ("Osh (Palov)", "Katta porsiya", 8000),
    ("Tovuq shashlik", "3 shish", 8000),
    ("Mol go'shti shashlik", "3 shish", 10000),
    ("Lavash (tovuq)", "Katta", 5000),
    ("Gamburger", "Ikki kotlet", 12000),
    ("Qora choy", "Katta choynak", 4000),
    ("Ko'k choy", "Katta choynak", 4000),
]

# users va restaurants bu ro'yxatda YO'Q: TRUNCATE ... CASCADE ular orqali
# platforma egasi hisobini ham o'chirib yuborardi. Ular quyida DELETE bilan tozalanadi.
TABLES_TO_TRUNCATE = [
    "audit_log",
    "payment",
    "order_item",
    "orders",
    "menu_ingredient",
    "ingredient_stock",
    "stock_movements",
    "menu_item_variant",
    "menu_item",
    "menu_category",
    "dining_table",
    "ingredients",
    "token_blacklist",
    "devices",
]


def wipe_tables(db):
    """Restoran ma'lumotlarini to'liq tozalaydi, platforma egasi hisob(lar)i qoladi."""
    table_list = ", ".join(TABLES_TO_TRUNCATE)
    db.execute(text(f"TRUNCATE TABLE {table_list} RESTART IDENTITY"))
    db.execute(text("DELETE FROM users WHERE NOT is_platform_owner"))
    db.execute(text("UPDATE users SET avatar_id = NULL"))
    db.execute(text("DELETE FROM media"))
    db.execute(text("DELETE FROM restaurants"))
    db.commit()


# Yangi obyektlarga joriy restoran id'sini avtomatik qo'yadi (restaurant_id ustuni
# bor har bir model uchun), shunda har konstruktorda takrorlash shart emas.
_current = {"restaurant_id": None}


def _install_restaurant_hook(db):
    @event.listens_for(db, "before_flush")
    def _assign_restaurant(session, _ctx, _instances):
        for obj in session.new:
            if hasattr(obj, "restaurant_id") and obj.restaurant_id is None:
                obj.restaurant_id = _current["restaurant_id"]


def seed_restaurant(db, spec) -> Restaurant:
    status, days = spec["subscription"]
    now = datetime.now()
    restaurant = Restaurant(
        name=spec["name"],
        code=spec["code"],
        phone=spec["phone"],
        subscription_status=status,
        trial_ends_at=now + timedelta(days=days) if status == "trial" else None,
        subscription_ends_at=now + timedelta(days=days) if status != "trial" else None,
        is_active=True,
    )
    db.add(restaurant)
    db.flush()
    _current["restaurant_id"] = restaurant.id
    return restaurant


def seed_users(db, spec, rng) -> dict[str, list[User]]:
    now = datetime.now()

    def make(username, role, first_name, last_name):
        return User(
            username=username,
            password_hash=hash_password(f"{username}123"),
            role=role,
            first_name=first_name,
            last_name=last_name,
            is_admin=role in ("owner", "admin"),
            is_active=True,
            last_login_at=now - timedelta(hours=rng.randint(1, 30)),
        )

    users = {
        "owner": [make("admin", "owner", *spec["owner"])],
        "admin": [make("menejer", "admin", *spec["manager"])],
        "waiter": [make(u, "waiter", f, last) for u, f, last in spec["waiters"]],
        "kitchen": [make(u, "kitchen", f, last) for u, f, last in spec["kitchen"]],
        "cashier": [make(u, "cashier", f, last) for u, f, last in spec["cashiers"]],
    }
    # Ishdan ketgan (uzoq vaqt kirmagan) xodim: "Xodimlar faolligi" hisobotida sariq
    if len(users["waiter"]) > 1:
        users["waiter"][-1].last_login_at = now - timedelta(days=45)
    for group in users.values():
        db.add_all(group)
    db.flush()
    return users


def seed_tables(db, spec) -> list[DiningTable]:
    tables = [DiningTable(table_no=no, capacity=cap, status="free") for no, cap in spec["tables"]]
    db.add_all(tables)
    db.flush()
    return tables


def seed_categories(db, allowed) -> dict[str, MenuCategory]:
    categories = {
        name: MenuCategory(name=name, sort_order=order)
        for name, order in ALL_CATEGORIES
        if name in allowed
    }
    db.add_all(categories.values())
    db.flush()
    return categories


def seed_ingredients(db) -> dict[str, Ingredient]:
    # name -> (uom, min_stock, initial_stock)
    data = {
        "Guruch": ("kg", 10, 60),
        "Mol go'shti": ("kg", 5, 30),
        "Tovuq go'shti": ("kg", 5, 25),
        "Piyoz": ("kg", 5, 20),
        "Sabzi": ("kg", 5, 18),
        "Kartoshka": ("kg", 10, 40),
        "Pomidor": ("kg", 3, 15),
        "Bodring": ("kg", 3, 12),
        "Un": ("kg", 10, 35),
        "Sut": ("l", 5, 20),
        "Tuxum": ("dona", 20, 100),
        "Choy bargi": ("kg", 1, 5),
        "Shakar": ("kg", 3, 15),
        "O'simlik yog'i": ("l", 5, 25),
        "Non": ("dona", 20, 60),
        "Pishloq": ("kg", 2, 8),
        "Limon": ("dona", 10, 40),
        "Mineral suv (idish)": ("dona", 20, 100),
    }

    # 1 uom birligining taxminiy tan narxi (so'm)
    cost_prices = {
        "Guruch": 16000,
        "Mol go'shti": 95000,
        "Tovuq go'shti": 38000,
        "Piyoz": 4000,
        "Sabzi": 5000,
        "Kartoshka": 5000,
        "Pomidor": 12000,
        "Bodring": 10000,
        "Un": 7000,
        "Sut": 11000,
        "Tuxum": 1400,
        "Choy bargi": 80000,
        "Shakar": 13000,
        "O'simlik yog'i": 22000,
        "Non": 3000,
        "Pishloq": 90000,
        "Limon": 2500,
        "Mineral suv (idish)": 3000,
    }

    ingredients = {}
    for name, (uom, min_stock, _stock) in data.items():
        ingredients[name] = Ingredient(
            name=name, uom=uom, min_stock=min_stock, cost_price=cost_prices[name]
        )
    db.add_all(ingredients.values())
    db.flush()

    for name, (_uom, _min_stock, qty) in data.items():
        db.add(IngredientStock(ingredient_id=ingredients[name].id, qty_on_hand=qty))

    return ingredients


def menu_data() -> dict:
    # name -> (category, base_price, description, station, recipe[(ingredient, qty)])
    items_data = {
        "Achchiq-chuchuk salat": (
            "Salatlar",
            15000,
            "Pomidor, bodring va piyozdan tayyorlangan yengil salat",
            "Salatlar sexi",
            [("Pomidor", 0.15), ("Bodring", 0.10), ("Piyoz", 0.05)],
        ),
        "Vitamin salat": (
            "Salatlar",
            18000,
            "Sabzi va tuxum bilan tayyorlangan sog'lom salat",
            "Salatlar sexi",
            [("Sabzi", 0.15), ("Tuxum", 1), ("Kartoshka", 0.10)],
        ),
        "Tsezar salat (tovuq bilan)": (
            "Salatlar",
            28000,
            "Tovuq go'shti, pishloq va pomidor bilan Tsezar salat",
            "Salatlar sexi",
            [("Tovuq go'shti", 0.15), ("Pomidor", 0.05), ("Pishloq", 0.05)],
        ),
        "Mastava": (
            "Sho'rvalar",
            20000,
            "Guruch va go'sht bilan an'anaviy sho'rva",
            "Issiq sex",
            [
                ("Guruch", 0.10),
                ("Mol go'shti", 0.15),
                ("Kartoshka", 0.10),
                ("Sabzi", 0.05),
                ("Piyoz", 0.05),
            ],
        ),
        "Shurpa": (
            "Sho'rvalar",
            25000,
            "Go'sht va sabzavotlar bilan boy sho'rva",
            "Issiq sex",
            [
                ("Mol go'shti", 0.20),
                ("Kartoshka", 0.15),
                ("Sabzi", 0.05),
                ("Piyoz", 0.05),
                ("Pomidor", 0.05),
            ],
        ),
        "Osh (Palov)": (
            "Issiq taomlar",
            35000,
            "An'anaviy o'zbek oshi",
            "Issiq sex",
            [
                ("Guruch", 0.25),
                ("Mol go'shti", 0.20),
                ("Sabzi", 0.15),
                ("Piyoz", 0.05),
                ("O'simlik yog'i", 0.05),
            ],
        ),
        "Lag'mon": (
            "Issiq taomlar",
            30000,
            "Qo'lda cho'zilgan xamir va go'shtli sous bilan",
            "Issiq sex",
            [
                ("Un", 0.20),
                ("Mol go'shti", 0.15),
                ("Sabzi", 0.05),
                ("Piyoz", 0.05),
                ("Pomidor", 0.10),
            ],
        ),
        "Manti": (
            "Issiq taomlar",
            28000,
            "Bug'da pishirilgan go'shtli manti (5 dona)",
            "Issiq sex",
            [("Un", 0.15), ("Mol go'shti", 0.20), ("Piyoz", 0.08)],
        ),
        "Chuchvara": (
            "Issiq taomlar",
            26000,
            "Go'shtli mayda chuchvara sho'rvada",
            "Issiq sex",
            [("Un", 0.10), ("Mol go'shti", 0.12), ("Piyoz", 0.05)],
        ),
        "Norin": (
            "Issiq taomlar",
            32000,
            "Qo'lda tayyorlangan xamir va go'sht bilan sovuq taom",
            "Issiq sex",
            [("Un", 0.15), ("Mol go'shti", 0.20), ("Piyoz", 0.05)],
        ),
        "Tovuq shashlik": (
            "Issiq taomlar",
            25000,
            "Ko'mirda pishirilgan tovuq shashlik (2 shish)",
            "Grill",
            [("Tovuq go'shti", 0.30), ("Piyoz", 0.05)],
        ),
        "Mol go'shti shashlik": (
            "Issiq taomlar",
            35000,
            "Ko'mirda pishirilgan mol go'shti shashlik (2 shish)",
            "Grill",
            [("Mol go'shti", 0.30), ("Piyoz", 0.05)],
        ),
        "Dimlama": (
            "Issiq taomlar",
            30000,
            "Sabzavot va go'sht bilan dimlab pishirilgan taom",
            "Issiq sex",
            [
                ("Kartoshka", 0.20),
                ("Mol go'shti", 0.20),
                ("Sabzi", 0.10),
                ("Piyoz", 0.05),
                ("Pomidor", 0.10),
            ],
        ),
        "Gamburger": (
            "Fast-food",
            22000,
            "Mol go'shti kotleti, sabzavotlar bilan burger",
            "Fast-food sexi",
            [
                ("Non", 1),
                ("Mol go'shti", 0.15),
                ("Pomidor", 0.03),
                ("Bodring", 0.03),
                ("Piyoz", 0.02),
            ],
        ),
        "Xot-dog": (
            "Fast-food",
            15000,
            "Klassik xot-dog",
            "Fast-food sexi",
            [("Non", 1), ("Mol go'shti", 0.10), ("Pomidor", 0.02)],
        ),
        "Lavash (tovuq)": (
            "Fast-food",
            20000,
            "Tovuq go'shti va sabzavotlar bilan lavash",
            "Fast-food sexi",
            [
                ("Non", 1),
                ("Tovuq go'shti", 0.15),
                ("Pomidor", 0.03),
                ("Bodring", 0.03),
                ("Piyoz", 0.02),
            ],
        ),
        "Somsa (qiyma)": (
            "Fast-food",
            12000,
            "Tandirda pishirilgan go'shtli somsa",
            "Fast-food sexi",
            [("Un", 0.10), ("Mol go'shti", 0.12), ("Piyoz", 0.04)],
        ),
        "Somsa (tovuq)": (
            "Fast-food",
            12000,
            "Tandirda pishirilgan tovuqli somsa",
            "Fast-food sexi",
            [("Un", 0.10), ("Tovuq go'shti", 0.12), ("Piyoz", 0.04)],
        ),
        "Qora choy": (
            "Ichimliklar",
            8000,
            "Choynakda tortilgan qora choy",
            "Ichimliklar",
            [("Choy bargi", 0.01)],
        ),
        "Ko'k choy": (
            "Ichimliklar",
            8000,
            "Choynakda tortilgan ko'k choy",
            "Ichimliklar",
            [("Choy bargi", 0.01)],
        ),
        "Limonad": (
            "Ichimliklar",
            12000,
            "Uy sharoitida tayyorlangan limonad",
            "Ichimliklar",
            [("Limon", 1), ("Shakar", 0.03)],
        ),
        "Mineral suv": (
            "Ichimliklar",
            6000,
            "Gazlangan mineral suv",
            "Ichimliklar",
            [("Mineral suv (idish)", 1)],
        ),
        "Napoleon tort": (
            "Shirinliklar",
            18000,
            "Qatlamli krem tort (bo'lak)",
            "Shirinliklar",
            [("Un", 0.08), ("Sut", 0.05), ("Tuxum", 1), ("Shakar", 0.05)],
        ),
        "Muzqaymoq": (
            "Shirinliklar",
            12000,
            "Sut va shakar asosidagi muzqaymoq",
            "Shirinliklar",
            [("Sut", 0.10), ("Shakar", 0.03)],
        ),
    }

    return items_data


def _round_price(price: float) -> int:
    return round(price / 1000.0) * 1000


def seed_menu(db, spec, categories, ingredients):
    """Restoran kategoriyalaridagi taomlar (narx restoran koeffitsiyenti bilan),
    retseptlar va variantlar. Har taomning 1 dona tannarxini ham qaytaradi."""
    menu_items: dict[str, MenuItem] = {}
    recipes: dict[str, list[tuple[str, float]]] = {}
    for name, (cat_name, price, desc, station, recipe) in menu_data().items():
        if cat_name not in categories:
            continue
        menu_items[name] = MenuItem(
            category_id=categories[cat_name].id,
            name=name,
            description=desc,
            base_price=_round_price(price * spec["price_factor"]),
            station=station,
            is_active=True,
        )
        recipes[name] = recipe
    db.add_all(menu_items.values())
    db.flush()

    for name, recipe in recipes.items():
        for ingredient_name, qty in recipe:
            db.add(
                MenuIngredient(
                    menu_item_id=menu_items[name].id,
                    ingredient_id=ingredients[ingredient_name].id,
                    qty_required=qty,
                )
            )

    variants: dict[str, list[MenuItemVariant]] = defaultdict(list)
    for item_name, variant_name, delta in VARIANTS:
        if item_name in menu_items:
            variant = MenuItemVariant(
                menu_item_id=menu_items[item_name].id,
                name=variant_name,
                price_delta=_round_price(delta * spec["price_factor"]),
                is_active=True,
            )
            db.add(variant)
            variants[item_name].append(variant)
    db.flush()

    unit_costs = {
        name: round(sum(qty * ingredients[ing].cost_price for ing, qty in recipe))
        for name, recipe in recipes.items()
    }
    return menu_items, variants, recipes, unit_costs


class OrderSeeder:
    """Buyurtmalar tarixini va hozirgi faol buyurtmalarni yaratadi; ombor sarfini
    (kunlar bo'yicha) yig'ib boradi - keyin ombor harakatlariga yoziladi."""

    def __init__(self, db, spec, rng, users, tables, menu):
        self.db, self.spec, self.rng = db, spec, rng
        self.users, self.tables = users, tables
        self.menu_items, self.variants, self.recipes, self.unit_costs = menu
        self.consumption: dict[tuple, float] = defaultdict(float)  # (sana, ingredient) -> qty
        self.receipt_seq = 0
        self.closed_count = 0
        self.revenue = 0

    def _is_bar(self, name: str) -> bool:
        return self.menu_items[name].station in NON_KITCHEN_STATIONS

    def _pick_items(self, k: int, names=None) -> list[tuple[str, int, MenuItemVariant | None]]:
        pool = names or list(self.menu_items)
        picked = []
        for name in self.rng.sample(pool, min(k, len(pool))):
            qty = self.rng.choice([1, 1, 1, 2, 2, 3])
            options = self.variants.get(name) or []
            variant = self.rng.choice(options) if options and self.rng.random() < 0.3 else None
            picked.append((name, qty, variant))
        return picked

    def _add_item(
        self,
        order,
        name,
        qty,
        variant,
        status,
        sent_at=None,
        ready_at=None,
        served_at=None,
        note=None,
    ):
        item = self.menu_items[name]
        unit_price = item.base_price + (variant.price_delta if variant else 0)
        sent = status != "new"
        oi = OrderItem(
            order_id=order.id,
            menu_item_id=item.id,
            variant_id=variant.id if variant else None,
            qty=qty,
            unit_price=unit_price,
            unit_cost=self.unit_costs[name] if sent else None,
            status=status,
            note=note,
            sent_at=sent_at,
            ready_at=ready_at,
            served_at=served_at,
            created_at=order.opened_at,
        )
        self.db.add(oi)
        if sent:
            for ingredient_name, per_unit in self.recipes[name]:
                self.consumption[(sent_at.date(), ingredient_name)] += per_unit * qty
        return qty * unit_price

    def _new_order(self, table, waiter, opened_at, status, submitted_at=None, closed_at=None):
        order = Order(
            table_id=table.id,
            waiter_id=waiter.id,
            status=status,
            opened_at=opened_at,
            submitted_at=submitted_at,
            closed_at=closed_at,
            created_at=opened_at,
        )
        self.db.add(order)
        self.db.flush()
        return order

    def _pay(self, order, amount, paid_at, method=None):
        self.receipt_seq += 1
        self.db.add(
            Payment(
                order_id=order.id,
                cashier_id=self.rng.choice(self.users["cashier"]).id,
                method=method or self.rng.choice(["cash", "cash", "card"]),
                amount=amount,
                paid_at=paid_at,
                created_at=paid_at,
                receipt_no=f"RCPT-{self.spec['code'].upper()}-{self.receipt_seq:05d}",
            )
        )

    def closed_order(self, opened_at: datetime):
        rng = self.rng
        submitted = opened_at + timedelta(minutes=rng.randint(3, 10))
        lines = self._pick_items(rng.randint(1, 4))
        order = self._new_order(
            rng.choice(self.tables),
            rng.choice(self.users["waiter"]),
            opened_at,
            "closed",
            submitted_at=submitted,
        )
        total, last_served = 0, submitted
        for name, qty, variant in lines:
            ready = submitted + timedelta(
                minutes=rng.randint(1, 3) if self._is_bar(name) else rng.randint(10, 25)
            )
            served = ready + timedelta(minutes=rng.randint(1, 5))
            last_served = max(last_served, served)
            total += self._add_item(order, name, qty, variant, "served", submitted, ready, served)

        order.closed_at = last_served + timedelta(minutes=rng.randint(15, 45))
        paid_at = order.closed_at - timedelta(minutes=rng.randint(1, 3))
        if rng.random() < 0.1 and total >= 20000:
            # Aralash to'lov: bir qismi naqd, qolgani karta bilan
            cash = _round_price(total * rng.uniform(0.3, 0.7))
            self._pay(order, cash, paid_at - timedelta(minutes=1), "cash")
            self._pay(order, total - cash, paid_at, "card")
        else:
            self._pay(order, total, paid_at)
        self.closed_count += 1
        self.revenue += total

    def history(self):
        now = datetime.now()
        rush_hours = [11, 12, 12, 13, 13, 14, 15, 18, 19, 19, 20, 20, 21]
        for days_ago in range(self.spec["history_days"], 0, -1):
            day = (now - timedelta(days=days_ago)).date()
            low, high = self.spec["orders_per_day"]
            count = self.rng.randint(low, high) + (2 if day.weekday() >= 5 else 0)
            for _ in range(count):
                opened = datetime.combine(day, datetime.min.time()) + timedelta(
                    hours=self.rng.choice(rush_hours), minutes=self.rng.randint(0, 59)
                )
                self.closed_order(opened)
        # Bugun ertaroq yopilgan bir nechta buyurtma
        for _ in range(self.rng.randint(2, 4)):
            opened = now - timedelta(hours=self.rng.uniform(2, 5))
            if opened.date() == now.date():
                self.closed_order(opened)

    def active_orders(self):
        """Hozir zalda: oshxonada tayyorlanayotgan, qisman to'langan va ochiq buyurtmalar."""
        now = datetime.now()
        rng = self.rng
        tables = rng.sample(self.tables, 4)
        waiters = self.users["waiter"]
        kitchen_names = [n for n in self.menu_items if not self._is_bar(n)]
        bar_names = [n for n in self.menu_items if self._is_bar(n)]

        # 1) Oshxonada: biri yangi kelgan, biri pishmoqda, ichimlik darhol tayyor
        submitted = now - timedelta(minutes=12)
        order = self._new_order(
            tables[0], waiters[0], now - timedelta(minutes=18), "submitted", submitted_at=submitted
        )
        k1, k2 = rng.sample(kitchen_names, 2)
        self._add_item(order, k1, 2, None, "preparing", submitted)
        self._add_item(order, k2, 1, None, "sent", submitted, note="Achchiq bo'lmasin")
        if bar_names:
            self._add_item(order, rng.choice(bar_names), 2, None, "ready", submitted, submitted)
        tables[0].status = "occupied"

        # 2) Deyarli tugagan: taomlar berilgan, bittasi tayyor, qisman to'langan
        submitted = now - timedelta(minutes=55)
        order = self._new_order(
            tables[1], waiters[-1], now - timedelta(minutes=62), "submitted", submitted_at=submitted
        )
        total = 0
        for name, qty, variant in self._pick_items(2, kitchen_names):
            total += self._add_item(
                order,
                name,
                qty,
                variant,
                "served",
                submitted,
                submitted + timedelta(minutes=18),
                submitted + timedelta(minutes=21),
            )
        k3 = rng.choice(kitchen_names)
        total += self._add_item(order, k3, 1, None, "ready", submitted, now - timedelta(minutes=3))
        self.db.flush()
        self._pay(order, _round_price(total / 2), now - timedelta(minutes=2), "cash")
        tables[1].status = "occupied"

        # 3) Ochiq: ofitsiant yozyapti, oshxonaga hali yuborilmagan
        order = self._new_order(tables[2], waiters[0], now - timedelta(minutes=4), "open")
        for name, qty, variant in self._pick_items(2):
            self._add_item(order, name, qty, variant, "new")
        tables[2].status = "occupied"

        # 4) Bron qilingan stol
        tables[3].status = "reserved"


def seed_stock_movements(db, users, ingredients, consumption, start: datetime):
    """Ombor tarixi: boshida kirim (IN), so'ng har kun sarf (OUT). Kirim miqdori
    shunday tanlanadiki, oxirida qoldiq seed_ingredients'dagi boshlang'ich qiymatga teng."""
    manager = users["admin"][0]
    waiter = users["waiter"][0]
    total_out: dict[str, float] = defaultdict(float)
    for (_day, name), qty in consumption.items():
        total_out[name] += qty

    stocks = {
        s.ingredient_id: s
        for s in db.scalars(
            select(IngredientStock).where(
                IngredientStock.ingredient_id.in_([i.id for i in ingredients.values()])
            )
        )
    }
    # Kam qolgan mahsulotlar (min_stock'dan past) - ombor ogohlantirishini sinash uchun
    low = {"Pishloq": 1.5, "Limon": 6}
    for name, ingredient in ingredients.items():
        stock = stocks[ingredient.id]
        if name in low:
            stock.qty_on_hand = low[name]
        delivered = round(stock.qty_on_hand + total_out.get(name, 0), 3)
        db.add(
            StockMovements(
                ingredient_id=ingredient.id,
                status="IN",
                qty=delivered,
                created_by=manager.id,
                created_at=start,
            )
        )
    for (day, name), qty in sorted(consumption.items()):
        db.add(
            StockMovements(
                ingredient_id=ingredients[name].id,
                status="OUT",
                qty=round(qty, 3),
                created_by=waiter.id,
                created_at=datetime.combine(day, datetime.min.time()) + timedelta(hours=23),
            )
        )


def seed_audit_log(db, users, rng):
    for group in users.values():
        for user in group:
            db.add(
                AuditLog(
                    user_id=user.id,
                    entity="User",
                    entity_id=user.id,
                    action="login",
                    meta={
                        "ip": f"192.168.1.{rng.randint(10, 200)}",
                        "at": user.last_login_at.isoformat(),
                    },
                    created_at=user.last_login_at,
                )
            )
    waiter = users["waiter"][0]
    when = datetime.now() - timedelta(hours=3)
    db.add(
        AuditLog(
            user_id=waiter.id,
            entity="User",
            entity_id=waiter.id,
            action="login_failed",
            meta={"ip": "192.168.1.77", "at": when.isoformat()},
            created_at=when,
        )
    )


def seed_one(db, spec) -> dict:
    rng = random.Random(spec["code"])  # har safar bir xil natija
    start = datetime.now() - timedelta(days=spec["history_days"] + 1)

    restaurant = seed_restaurant(db, spec)
    restaurant.created_at = start
    users = seed_users(db, spec, rng)
    tables = seed_tables(db, spec)
    categories = seed_categories(db, spec["categories"])
    ingredients = seed_ingredients(db)
    menu = seed_menu(db, spec, categories, ingredients)

    orders = OrderSeeder(db, spec, rng, users, tables, menu)
    orders.history()
    orders.active_orders()
    seed_stock_movements(db, users, ingredients, orders.consumption, start)
    seed_audit_log(db, users, rng)
    db.flush()

    return {
        "restaurant": restaurant,
        "users": users,
        "tables": len(tables),
        "menu": len(menu[0]),
        "closed": orders.closed_count,
        "revenue": orders.revenue,
    }


def print_summary(info):
    r, users = info["restaurant"], info["users"]
    status = r.subscription_status
    until = r.trial_ends_at or r.subscription_ends_at
    print(f"\n  {r.name}  (kod: {r.code}, obuna: {status} - {until:%Y-%m-%d})")
    revenue = f"{info['revenue']:,}".replace(",", " ")
    print(
        f"    Stollar: {info['tables']}, menyu: {info['menu']} ta taom, "
        f"yopilgan buyurtmalar: {info['closed']} (tushum {revenue} so'm)"
    )
    labels = {
        "owner": "ega",
        "admin": "menejer",
        "waiter": "ofitsiant",
        "kitchen": "oshxona",
        "cashier": "kassir",
    }
    for role, group in users.items():
        print(f"    {labels[role]:10s}: {', '.join(u.username for u in group)}")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--wipe",
        action="store_true",
        help="Avval BARCHA restoranlar va ularning ma'lumotlarini o'chirish",
    )
    parser.add_argument("--yes", action="store_true", help="--wipe uchun tasdiq so'ramaslik")
    args = parser.parse_args()

    if args.wipe and not args.yes:
        answer = input(
            "OGOHLANTIRISH: barcha restoranlar, xodimlar, qurilmalar va buyurtmalar o'chiriladi "
            "(platforma egasi qoladi). Davom etasizmi? [y/N]: "
        )
        if answer.strip().lower() != "y":
            print("Bekor qilindi.")
            sys.exit(0)

    db = SessionLocal()
    _install_restaurant_hook(db)
    try:
        if args.wipe:
            wipe_tables(db)

        existing = set(db.scalars(select(Restaurant.code)))
        created = []
        for spec in RESTAURANTS:
            if spec["code"] in existing:
                print(f"  - {spec['code']}: bazada bor, o'tkazib yuborildi")
                continue
            info = seed_one(db, spec)
            db.commit()
            created.append(info)

        if not created:
            print("Yangi restoran qo'shilmadi.")
            return
        print(f"Test ma'lumotlari joylandi: {len(created)} ta restoran.")
        for info in created:
            print_summary(info)
        print("\n  Parollar: <login>123 (masalan admin -> admin123).")
        print("  Xodimlar faqat faollashtirilgan qurilmadan kiradi: avval login sahifasida")
        print("  'Qurilmani faollashtirish' -> restoran kodi + admin/admin123.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
