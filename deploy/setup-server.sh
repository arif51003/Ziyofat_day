#!/bin/bash
# Oracle Cloud (Ubuntu) serverini bir marta tayyorlaydi: Docker o'rnatadi va
# 80/443 portlarni ochadi. Ishlatish:  bash deploy/setup-server.sh
set -euo pipefail

echo "1) Docker o'rnatilmoqda..."
if ! command -v docker >/dev/null; then
    curl -fsSL https://get.docker.com | sudo sh
    sudo usermod -aG docker "$USER"
fi

echo "2) 80 va 443 portlar ochilmoqda (Oracle Ubuntu'da iptables ularni yopib qo'ygan)..."
for port in 80 443; do
    if ! sudo iptables -C INPUT -p tcp --dport "$port" -m state --state NEW -j ACCEPT 2>/dev/null; then
        sudo iptables -I INPUT 6 -p tcp --dport "$port" -m state --state NEW -j ACCEPT
    fi
done
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y iptables-persistent >/dev/null
sudo netfilter-persistent save

echo "3) Swap (zaxira xotira) 2 GB qo'shilmoqda, kichik serverda build qotmasin..."
if [ ! -f /swapfile ]; then
    sudo fallocate -l 2G /swapfile
    sudo chmod 600 /swapfile
    sudo mkswap /swapfile
    sudo swapon /swapfile
    echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

echo
echo "✅ Tayyor. Endi serverdan chiqib (exit) qayta kiring, so'ng DEPLOY.md dagi keyingi qadamga o'ting."
