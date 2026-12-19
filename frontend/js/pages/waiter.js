import { apiCall, showToast } from '../api.js';
import {
    appBar, confirmDialog, dishImage, emptyState, esc, loading, money, openModal, poll,
    statusChip, time,
} from '../ui.js';

const byTableNo = (a, b) => String(a.table_no).localeCompare(String(b.table_no), undefined, { numeric: true });

export default async function renderWaiter() {
    const page = document.createElement('div');
    page.className = 'page';

    const state = {
        menu: [],            // kategoriyalar -> taomlar
        dishes: new Map(),   // id -> taom (+ category)
        orders: [],          // mening faol buyurtmalarim
        tables: [],          // bo'sh stollar
        current: null,       // tanlangan buyurtma (to'liq)
        sideTab: 'orders',
        category: 'all',
        menuQuery: '',
        orderQuery: '',
        busy: false,
        modalOpen: false,
        view: 'side',        // telefonda ko'rinadigan bo'lim: side | menu | ticket
    };

    page.innerHTML = `
        ${appBar({ title: 'Ofitsiant', icon: 'ri-service-line' })}
        <div class="waiter-layout" data-view="side">
            <aside class="waiter-side">
                <div class="segmented" role="tablist">
                    <button data-tab="orders" class="active"><i class="ri-file-list-3-line"></i> Buyurtmalar <span class="count-badge" id="orders-count">0</span></button>
                    <button data-tab="tables"><i class="ri-layout-grid-line"></i> Stollar</button>
                </div>
                <div class="side-search" id="side-search">
                    <label class="search"><i class="ri-search-line"></i><input class="input" id="order-search" placeholder="Stol, raqam yoki taom"></label>
                </div>
                <div class="side-scroll" id="side-list">${loading()}</div>
            </aside>
            <section class="waiter-main" id="main"></section>
            <aside class="ticket" id="ticket"></aside>
        </div>
        <nav class="mobile-nav" id="mnav"></nav>`;

    const $ = (sel) => page.querySelector(sel);

    // ------------------------------------------------------------------
    // Ma'lumot
    // ------------------------------------------------------------------
    async function loadMenu() {
        state.menu = await apiCall('/waiter/menu', 'GET');
        state.dishes.clear();
        state.menu.forEach(cat => cat.items.forEach(item => state.dishes.set(item.id, { ...item, category: cat.name })));
    }

    async function loadOrders() {
        state.orders = await apiCall('/waiter/orders/my-active', 'GET');
    }

    async function loadTables() {
        state.tables = (await apiCall('/waiter/tables/free', 'GET')).sort(byTableNo);
    }

    async function reloadCurrent() {
        if (!state.current) return;
        state.current = await apiCall(`/waiter/orders/${state.current.id}`, 'GET');
        const i = state.orders.findIndex(o => o.id === state.current.id);
        if (i >= 0) state.orders[i] = state.current;
    }

    // ------------------------------------------------------------------
    // Chap panel: buyurtmalar / bo'sh stollar
    // ------------------------------------------------------------------
    function renderSide() {
        $('#orders-count').textContent = state.orders.length;
        page.querySelectorAll('.waiter-side .segmented button').forEach(b => b.classList.toggle('active', b.dataset.tab === state.sideTab));
        $('#side-search').classList.toggle('hidden', state.sideTab !== 'orders');
        const list = $('#side-list');

        if (state.sideTab === 'tables') {
            list.innerHTML = state.tables.length
                ? `<div class="tables-grid">${state.tables.map(tableCard).join('')}</div>`
                : emptyState('ri-restaurant-2-line', "Bo'sh stol yo'q", 'Barcha stollar band');
            return;
        }

        const q = state.orderQuery.toLowerCase();
        const orders = state.orders.filter(o => !q
            || String(o.id).includes(q)
            || String(o.table_no).toLowerCase().includes(q)
            || o.items.some(i => (i.menu_item_name || '').toLowerCase().includes(q)));

        if (!orders.length) {
            list.innerHTML = state.orders.length
                ? emptyState('ri-search-line', 'Hech narsa topilmadi')
                : emptyState('ri-file-list-3-line', "Faol buyurtma yo'q", '"Stollar" bo\'limidan stol tanlab, yangi buyurtma oching');
            return;
        }
        list.innerHTML = orders.map(orderTile).join('');
    }

    function orderTile(o) {
        const ready = o.items.filter(i => i.status === 'ready').length;
        const fresh = o.items.filter(i => i.status === 'new').length;
        const status = o.status === 'open'
            ? '<span class="chip chip-warning"><i class="ri-edit-line"></i>Yozilmoqda</span>'
            : fresh ? `<span class="chip chip-warning"><i class="ri-add-line"></i>${fresh} ta yangi</span>`
            : '<span class="chip chip-info"><i class="ri-send-plane-line"></i>Yuborilgan</span>';
        return `
            <button class="order-tile ${state.current?.id === o.id ? 'active' : ''}" data-order="${o.id}">
                <div class="order-tile-top">
                    <span class="order-tile-table"><span class="table-badge">${esc(o.table_no)}</span> Stol ${esc(o.table_no)}</span>
                    ${status}
                </div>
                <div class="order-tile-meta">
                    <span>#${o.id} · ${time(o.opened_at)} · ${o.items.length} ta taom</span>
                    <b>${money(o.total_amount)}</b>
                </div>
                ${ready ? `<div class="alert"><i class="ri-notification-3-fill"></i> ${ready} ta taom tayyor — olib boring</div>` : ''}
            </button>`;
    }

    function tableCard(t) {
        return `
            <button class="table-card" data-table="${t.id}" data-table-no="${esc(t.table_no)}" title="Stol ${esc(t.table_no)} — yangi buyurtma">
                <span class="table-no">${esc(t.table_no)}</span>
                <span class="table-cap"><i class="ri-user-line"></i>${t.capacity} kishi</span>
            </button>`;
    }

    // ------------------------------------------------------------------
    // O'rta qism: stol tanlash yoki menyu
    // ------------------------------------------------------------------
    function renderMain() {
        const main = $('#main');
        if (!state.current) {
            main.innerHTML = `
                <div class="waiter-start">
                    <div class="hero-note">
                        <div class="empty-icon"><i class="ri-restaurant-2-line"></i></div>
                        <div>
                            <h2>Yangi buyurtma</h2>
                            <p class="muted">Mijoz o'tirgan stolni tanlang yoki chapdan faol buyurtmani oching</p>
                        </div>
                    </div>
                    ${state.tables.length
                        ? `<div class="tables-grid big">${state.tables.map(tableCard).join('')}</div>`
                        : emptyState('ri-restaurant-2-line', "Hozir bo'sh stol yo'q")}
                </div>`;
            return;
        }

        if (!main.querySelector('.menu-scroll')) {
            main.innerHTML = `
                <div class="menu-toolbar">
                    <label class="search"><i class="ri-search-line"></i><input class="input" id="menu-search" placeholder="Taom qidirish..." value="${esc(state.menuQuery)}"></label>
                    <div class="chip-row" id="cat-chips"></div>
                </div>
                <div class="menu-scroll" id="menu-scroll"></div>`;
        }
        renderMenu();
    }

    function renderMenu() {
        const chips = $('#cat-chips');
        if (!chips) return;
        chips.innerHTML = [{ id: 'all', name: 'Hammasi' }, ...state.menu]
            .map(c => `<button class="chip-btn ${String(state.category) === String(c.id) ? 'active' : ''}" data-cat="${c.id}">${esc(c.name)}</button>`)
            .join('');

        // Joriy buyurtmadagi (hali yuborilmagan) taomlar soni - kartada belgi
        const inOrder = {};
        (state.current?.items || []).filter(i => i.status === 'new')
            .forEach(i => { inOrder[i.menu_item_id] = (inOrder[i.menu_item_id] || 0) + i.qty; });

        const q = state.menuQuery.trim().toLowerCase();
        const sections = state.menu
            .filter(c => state.category === 'all' || String(c.id) === String(state.category))
            .map(c => ({ ...c, items: c.items.filter(i => !q || i.name.toLowerCase().includes(q)) }))
            .filter(c => c.items.length);

        $('#menu-scroll').innerHTML = sections.length
            ? sections.map(c => `
                <section class="menu-section">
                    ${state.category === 'all' ? `<h3>${esc(c.name)}</h3>` : ''}
                    <div class="menu-grid">${c.items.map(item => dishCard(item, c.name, inOrder[item.id])).join('')}</div>
                </section>`).join('')
            : emptyState('ri-search-line', 'Taom topilmadi', 'Boshqa nom bilan qidirib ko\'ring');
    }

    function dishCard(item, category, qty) {
        return `
            <button class="dish-card" data-dish="${item.id}">
                ${qty ? `<span class="dish-qty-badge">${qty}</span>` : ''}
                <div class="dish-img">${dishImage(item.img_url, item.name, category)}</div>
                <div class="dish-info">
                    <div class="dish-name">${esc(item.name)}</div>
                    ${item.variants.length ? `<div class="dish-variant-hint">${item.variants.length + 1} xil variant</div>` : ''}
                    <div class="dish-bottom">
                        <span class="dish-price">${money(item.base_price)}</span>
                        <span class="dish-add"><i class="ri-add-line"></i></span>
                    </div>
                </div>
            </button>`;
    }

    // ------------------------------------------------------------------
    // O'ng panel: buyurtma cheki
    // ------------------------------------------------------------------
    function renderTicket() {
        renderNav();
        const el = $('#ticket');
        const o = state.current;
        if (!o) {
            el.innerHTML = `<div class="ticket-empty">${emptyState('ri-file-paper-2-line', 'Buyurtma tanlanmagan', 'Taomlar shu yerda ko\'rinadi')}</div>`;
            return;
        }

        const items = [...o.items].sort((a, b) => a.id - b.id);
        const fresh = items.filter(i => i.status === 'new');
        const isOpen = o.status === 'open';

        el.innerHTML = `
            <div class="ticket-head">
                <div>
                    <h3><span class="table-badge" style="background:var(--primary);color:#fff">${esc(o.table_no)}</span> Stol ${esc(o.table_no)}</h3>
                    <div class="sub">Buyurtma #${o.id} · ${time(o.opened_at)} da ochilgan</div>
                </div>
                <button class="icon-btn" id="ticket-close" title="Yopish"><i class="ri-close-line"></i></button>
            </div>
            <div class="ticket-items">
                ${items.length ? items.map(ticketItem).join('') : emptyState('ri-shopping-basket-2-line', "Hali taom qo'shilmagan", 'Menyudan taomni bosing')}
            </div>
            <div class="ticket-foot">
                <div class="ticket-total"><span>Jami</span><b>${money(o.total_amount)}</b></div>
                ${fresh.length ? `
                    <div class="btn-row">
                        ${isOpen ? '<button class="btn btn-secondary" id="cancel-order" style="flex:0 0 auto"><i class="ri-delete-bin-6-line"></i></button>' : ''}
                        <button class="btn btn-primary btn-lg" id="submit-order"><i class="ri-send-plane-fill"></i> Oshxonaga yuborish · ${fresh.reduce((s, i) => s + i.qty, 0)} ta</button>
                    </div>`
                : isOpen ? `
                    <div class="ticket-note-hint"><i class="ri-information-line"></i> Menyudan taom qo'shing</div>
                    <button class="btn btn-secondary" id="cancel-order"><i class="ri-close-circle-line"></i> Buyurtmani bekor qilish</button>`
                : `<div class="ticket-note-hint"><i class="ri-checkbox-circle-line" style="color:var(--success)"></i> Hammasi oshxonaga yuborilgan. Qo'shimcha taom qo'shish mumkin.</div>`}
            </div>`;
    }

    function ticketItem(i) {
        const dish = state.dishes.get(i.menu_item_id);
        const editable = i.status === 'new';
        return `
            <div class="ticket-item" data-item="${i.id}">
                <div class="ticket-thumb">${dishImage(dish?.img_url, i.menu_item_name, dish?.category)}</div>
                <div>
                    <div class="ticket-line">
                        <div>
                            <div class="ticket-name">${esc(i.menu_item_name)}</div>
                            ${i.variant_name ? `<div class="ticket-variant">${esc(i.variant_name)}</div>` : ''}
                        </div>
                        <div class="ticket-sum">${money(i.subtotal)}</div>
                    </div>
                    ${i.note ? `<div class="ticket-note"><i class="ri-chat-1-line"></i>${esc(i.note)}</div>` : ''}
                    <div class="ticket-controls">
                        ${editable ? `
                            <div class="stepper">
                                <button data-act="dec" aria-label="Kamaytirish"><i class="ri-subtract-line"></i></button>
                                <span>${i.qty}</span>
                                <button data-act="inc" aria-label="Ko'paytirish"><i class="ri-add-line"></i></button>
                            </div>
                            <div style="display:flex;gap:6px">
                                <button class="btn btn-ghost btn-sm" data-act="note" title="Izoh"><i class="ri-chat-1-line"></i></button>
                                <button class="btn btn-ghost btn-sm" data-act="del" title="O'chirish" style="color:var(--danger)"><i class="ri-delete-bin-6-line"></i></button>
                            </div>`
                        : `
                            <span class="ticket-unit">${i.qty} × ${money(i.unit_price, false)}</span>
                            ${i.status === 'ready'
                                ? '<button class="btn btn-success btn-sm" data-act="serve"><i class="ri-check-line"></i> Berildi</button>'
                                : statusChip(i.status)}`}
                    </div>
                </div>
            </div>`;
    }

    // Telefonda: pastki navigatsiya va qaysi bo'lim ko'rinishi
    function setView(view) {
        state.view = view;
        $('.waiter-layout').dataset.view = view;
        renderNav();
        page.querySelector(view === 'menu' ? '#menu-scroll' : view === 'ticket' ? '.ticket-items' : '#side-list')?.scrollTo?.(0, 0);
    }

    function renderNav() {
        const o = state.current;
        const fresh = (o?.items || []).filter(i => i.status === 'new').reduce((n, i) => n + i.qty, 0);
        const ready = state.orders.reduce((n, x) => n + x.items.filter(i => i.status === 'ready').length, 0);
        const btn = (view, icon, label, extra = '', disabled = false) => `
            <button data-view-btn="${view}" class="${state.view === view ? 'active' : ''}" ${disabled ? 'disabled' : ''}>
                <span class="mnav-icon"><i class="${icon}"></i>${extra}</span><span>${label}</span>
            </button>`;
        $('#mnav').innerHTML = `
            ${btn('side', 'ri-file-list-3-line', 'Buyurtmalar', ready ? `<span class="count-badge success">${ready}</span>` : '')}
            ${btn('menu', 'ri-restaurant-2-line', o ? `Menyu · ${esc(o.table_no)}` : 'Menyu', '', !o)}
            ${btn('ticket', 'ri-file-paper-2-line', o ? money(o.total_amount, false) : 'Chek', fresh ? `<span class="count-badge">${fresh}</span>` : '', !o)}`;
    }

    function renderAll() {
        renderSide();
        renderMain();
        renderTicket();
        renderNav();
    }

    // ------------------------------------------------------------------
    // Amallar
    // ------------------------------------------------------------------
    async function run(fn) {
        if (state.busy) return;
        state.busy = true;
        try { await fn(); } catch { /* apiCall xatoni toast bilan ko'rsatgan */ } finally { state.busy = false; }
    }

    async function selectOrder(id) {
        const o = state.orders.find(x => x.id === id);
        if (!o) return;
        state.current = o;
        state.view = 'ticket';
        $('.waiter-layout').dataset.view = 'ticket';
        renderAll();
        await run(async () => { await reloadCurrent(); renderSide(); renderMenu(); renderTicket(); });
    }

    async function openTable(tableId, tableNo) {
        await run(async () => {
            const created = await apiCall('/waiter/orders/open', 'POST', { table_id: tableId });
            showToast(`Stol ${tableNo} uchun buyurtma ochildi`, 'success');
            await Promise.all([loadOrders(), loadTables()]);
            state.current = state.orders.find(o => o.id === created.id) || null;
            state.sideTab = 'orders';
            state.category = 'all';
            state.menuQuery = '';
            await reloadCurrent();
            state.view = 'menu';
            $('.waiter-layout').dataset.view = 'menu';
            renderAll();
        });
    }

    function closeTicket() {
        state.current = null;
        setView('side');
        renderAll();
    }

    async function addDish(dishId, { qty = 1, variantId = null, note = null } = {}) {
        const o = state.current;
        if (!o) return;
        await run(async () => {
            // Shu taom (variant va izohsiz) allaqachon yangi holatda bo'lsa - miqdorini oshiramiz
            const same = !variantId && !note && o.items.find(i => i.status === 'new' && i.menu_item_id === dishId && !i.variant_id && !i.note);
            if (same) {
                await apiCall(`/waiter/orders/${o.id}/items/${same.id}`, 'PATCH', { qty: same.qty + qty });
            } else {
                await apiCall(`/waiter/orders/${o.id}/items`, 'POST', { menu_item_id: dishId, qty, variant_id: variantId, note });
            }
            await reloadCurrent();
            renderSide(); renderMenu(); renderTicket();
            page.querySelector('[data-view-btn="ticket"]')?.classList.add('bump');
        });
    }

    function openDishModal(dish) {
        const options = [{ id: '', name: 'Oddiy', price_delta: 0 }, ...dish.variants];
        let qty = 1;
        state.modalOpen = true;
        const { el, close } = openModal({
            size: 'md',
            onClose: () => { state.modalOpen = false; },
            body: `
                <div class="add-dish-img">${dishImage(dish.img_url, dish.name, dish.category)}</div>
                <div class="add-dish-head"><h3>${esc(dish.name)}</h3><button class="icon-btn" data-close style="border:0"><i class="ri-close-line"></i></button></div>
                ${dish.description ? `<p class="add-dish-desc">${esc(dish.description)}</p>` : ''}
                ${dish.variants.length ? `
                    <div class="input-label" style="margin-bottom:8px">Variant</div>
                    <div class="variant-list">
                        ${options.map((v, idx) => `
                            <label class="variant-opt">
                                <span class="l"><input type="radio" name="variant" value="${v.id}" ${idx === 0 ? 'checked' : ''}> ${esc(v.name)}</span>
                                <span class="p">${money(dish.base_price + v.price_delta)}</span>
                            </label>`).join('')}
                    </div>` : ''}
                <div class="qty-row">
                    <span class="input-label">Miqdor</span>
                    <div class="stepper stepper-lg"><button data-q="-1"><i class="ri-subtract-line"></i></button><span id="m-qty">1</span><button data-q="1"><i class="ri-add-line"></i></button></div>
                </div>
                <div class="input-group">
                    <label class="input-label">Izoh oshpazga (ixtiyoriy)</label>
                    <input class="input" id="m-note" maxlength="200" placeholder="Masalan: achchiq bo'lmasin">
                </div>
                <button class="btn btn-primary btn-lg btn-block" id="m-add"></button>`,
        });

        const priceNow = () => {
            const v = options.find(x => String(x.id) === String(el.querySelector('input[name=variant]:checked')?.value ?? ''));
            return (dish.base_price + (v?.price_delta || 0)) * qty;
        };
        const refresh = () => {
            el.querySelector('#m-qty').textContent = qty;
            el.querySelector('#m-add').innerHTML = `<i class="ri-add-line"></i> Qo'shish · ${money(priceNow())}`;
        };
        el.querySelectorAll('[data-q]').forEach(b => b.addEventListener('click', () => { qty = Math.max(1, qty + Number(b.dataset.q)); refresh(); }));
        el.querySelectorAll('input[name=variant]').forEach(r => r.addEventListener('change', refresh));
        el.querySelector('#m-add').addEventListener('click', async () => {
            const variantId = el.querySelector('input[name=variant]:checked')?.value;
            const note = el.querySelector('#m-note').value.trim() || null;
            close();
            await addDish(dish.id, { qty, variantId: variantId ? Number(variantId) : null, note });
        });
        refresh();
    }

    async function itemAction(itemId, act) {
        const o = state.current;
        const item = o?.items.find(i => i.id === itemId);
        if (!item) return;

        if (act === 'note') {
            state.modalOpen = true;
            const { el, close } = openModal({
                title: '<i class="ri-chat-1-line"></i> Izoh oshpazga',
                size: 'sm',
                onClose: () => { state.modalOpen = false; },
                body: `
                    <p class="muted" style="margin-bottom:12px">${esc(item.menu_item_name)}</p>
                    <input class="input" id="n-text" maxlength="200" value="${esc(item.note || '')}" placeholder="Masalan: piyozsiz">
                    <div class="btn-row" style="margin-top:16px"><button class="btn btn-secondary" data-close>Bekor</button><button class="btn btn-primary" id="n-save">Saqlash</button></div>`,
            });
            const input = el.querySelector('#n-text');
            input.focus();
            el.querySelector('#n-save').addEventListener('click', async () => {
                const note = input.value.trim() || null;
                close();
                await run(async () => {
                    await apiCall(`/waiter/orders/${o.id}/items/${itemId}`, 'PATCH', { note });
                    await reloadCurrent(); renderTicket();
                });
            });
            return;
        }

        if (act === 'del' || (act === 'dec' && item.qty <= 1)) {
            if (act === 'del' && !(await confirmDialog({ title: `${item.menu_item_name} o'chirilsinmi?`, confirmText: "O'chirish", danger: true }))) return;
            await run(async () => {
                await apiCall(`/waiter/orders/${o.id}/items/${itemId}`, 'DELETE');
                await reloadCurrent(); renderSide(); renderMenu(); renderTicket();
            });
            return;
        }

        await run(async () => {
            if (act === 'inc' || act === 'dec') {
                await apiCall(`/waiter/orders/${o.id}/items/${itemId}`, 'PATCH', { qty: item.qty + (act === 'inc' ? 1 : -1) });
            } else if (act === 'serve') {
                await apiCall(`/waiter/orders/${o.id}/items/${itemId}/serve`, 'POST');
                showToast(`${item.menu_item_name} mijozga berildi`, 'success');
            }
            await reloadCurrent(); renderSide(); renderMenu(); renderTicket();
        });
    }

    async function submitOrder() {
        const o = state.current;
        await run(async () => {
            await apiCall(`/waiter/orders/${o.id}/submit`, 'POST', {});
            showToast(`Stol ${o.table_no}: buyurtma oshxonaga yuborildi`, 'success');
            await loadOrders();
            await reloadCurrent();
            renderAll();
        });
    }

    async function cancelOrder() {
        const o = state.current;
        const ok = await confirmDialog({
            title: 'Buyurtma bekor qilinsinmi?',
            text: `Stol ${o.table_no} bo'shatiladi. Bu amalni qaytarib bo'lmaydi.`,
            confirmText: 'Bekor qilish',
            danger: true,
        });
        if (!ok) return;
        await run(async () => {
            await apiCall(`/waiter/orders/${o.id}/cancel`, 'POST');
            showToast('Buyurtma bekor qilindi', 'success');
            state.current = null;
            setView('side');
            await Promise.all([loadOrders(), loadTables()]);
            renderAll();
        });
    }

    // ------------------------------------------------------------------
    // Hodisalar
    // ------------------------------------------------------------------
    page.addEventListener('click', (e) => {
        const viewBtn = e.target.closest('[data-view-btn]');
        if (viewBtn) { setView(viewBtn.dataset.viewBtn); return; }

        const tab = e.target.closest('.waiter-side .segmented button');
        if (tab) { state.sideTab = tab.dataset.tab; renderSide(); return; }

        const tile = e.target.closest('[data-order]');
        if (tile) { selectOrder(Number(tile.dataset.order)); return; }

        const table = e.target.closest('[data-table]');
        if (table) { openTable(Number(table.dataset.table), table.dataset.tableNo); return; }

        const cat = e.target.closest('[data-cat]');
        if (cat) { state.category = cat.dataset.cat; renderMenu(); $('#menu-scroll').scrollTop = 0; return; }

        const dishEl = e.target.closest('[data-dish]');
        if (dishEl) {
            const dish = state.dishes.get(Number(dishEl.dataset.dish));
            if (dish.variants.length) openDishModal(dish);
            else addDish(dish.id);
            return;
        }

        const act = e.target.closest('[data-act]');
        if (act) { itemAction(Number(act.closest('[data-item]').dataset.item), act.dataset.act); return; }

        if (e.target.closest('#submit-order')) submitOrder();
        else if (e.target.closest('#cancel-order')) cancelOrder();
        else if (e.target.closest('#ticket-close')) closeTicket();
    });

    page.addEventListener('contextmenu', (e) => {
        // Taomni uzoq bosish / o'ng tugma - variant va izoh bilan qo'shish oynasi
        const dishEl = e.target.closest('[data-dish]');
        if (!dishEl) return;
        e.preventDefault();
        openDishModal(state.dishes.get(Number(dishEl.dataset.dish)));
    });

    page.addEventListener('input', (e) => {
        if (e.target.id === 'menu-search') { state.menuQuery = e.target.value; renderMenu(); }
        if (e.target.id === 'order-search') { state.orderQuery = e.target.value; renderSide(); }
    });

    // Oshxona taomni tayyor qilsa ofitsiant darhol ko'rsin
    const stopPolling = poll(async () => {
        if (state.busy || state.modalOpen) return;
        try {
            await Promise.all([loadOrders(), loadTables()]);
            if (state.current) {
                const fresh = state.orders.find(o => o.id === state.current.id);
                if (!fresh) { state.current = null; setView('side'); } else state.current = fresh;
            }
            renderSide();
            renderTicket();
            if (!state.current) renderMain();
        } catch { /* keyingi safar */ }
    }, 10000);
    page.cleanup = stopPolling;

    // ------------------------------------------------------------------
    try {
        await Promise.all([loadMenu(), loadOrders(), loadTables()]);
    } catch { /* toast ko'rsatilgan */ }
    renderAll();

    return page;
}
