from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str
    DEBUG: bool
    MEDIA_PATH: str = "media_uploads/"
    BASE_URL: str = "https://ziyofat.uz"

    # Ochiq ro'yxatdan o'tish (/register). O'chiq bo'lsa yangi restoranni faqat
    # platforma egasi /admin -> Restaurant bo'limida qo'shadi.
    ALLOW_PUBLIC_REGISTRATION: bool = False

    # Platforma egasining alohida admin paneli (restoranlar va obunalar) shu manzilda
    # ochiladi, masalan "/arif_7f3k9q". Hech qayerda ko'rsatilmaydi - faqat egasi biladi.
    # Bu qo'shimcha himoya, parolning o'rnini bosmaydi.
    PLATFORM_ADMIN_PATH: str = "/platform"

    SESSION_ID_EXPIRE_DAYS: int = 1
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    SECRET_KEY: str
    ALGORITHM: str = "HS256"

    DB_USER: str
    DB_PASSWORD: str
    DB_HOST: str
    DB_PORT: int
    DB_NAME: str

    class Config:
        env_file = ".env"


settings = Settings()

# "/arif_x/" yoki "arif_x" ham "/arif_x" ko'rinishiga keltiriladi
settings.PLATFORM_ADMIN_PATH = "/" + settings.PLATFORM_ADMIN_PATH.strip().strip("/")
_RESERVED = {
    "",
    "admin",
    "auth",
    "waiter",
    "kitchen",
    "cashier",
    "user",
    "static",
    "reports",
    "css",
    "js",
    "img",
}
if settings.PLATFORM_ADMIN_PATH[1:] in _RESERVED or "/" in settings.PLATFORM_ADMIN_PATH[1:]:
    raise ValueError(
        "PLATFORM_ADMIN_PATH band bo'lmagan, bitta segmentli yo'l bo'lishi kerak, "
        "masalan /arif_7f3k9q"
    )
