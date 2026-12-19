#!/bin/bash
# Ishlatish:
#   ./run.sh         # faqat shu kompyuterdan: http://127.0.0.1:8000
#   ./run.sh --lan   # shu Wi-Fi tarmog'idagi telefon/planshetdan ham ochiladi

echo "🚀 Ziyofat-day loyihasini ishga tushirish..."

HOST=127.0.0.1
if [ "$1" = "--lan" ]; then
    HOST=0.0.0.0
    LAN_IP=$(hostname -I 2>/dev/null | awk '{print $1}')
fi

# Backend frontend (statik fayllar + SPA fallback) bilan birga bitta portda ishlaydi
echo "1️⃣ Server ishga tushirilmoqda ($HOST:8000)..."
uv run uvicorn app.main:app --reload --reload-include .env --host "$HOST" --port 8000 &
BACKEND_PID=$!

echo "✅ Barchasi tayyor!"
echo "🌐 Brauzerda quyidagi manzilni oching: http://127.0.0.1:8000"
if [ -n "$LAN_IP" ]; then
    echo "📱 Telefonda (shu Wi-Fi tarmog'ida): http://$LAN_IP:8000"
    echo "   Diqqat: shu tarmoqdagi istalgan qurilma serverni ko'ra oladi."
fi
echo "To'xtatish uchun CTRL+C bosing."

# Dasturlar ishlashini ushlab turamiz
wait
