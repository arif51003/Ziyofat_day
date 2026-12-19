import { apiCall } from '../api.js';
import { appBar, emptyState, esc, loading, minutesSince, poll } from '../ui.js';

const WARN_MIN = 10;  // shundan keyin chipta sariq
const LATE_MIN = 20;  // shundan keyin qizil

export default async function renderKitchen() {
    const page = document.createElement('div');
    page.className = 'page';
    let items = [];
    let busy = false;

    page.innerHTML = `
        ${appBar({ title: 'Oshxona', icon: 'ri-fire-line' })}
        <div class="page-body">
            <div class="kds-toolbar">
                <div class="kds-stats" id="stats"></div>
                <div class="kds-live"><span class="dot"></span> Jonli · har 5 soniyada yangilanadi</div>
            </div>
            <div class="kds-layout">
                <div id="tickets">${loading('Navbat yuklanmoqda...')}</div>
                <aside class="card kds-ready-panel">
                    <div class="card-header"><h3><i class="ri-checkbox-circle-line" style="color:var(--success)"></i> Tayyor — ofitsiant kutilmoqda</h3></div>
                    <div id="ready"></div>
                </aside>
            </div>
        </div>`;

    const $ = (s) => page.querySelector(s);

    async function load() {
        try {
            items = await apiCall('/kitchen/order-items/queue', 'GET');
            render();
        } catch { /* toast ko'rsatilgan */ }
    }

    function render() {
        const cooking = items.filter(i => i.status === 'sent' || i.status === 'preparing');
        const ready = items.filter(i => i.status === 'ready');

        // Buyurtma (stol) bo'yicha chiptalar, eng eskisi birinchi
        const tickets = new Map();
        cooking.forEach(i => {
            if (!tickets.has(i.order_id)) tickets.set(i.order_id, { order_id: i.order_id, table_no: i.table_no, sent_at: i.sent_at, items: [] });
            const t = tickets.get(i.order_id);
            t.items.push(i);
            if (i.sent_at && (!t.sent_at || i.sent_at < t.sent_at)) t.sent_at = i.sent_at;
        });
        const list = [...tickets.values()].sort((a, b) => String(a.sent_at).localeCompare(String(b.sent_at)));

        const late = list.filter(t => minutesSince(t.sent_at) >= LATE_MIN).length;
        $('#stats').innerHTML = `
            ${stat('ri-inbox-line', 'var(--info)', cooking.filter(i => i.status === 'sent').length, 'Yangi')}
            ${stat('ri-fire-line', 'var(--warning)', cooking.filter(i => i.status === 'preparing').length, 'Pishmoqda')}
            ${stat('ri-checkbox-circle-line', 'var(--success)', ready.length, 'Tayyor')}
            ${late ? stat('ri-alarm-warning-line', 'var(--danger)', late, `${LATE_MIN}+ daqiqa`) : ''}`;

        $('#tickets').innerHTML = list.length
            ? `<div class="kds-grid">${list.map(ticket).join('')}</div>`
            : `<div class="card">${emptyState('ri-restaurant-line', 'Navbat bo\'sh', 'Yangi buyurtmalar shu yerda paydo bo\'ladi')}</div>`;

        $('#ready').innerHTML = ready.length
            ? ready.map(i => `
                <div class="kds-ready-item">
                    <span class="table-badge">${esc(i.table_no)}</span>
                    <div style="flex:1;min-width:0">
                        <div class="kds-item-name">${i.qty}× ${esc(i.menu_item_name)}</div>
                        ${i.variant_name ? `<div class="kds-item-variant">${esc(i.variant_name)}</div>` : ''}
                    </div>
                    <span class="muted num" style="font-size:.82rem">${minutesSince(i.ready_at)} daq</span>
                </div>`).join('')
            : emptyState('ri-check-double-line', 'Hammasi olib ketilgan');
    }

    function stat(icon, color, value, label) {
        return `<div class="kds-stat"><i class="${icon}" style="color:${color}"></i><b>${value}</b><span>${label}</span></div>`;
    }

    function ticket(t) {
        const mins = minutesSince(t.sent_at);
        const level = mins >= LATE_MIN ? 'late' : mins >= WARN_MIN ? 'warn' : '';
        const hasNew = t.items.some(i => i.status === 'sent');
        return `
            <article class="kds-ticket ${level}">
                <div class="kds-ticket-head">
                    <div>
                        <div class="kds-ticket-table">Stol ${esc(t.table_no)}</div>
                        <div class="kds-ticket-sub">Buyurtma #${t.order_id}</div>
                    </div>
                    <div style="display:flex;align-items:center;gap:10px">
                        <span class="kds-timer"><i class="ri-time-line"></i>${mins} daq</span>
                        ${hasNew && t.items.length > 1 ? `<button class="btn btn-secondary btn-sm" data-start-all="${t.order_id}" title="Hammasini boshlash"><i class="ri-play-line"></i> Hammasi</button>` : ''}
                    </div>
                </div>
                ${t.items.map(i => `
                    <div class="kds-item ${i.status}">
                        <div class="kds-qty">${i.qty}</div>
                        <div class="kds-item-body">
                            <div class="kds-item-name">${esc(i.menu_item_name)}</div>
                            ${i.variant_name ? `<div class="kds-item-variant">${esc(i.variant_name)}</div>` : ''}
                            ${i.note ? `<div class="kds-note"><i class="ri-error-warning-line"></i>${esc(i.note)}</div>` : ''}
                        </div>
                        ${i.status === 'sent'
                            ? `<button class="btn btn-secondary btn-sm" data-start="${i.id}"><i class="ri-play-fill"></i> Boshlash</button>`
                            : `<button class="btn btn-success btn-sm" data-ready="${i.id}"><i class="ri-check-line"></i> Tayyor</button>`}
                    </div>`).join('')}
            </article>`;
    }

    async function act(fn) {
        if (busy) return;
        busy = true;
        try { await fn(); await load(); } catch { /* toast */ } finally { busy = false; }
    }

    page.addEventListener('click', (e) => {
        const start = e.target.closest('[data-start]');
        const ready = e.target.closest('[data-ready]');
        const all = e.target.closest('[data-start-all]');
        if (start) act(() => apiCall(`/kitchen/order-items/${start.dataset.start}/start`, 'POST'));
        else if (ready) act(() => apiCall(`/kitchen/order-items/${ready.dataset.ready}/ready`, 'POST'));
        else if (all) {
            const ids = items.filter(i => String(i.order_id) === all.dataset.startAll && i.status === 'sent').map(i => i.id);
            act(() => Promise.all(ids.map(id => apiCall(`/kitchen/order-items/${id}/start`, 'POST'))));
        }
    });

    await load();
    page.cleanup = poll(() => { if (!busy) load(); }, 5000);
    return page;
}
