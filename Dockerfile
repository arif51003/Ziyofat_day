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

EXPOSE 8000

# Har ishga tushishda bazani oxirgi migratsiyagacha yangilaydi, keyin serverni ochadi.
# --proxy-headers: Caddy orqali kelgan https so'rovlar https deb tanilsin (secure cookie uchun).
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*' --workers ${WEB_CONCURRENCY:-2}"]
