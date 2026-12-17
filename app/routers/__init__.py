from .auth import router as login_router
from .cashier import router as cashier_router
from .kitchen import router as kitchen_router
from .reports import router as reports_router
from .user import router as user_router
from .waiter import router as waiter_router

__all__ = [
    "cashier_router",
    "kitchen_router",
    "login_router",
    "reports_router",
    "user_router",
    "waiter_router",
]
