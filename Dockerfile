FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Avval faqat bog'liqliklar: kod o'zgarganda bu qatlam keshdan olinadi
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project

COPY . .

# Demo restoran rasmlari obrazning o'zida turadi (seed_data.py shu nomlar bilan bog'laydi),
# shunda diski saqlanmaydigan hostinglarda (Render free) ham ular yo'qolmaydi.
RUN mkdir -p media_uploads && for f in scripts/seed_images/*.jpg; do \
        cp "$f" "media_uploads/menu-ziyofat-$(basename "$f")"; \
    done

EXPOSE 8000

# Har ishga tushishda bazani oxirgi migratsiyagacha yangilaydi, keyin serverni ochadi.
# PORT: Render o'zi beradi, docker compose'da 8000.
# --proxy-headers: Caddy orqali kelgan https so'rovlar https deb tanilsin (secure cookie uchun).
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*' --workers ${WEB_CONCURRENCY:-2}"]
