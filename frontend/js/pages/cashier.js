import { apiCall, showToast } from '../api.js';
import { store } from '../store.js';
import {
    appBar, confirmDialog, dateTime, emptyState, esc, loading, money, openModal, poll, statusChip, time,
} from '../ui.js';

const METHODS = [
    { id: 'cash', label: 'Naqd', icon: 'ri-money-dollar-circle-line' },
    { id: 'card', label: 'Karta', icon: 'ri-bank-card-line' },
    { id: 'mixed', label: 'Aralash', icon: 'ri-exchange-funds-line' },
];

export default async function renderCashier() {
    const page = document.createElement('div');
    page.className = 'page';

    const state = { tab: 'unpaid', orders: [], query: '', selectedId: null, detail: null, busy: false, modalOpen: false };

    page.innerHTML = `
        ${appBar({ title: 'Kassa', icon: 'ri-bank-card-line' })}
        <div class="cashier-layout" data-view="list">
            <section class="cashier-list-pane">
                <div class="cashier-toolbar">
                    <div class="segmented">
                        <button data-tab="unpaid" class="active"><i class="ri-time-line"></i> To'lanmagan <span class="count-badge" id="unpaid-count">0</span></button>
                        <button data-tab="paid"><i class="ri-check-double-line"></i> Yopilgan</button>
                    </div>
                    <label class="search"><i class="ri-search-line"></i><input class="input" id="search" placeholder="Stol yoki buyurtma raqami"></label>
                </div>
                <div class="cashier-cards" id="cards">${loading()}</div>
            </section>
            <aside class="bill-pane" id="bill"></aside>
        </div>`;

    const $ = (s) => page.querySelector(s);

    async function loadList() {
        state.orders = await apiCall(state.tab === 'unpaid' ? '/cashier/orders/unpaid' : '/cashier/orders/paid', 'GET');
        if (state.tab === 'unpaid') $('#unpaid-count').textContent = state.orders.length;
    }

    async function loadDetail() {
        state.detail = state.selectedId ? await apiCall(`/cashier/orders/${state.selectedId}/summary`, 'GET') : null;
    }

    // ---------------- Ro'yxat ----------------
    function renderCards() {
        page.querySelectorAll('.cashier-toolbar .segmented button').forEach(b => b.classList.toggle('active', b.dataset.tab === state.tab));
        const q = state.query.trim().toLowerCase();
        const list = state.orders.filter(o => !q || String(o.id).includes(q) || String(o.table_no).toLowerCase().includes(q));
        const el = $('#cards');
        if (!list.length) {
            el.innerHTML = `<div style="grid-column:1/-1">${state.orders.length
                ? emptyState('ri-search-line', 'Hech narsa topilmadi')
                : state.tab === 'unpaid'
                    ? emptyState('ri-cup-line', "To'lanmagan hisob yo'q", 'Ofitsiant buyurtmani oshxonaga yuborgach shu yerda paydo bo\'ladi')
                    : emptyState('ri-archive-line', "Yopilgan buyurtma yo'q")}</div>`;
            return;
        }
        el.innerHTML = list.map(o => {
            const pct = o.total_amount ? Math.min(100, Math.round((o.paid_amount / o.total_amount) * 100)) : 0;
            const paid = state.tab === 'paid';
            return `
                <button class="bill-card ${state.selectedId === o.id ? 'active' : ''}" data-order="${o.id}">
                    <div class="bill-card-top">
                        <span class="bill-card-table"><span class="table-badge">${esc(o.table_no)}</span> Stol ${esc(o.table_no)}</span>
                        ${paid ? '<span class="chip chip-success"><i class="ri-check-line"></i>Yopilgan</span>'
                            : o.paid_amount > 0 ? '<span class="chip chip-warning">Qisman</span>'
                            : '<span class="chip chip-neutral">Kutilmoqda</span>'}
                    </div>
                    <div>
                        <div class="bill-card-amount">${money(paid ? o.total_amount : o.remaining_amount)}</div>
                        <div class="muted" style="font-size:.82rem">${paid ? 'Jami' : o.paid_amount > 0 ? `qoldiq · jami ${money(o.total_amount)}` : 'to\'lanishi kerak'}</div>
                    </div>
                    ${!paid && o.paid_amount > 0 ? `<div class="progress"><div style="width:${pct}%"></div></div>` : ''}
                    <div class="bill-card-meta"><span>#${o.id}</span><span>${time(o.submitted_at)}</span></div>
                </button>`;
        }).join('');
    }

    // ---------------- Hisob tafsiloti ----------------
    function renderBill() {
        const el = $('#bill');
        const o = state.detail;
        if (!o) {
            el.innerHTML = `<div style="flex:1;display:grid;place-items:center">${emptyState('ri-bill-line', 'Hisob tanlanmagan', 'Chapdan stolni tanlang')}</div>`;
            return;
        }
        const pending = o.items.filter(i => i.status === 'new');
        const canPay = o.status === 'submitted' && o.remaining_amount > 0;
        const canClose = o.status === 'submitted' && o.remaining_amount === 0 && !pending.length;
        el.innerHTML = `
            <div class="bill-head">
                <button class="btn btn-ghost btn-sm bill-back" id="bill-back"><i class="ri-arrow-left-line"></i> Ro'yxat</button>
                <h3><span class="table-badge" style="background:var(--primary);color:#fff">${esc(o.table_no)}</span> Stol ${esc(o.table_no)}</h3>
                <div class="sub">Buyurtma #${o.id} · ${dateTime(o.submitted_at || o.opened_at)}</div>
            </div>
            <div class="bill-items">
                ${o.items.map(i => `
                    <div class="bill-line ${i.status === 'new' ? 'pending' : ''}">
                        <div>
                            <div class="n">${esc(i.menu_item_name)}${i.variant_name ? ` <span class="muted">· ${esc(i.variant_name)}</span>` : ''}</div>
                            <div class="q">${i.qty} × ${money(i.unit_price, false)} ${i.status === 'new' ? ' · ' + statusChip('new') : ''}</div>
                        </div>
                        <div class="s">${money(i.subtotal)}</div>
                    </div>`).join('')}
                ${pending.length ? `<p class="muted" style="font-size:.82rem;padding:10px 0"><i class="ri-information-line"></i> Xira taomlar hali oshxonaga yuborilmagan — hisobga kirmaydi.</p>` : ''}
            </div>
            <div class="bill-sums">
                <div class="bill-sum"><span>Jami</span><b>${money(o.total_amount)}</b></div>
                <div class="bill-sum paid"><span>To'langan</span><b>${money(o.paid_amount)}</b></div>
                <div class="bill-sum total"><span>${o.status === 'closed' ? 'Yopilgan' : 'Qoldiq'}</span><span>${money(o.status === 'closed' ? o.total_amount : o.remaining_amount)}</span></div>
            </div>
            <div class="bill-actions">
                ${canPay ? `<button class="btn btn-primary btn-lg btn-block" id="pay"><i class="ri-secure-payment-line"></i> To'lov qabul qilish</button>` : ''}
                ${canClose ? `<button class="btn btn-success btn-lg btn-block" id="close"><i class="ri-check-double-line"></i> Buyurtmani yopish</button>` : ''}
                ${o.status === 'submitted' && o.remaining_amount === 0 && pending.length ? `<div class="ticket-note-hint"><i class="ri-error-warning-line" style="color:var(--warning)"></i> Yopishdan oldin ofitsiant yangi taomlarni yuborsin yoki o'chirsin</div>` : ''}
                <button class="btn btn-secondary btn-block" id="print"><i class="ri-printer-line"></i> Chek chiqarish</button>
            </div>`;
    }

    // ---------------- Amallar ----------------
    async function run(fn) {
        if (state.busy) return;
        state.busy = true;
        try { await fn(); } catch { /* toast */ } finally { state.busy = false; }
    }

    // Telefonda ro'yxat va hisob alohida ekranlarda
    function setView(view) {
        $('.cashier-layout').dataset.view = view;
        if (view === 'bill') $('.bill-items')?.scrollTo(0, 0);
    }

    async function select(id) {
        state.selectedId = id;
        setView('bill');
        renderCards();
        await run(async () => { await loadDetail(); renderBill(); });
    }

    function openPayment() {
        const o = state.detail;
        let method = 'cash';
        state.modalOpen = true;
        const { el, close } = openModal({
            title: `<i class="ri-secure-payment-line"></i> To'lov · Stol ${esc(o.table_no)}`,
            size: 'md',
            onClose: () => { state.modalOpen = false; },
            body: `
                <div class="pay-summary"><span>Qoldiq</span><b>${money(o.remaining_amount)}</b></div>
                <div class="input-label" style="margin-bottom:8px">To'lov usuli</div>
                <div class="pay-methods">${METHODS.map(m => `<button class="pay-method ${m.id === method ? 'active' : ''}" data-m="${m.id}"><i class="${m.icon}"></i>${m.label}</button>`).join('')}</div>
                <div class="input-group">
                    <label class="input-label">Summa</label>
                    <input class="input pay-amount" id="p-amount" inputmode="numeric" value="${o.remaining_amount}">
                </div>
                <div class="quick-amounts">
                    <button class="btn btn-secondary btn-sm" data-amt="${o.remaining_amount}">To'liq</button>
                    ${o.remaining_amount >= 2000 ? `<button class="btn btn-secondary btn-sm" data-amt="${Math.round(o.remaining_amount / 2)}">Yarmi</button>` : ''}
                </div>
                <label style="display:flex;gap:8px;align-items:center;margin-bottom:16px;font-size:.92rem" id="p-close-wrap">
                    <input type="checkbox" id="p-close" checked style="accent-color:var(--primary);width:18px;height:18px"> To'liq to'langach buyurtmani yopish va stolni bo'shatish
                </label>
                <button class="btn btn-primary btn-lg btn-block" id="p-submit"></button>`,
        });
        const amountEl = el.querySelector('#p-amount');
        const amount = () => parseInt(String(amountEl.value).replace(/\D/g, ''), 10) || 0;
        const refresh = () => {
            const full = amount() === o.remaining_amount;
            el.querySelector('#p-close-wrap').style.display = full ? '' : 'none';
            el.querySelector('#p-submit').innerHTML = `<i class="ri-check-line"></i> ${money(amount())} qabul qilish`;
        };
        el.querySelectorAll('[data-m]').forEach(b => b.addEventListener('click', () => {
            method = b.dataset.m;
            el.querySelectorAll('[data-m]').forEach(x => x.classList.toggle('active', x === b));
        }));
        el.querySelectorAll('[data-amt]').forEach(b => b.addEventListener('click', () => { amountEl.value = b.dataset.amt; refresh(); }));
        amountEl.addEventListener('input', refresh);
        amountEl.select();
        el.querySelector('#p-submit').addEventListener('click', async () => {
            const value = amount();
            if (value <= 0) { showToast("Summani kiriting", 'error'); return; }
            if (value > o.remaining_amount) { showToast(`Ortiqcha: qoldiq ${money(o.remaining_amount)}`, 'error'); return; }
            const closeAfter = value === o.remaining_amount && el.querySelector('#p-close').checked;
            await run(async () => {
                await apiCall(`/cashier/orders/${o.id}/pay`, 'POST', { amount: value, method });
                close();
                if (closeAfter) {
                    try {
                        await apiCall(`/cashier/orders/${o.id}/close`, 'POST');
                        showToast(`Stol ${o.table_no}: to'landi va yopildi`, 'success');
                        state.selectedId = null;
                        setView('list');
                    } catch { /* masalan yuborilmagan taom bor - xato ko'rsatilgan */ }
                } else {
                    showToast(`${money(value)} qabul qilindi`, 'success');
                }
                await Promise.all([loadList(), loadDetail()]);
                renderCards(); renderBill();
            });
        });
        refresh();
    }

    async function closeOrder() {
        const o = state.detail;
        if (!(await confirmDialog({ title: `Stol ${o.table_no} yopilsinmi?`, text: 'Stol bo\'shatiladi.', confirmText: 'Yopish' }))) return;
        await run(async () => {
            await apiCall(`/cashier/orders/${o.id}/close`, 'POST');
            showToast('Buyurtma yopildi', 'success');
            state.selectedId = null;
            setView('list');
            await Promise.all([loadList(), loadDetail()]);
            renderCards(); renderBill();
        });
    }

    function printReceipt() {
        const o = state.detail;
        const restaurant = store.user?.restaurant?.name || 'Ziyofat';
        const rows = o.items.filter(i => i.status !== 'new').map(i => `
            <tr><td>${esc(i.menu_item_name)}${i.variant_name ? ` (${esc(i.variant_name)})` : ''}<br><small>${i.qty} × ${money(i.unit_price, false)}</small></td>
            <td class="r">${money(i.subtotal, false)}</td></tr>`).join('');
        const html = `<!DOCTYPE html><html><head><meta charset="utf-8"><title>Chek #${o.id}</title>
            <style>body{font-family:'Courier New',monospace;font-size:13px;width:280px;margin:0 auto;padding:12px;color:#000}
            h2{text-align:center;margin:0 0 2px;font-size:18px}.c{text-align:center}.line{border-top:1px dashed #000;margin:8px 0}
            table{width:100%;border-collapse:collapse}td{padding:3px 0;vertical-align:top}.r{text-align:right;white-space:nowrap}
            .t td{font-weight:bold;font-size:15px}small{color:#333}</style></head><body>
            <h2>${esc(restaurant)}</h2><div class="c">Kassa cheki</div><div class="line"></div>
            <div>Sana: ${new Date().toLocaleString('uz-UZ')}</div><div>Buyurtma: #${o.id}</div><div>Stol: ${esc(o.table_no)}</div>
            <div class="line"></div><table>${rows}</table><div class="line"></div>
            <table><tr class="t"><td>JAMI</td><td class="r">${money(o.total_amount)}</td></tr>
            <tr><td>To'langan</td><td class="r">${money(o.paid_amount)}</td></tr>
            ${o.remaining_amount ? `<tr><td>Qoldiq</td><td class="r">${money(o.remaining_amount)}</td></tr>` : ''}</table>
            <div class="line"></div><p class="c">Xaridingiz uchun rahmat!</p>
            <script>window.onload=function(){window.print();setTimeout(function(){window.close()},500)}<\/script></body></html>`;
        const w = window.open('', '_blank', 'width=360,height=640');
        if (!w) { showToast('Chek oynasini ochish uchun popup ruxsatini bering', 'error'); return; }
        w.document.open(); w.document.write(html); w.document.close();
    }

    // ---------------- Hodisalar ----------------
    page.addEventListener('click', (e) => {
        const tab = e.target.closest('.cashier-toolbar .segmented button');
        if (tab) {
            state.tab = tab.dataset.tab;
            state.selectedId = null; state.detail = null; setView('list');
            $('#cards').innerHTML = loading();
            renderBill();
            run(async () => { await loadList(); renderCards(); });
            return;
        }
        const card = e.target.closest('[data-order]');
        if (card) { select(Number(card.dataset.order)); return; }
        if (e.target.closest('#bill-back')) setView('list');
        else if (e.target.closest('#pay')) openPayment();
        else if (e.target.closest('#close')) closeOrder();
        else if (e.target.closest('#print')) printReceipt();
    });
    page.addEventListener('input', (e) => {
        if (e.target.id === 'search') { state.query = e.target.value; renderCards(); }
    });

    page.cleanup = poll(async () => {
        if (state.busy || state.modalOpen || state.tab !== 'unpaid') return;
        try {
            await loadList();
            if (state.selectedId && !state.orders.some(o => o.id === state.selectedId)) { state.selectedId = null; setView('list'); }
            await loadDetail();
            renderCards(); renderBill();
        } catch { /* keyingi safar */ }
    }, 10000);

    try { await loadList(); } catch { /* toast */ }
    renderCards();
    renderBill();
    return page;
}
