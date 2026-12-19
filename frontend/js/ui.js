// Barcha sahifalar uchun umumiy UI yordamchilari: formatlash, yuqori panel,
// modal oynalar, tasdiqlash dialogi, bo'sh holatlar.
import { store, escapeHtml as esc } from './store.js';

export { esc };

// 140000 -> "140 000 so'm"
export function money(n, suffix = true) {
    const s = String(Math.round(n || 0)).replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
    return suffix ? `${s} so'm` : s;
}

export function time(v) {
    if (!v) return '—';
    return new Date(v).toLocaleTimeString('uz-UZ', { hour: '2-digit', minute: '2-digit' });
}

export function dateTime(v) {
    if (!v) return '—';
    const d = new Date(v);
    return `${d.toLocaleDateString('uz-UZ')} ${time(v)}`;
}

// Hozirdan beri necha daqiqa o'tgani
export function minutesSince(v) {
    if (!v) return 0;
    return Math.max(0, Math.floor((Date.now() - new Date(v).getTime()) / 60000));
}

// Foydalanuvchi obyekti yoki "Ism Familiya" satridan bosh harflar
export function initials(user) {
    if (typeof user === 'string') {
        const words = user.trim().split(/\s+/).filter(Boolean);
        return (words.length > 1 ? words[0][0] + words[1][0] : (words[0] || '?').slice(0, 2)).toUpperCase();
    }
    const parts = [user?.first_name, user?.last_name].filter(Boolean);
    const src = parts.length ? parts.map(p => p[0]).join('') : (user?.username || '?').slice(0, 2);
    return src.toUpperCase();
}

export const ROLE_NAMES = {
    owner: 'Restoran egasi',
    admin: 'Menejer',
    waiter: 'Ofitsiant',
    kitchen: 'Oshxona',
    cashier: 'Kassir',
};

export const ITEM_STATUS = {
    new: { label: 'Yangi', tone: 'neutral', icon: 'ri-edit-line' },
    sent: { label: 'Oshxonada', tone: 'info', icon: 'ri-send-plane-line' },
    preparing: { label: 'Pishmoqda', tone: 'warning', icon: 'ri-fire-line' },
    ready: { label: 'Tayyor', tone: 'success', icon: 'ri-checkbox-circle-line' },
    served: { label: 'Berildi', tone: 'muted', icon: 'ri-check-double-line' },
};

export function statusChip(status) {
    const s = ITEM_STATUS[status] || { label: status, tone: 'neutral', icon: 'ri-question-line' };
    return `<span class="chip chip-${s.tone}"><i class="${s.icon}"></i>${s.label}</span>`;
}

// Har bir rol sahifasining yuqori paneli. Parol va Chiqish tugmalari app.js da ulanadi.
export function appBar({ title, icon = 'ri-restaurant-2-line', extra = '' } = {}) {
    const user = store.user || {};
    const restaurant = user.restaurant?.name || store.device?.restaurant?.name || '';
    return `
        <header class="appbar">
            <div class="appbar-left">
                <div class="brand-mark"><i class="ri-restaurant-2-fill"></i></div>
                <div class="appbar-titles">
                    <div class="appbar-title"><i class="${icon}"></i> ${esc(title)}</div>
                    ${restaurant ? `<div class="appbar-sub">${esc(restaurant)}</div>` : ''}
                </div>
            </div>
            <div class="appbar-right">
                ${extra}
                <div class="user-chip" title="${esc(user.username || '')}">
                    <span class="avatar">${esc(initials(user))}</span>
                    <span class="user-chip-text">
                        <span class="user-chip-name">${esc([user.first_name, user.last_name].filter(Boolean).join(' ') || user.username || '')}</span>
                        <span class="user-chip-role">${esc(ROLE_NAMES[user.role] || '')}</span>
                    </span>
                </div>
                <button class="icon-btn" data-action="password" title="Parolni o'zgartirish"><i class="ri-lock-password-line"></i></button>
                <button class="icon-btn icon-btn-danger" data-action="logout" title="Chiqish"><i class="ri-logout-box-r-line"></i></button>
            </div>
        </header>`;
}

export function emptyState(icon, title, text = '') {
    return `
        <div class="empty">
            <div class="empty-icon"><i class="${icon}"></i></div>
            <div class="empty-title">${esc(title)}</div>
            ${text ? `<div class="empty-text">${esc(text)}</div>` : ''}
        </div>`;
}

export function loading(text = 'Yuklanmoqda...') {
    return `<div class="empty"><i class="ri-loader-4-line spin empty-spinner"></i><div class="empty-text">${esc(text)}</div></div>`;
}

// Modal oyna. body - HTML; qaytaradi { el, close }. onClose - yopilganda.
export function openModal({ title = '', body = '', size = 'md', onClose } = {}) {
    const overlay = document.createElement('div');
    overlay.className = 'modal-overlay';
    overlay.innerHTML = `
        <div class="modal modal-${size}" role="dialog" aria-modal="true">
            ${title ? `<div class="modal-header"><h3>${title}</h3><button class="icon-btn" data-close aria-label="Yopish"><i class="ri-close-line"></i></button></div>` : ''}
            <div class="modal-body">${body}</div>
        </div>`;
    document.body.appendChild(overlay);
    requestAnimationFrame(() => overlay.classList.add('open'));

    const onKey = (e) => { if (e.key === 'Escape') close(); };
    function close() {
        document.removeEventListener('keydown', onKey);
        overlay.classList.remove('open');
        setTimeout(() => overlay.remove(), 150);
        onClose?.();
    }
    overlay.addEventListener('click', (e) => {
        if (e.target === overlay || e.target.closest('[data-close]')) close();
    });
    document.addEventListener('keydown', onKey);
    return { el: overlay.querySelector('.modal'), close };
}

// Brauzerning confirm() o'rniga chiroyli tasdiqlash oynasi. Promise<boolean>.
export function confirmDialog({ title, text = '', confirmText = 'Ha', danger = false }) {
    return new Promise((resolve) => {
        let result = false;
        const { el, close } = openModal({
            size: 'sm',
            body: `
                <div class="confirm">
                    <div class="confirm-icon ${danger ? 'danger' : ''}"><i class="${danger ? 'ri-error-warning-line' : 'ri-question-line'}"></i></div>
                    <h3>${esc(title)}</h3>
                    ${text ? `<p>${esc(text)}</p>` : ''}
                    <div class="btn-row">
                        <button class="btn btn-secondary" data-close>Bekor qilish</button>
                        <button class="btn ${danger ? 'btn-danger' : 'btn-primary'}" data-ok>${esc(confirmText)}</button>
                    </div>
                </div>`,
            onClose: () => resolve(result),
        });
        el.querySelector('[data-ok]').addEventListener('click', () => { result = true; close(); });
        el.querySelector('[data-ok]').focus();
    });
}

// Taom rasmi yoki (rasm bo'lmasa) kategoriyaga mos ikonkali fon
const CATEGORY_ICONS = [
    [/salat/i, 'ri-leaf-line'],
    [/sho'rva|shorva|soup/i, 'ri-restaurant-line'],
    [/ichimlik/i, 'ri-cup-line'],
    [/shirinlik/i, 'ri-cake-3-line'],
    [/fast/i, 'ri-takeaway-line'],
];

export function dishImage(url, name, category = '') {
    if (url) {
        return `<img src="${esc(url)}" alt="${esc(name)}" loading="lazy" decoding="async">`;
    }
    const icon = (CATEGORY_ICONS.find(([re]) => re.test(category)) || [null, 'ri-restaurant-line'])[1];
    return `<div class="dish-placeholder"><i class="${icon}"></i></div>`;
}

// Ma'lumotni har N soniyada yangilaydi; sahifadan chiqilganda to'xtatiladi
export function poll(fn, ms) {
    const id = setInterval(() => { if (!document.hidden) fn(); }, ms);
    return () => clearInterval(id);
}

// Kirish sahifalari: chapda taom rasmi, o'ngda forma
export function authHero() {
    return `
        <aside class="login-hero">
            <div class="brand-mark"><i class="ri-restaurant-2-fill"></i></div>
            <h2>Ziyofat Day</h2>
            <p>Buyurtma, oshxona va kassa — bitta tizimda. Ofitsiant stolni tanlaydi, oshpaz navbatni ko'radi, kassir bir bosishda hisobni yopadi.</p>
            <span class="photo-credit">Foto: Firespeaker, <a href="https://commons.wikimedia.org/wiki/File:Dastorqon_for_Nooruz.jpg" target="_blank" rel="noopener">CC BY-SA 3.0</a></span>
        </aside>`;
}
