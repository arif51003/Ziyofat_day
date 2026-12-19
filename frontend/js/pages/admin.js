import { apiCall } from '../api.js';
import { store, API_BASE } from '../store.js';
import { appBar, dateTime, emptyState, esc, initials, loading, money, ROLE_NAMES } from '../ui.js';

const MONTHS = ['yan', 'fev', 'mar', 'apr', 'may', 'iyun', 'iyul', 'avg', 'sen', 'okt', 'noy', 'dek'];

// "2026-08-14" -> "14 avg", "2026-08" -> "avg 2026"
function periodLabel(p, long = false) {
    const [y, m, d] = p.split('-').map(Number);
    if (!d) return `${MONTHS[m - 1]} ${y}`;
    return long ? `${d} ${MONTHS[m - 1]} ${y}` : `${d} ${MONTHS[m - 1]}`;
}

// O'qdagi qisqa yozuv: 1 500 000 -> "1,5 mln"
function compact(n) {
    if (n >= 1e6) return `${(n / 1e6).toLocaleString('uz-UZ', { maximumFractionDigits: 1 })} mln`;
    if (n >= 1e3) return `${Math.round(n / 1e3)} ming`;
    return String(n);
}

function niceStep(max, ticks = 4) {
    const raw = max / ticks;
    const pow = 10 ** Math.floor(Math.log10(raw || 1));
    const f = raw / pow;
    return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * pow;
}

export default async function renderAdmin() {
    const page = document.createElement('div');
    page.className = 'page';
    const isOwner = store.user?.role === 'owner';
    let period = 'daily';
    let days = 30;
    let report = null;

    page.innerHTML = `
        ${appBar({
            title: isOwner ? 'Restoran egasi' : 'Menejer',
            icon: 'ri-dashboard-3-line',
            extra: `<a class="btn btn-secondary btn-sm" href="${API_BASE}/admin/"><i class="ri-settings-3-line"></i><span class="lbl">Boshqaruv paneli</span></a>`,
        })}
        <div class="page-body">
            <div class="dash">
                ${isOwner ? `
                <div class="section-title">
                    <div>
                        <h2>Daromad va foyda</h2>
                        <p>Yopilgan buyurtmalar bo'yicha; foyda taomlarning tan narxidan hisoblangan</p>
                    </div>
                    <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">
                        <div class="segmented" id="period">
                            <button data-p="daily" class="active">Kunlik</button>
                            <button data-p="monthly">Oylik</button>
                        </div>
                        <select class="input" id="days" style="width:auto;height:42px">
                            <option value="7">Oxirgi 7 kun</option>
                            <option value="30" selected>Oxirgi 30 kun</option>
                            <option value="90">Oxirgi 90 kun</option>
                            <option value="365">Oxirgi 1 yil</option>
                        </select>
                    </div>
                </div>
                <div class="kpis" id="kpis"></div>
                <div class="card chart-card">
                    <div class="card-header"><h3>Daromad</h3><span class="muted" id="chart-range" style="font-size:.85rem"></span></div>
                    <div class="card-body" id="chart">${loading()}</div>
                </div>
                <div class="card">
                    <div class="card-header"><h3>Davrlar bo'yicha</h3></div>
                    <div class="table-wrap" id="report-table"></div>
                </div>` : ''}

                <div class="dash-grid">
                    <div class="card">
                        <div class="card-header">
                            <h3>Xodimlar</h3>
                            <a class="btn btn-ghost btn-sm" href="${API_BASE}/admin/user/list"><i class="ri-user-settings-line"></i> Boshqarish</a>
                        </div>
                        <div class="table-wrap" id="staff">${loading()}</div>
                    </div>
                    <div class="card">
                        <div class="card-header">
                            <h3>Qurilmalar</h3>
                            <a class="btn btn-ghost btn-sm" href="${API_BASE}/admin/device/list"><i class="ri-tablet-line"></i> Boshqarish</a>
                        </div>
                        <div class="table-wrap" id="devices">${loading()}</div>
                    </div>
                </div>
            </div>
        </div>
        <div class="chart-tip hidden" id="tip"></div>`;

    const $ = (s) => page.querySelector(s);

    // ---------------- Hisobot ----------------
    function renderKpis() {
        const r = report;
        const avg = r.total_orders ? Math.round(r.total_revenue / r.total_orders) : 0;
        const margin = r.total_revenue ? Math.round((r.total_profit / r.total_revenue) * 100) : 0;
        const kpi = (icon, tone, label, value, sub) => `
            <div class="card kpi">
                <div class="kpi-top"><span>${label}</span><span class="kpi-icon" style="background:var(--${tone}-soft);color:var(--${tone})"><i class="${icon}"></i></span></div>
                <div class="kpi-value">${value}</div>
                <div class="kpi-sub">${sub}</div>
            </div>`;
        $('#kpis').innerHTML = [
            kpi('ri-money-dollar-circle-line', 'primary', 'Daromad', money(r.total_revenue), `${r.total_orders} ta buyurtma`),
            kpi('ri-line-chart-line', 'success', 'Sof foyda', money(r.total_profit), `marja ${margin}%`),
            kpi('ri-shopping-basket-2-line', 'warning', 'Tan narx', money(r.total_cost), 'mahsulot xarajati'),
            kpi('ri-bill-line', 'info', "O'rtacha chek", money(avg), 'bir buyurtmaga'),
        ].join('');
    }

    function renderChart() {
        const wrap = $('#chart');
        const data = report.buckets;
        $('#chart-range').textContent = `${periodLabel(report.from_date.slice(0, 10), true)} — ${periodLabel(report.to_date.slice(0, 10), true)}`;
        if (!data.length || !data.some(b => b.revenue)) {
            wrap.innerHTML = emptyState('ri-bar-chart-2-line', "Bu davrda yopilgan buyurtma yo'q");
            return;
        }

        const W = Math.max(320, wrap.clientWidth - 40);
        const H = window.matchMedia('(max-width: 760px)').matches ? 220 : 280;   // CSS'dagi .chart balandligi bilan bir xil
        const pad = { t: 16, r: 8, b: 28, l: 64 };
        const iw = W - pad.l - pad.r;
        const ih = H - pad.t - pad.b;
        const maxV = Math.max(...data.map(b => b.revenue));
        const step = niceStep(maxV);
        const top = Math.ceil(maxV / step) * step;
        const y = (v) => pad.t + ih - (v / top) * ih;
        const slot = iw / data.length;
        const gap = Math.min(2 + slot * 0.25, 14);   // ustunlar orasida kamida 2px bo'shliq
        const bw = Math.max(2, slot - gap);
        const r = Math.min(4, bw / 2);
        const labelEvery = Math.ceil(data.length / Math.floor(iw / 56));

        let grid = '';
        for (let v = 0; v <= top + 1e-6; v += step) {
            grid += `<line x1="${pad.l}" x2="${W - pad.r}" y1="${y(v)}" y2="${y(v)}" stroke="${v ? '#efe9e3' : '#d6cec5'}"/>
                     <text x="${pad.l - 10}" y="${y(v) + 4}" text-anchor="end" fill="#8f867d" font-size="12">${compact(v)}</text>`;
        }

        const bars = data.map((b, i) => {
            const x = pad.l + i * slot + gap / 2;
            const h = Math.max(0, pad.t + ih - y(b.revenue));
            const by = pad.t + ih - h;
            // Faqat yuqori burchaklar yumaloq, pastki tomoni o'qqa tayangan
            const path = h <= 0 ? '' : h < r
                ? `M${x},${by + h}V${by}H${x + bw}V${by + h}Z`
                : `M${x},${pad.t + ih}V${by + r}Q${x},${by} ${x + r},${by}H${x + bw - r}Q${x + bw},${by} ${x + bw},${by + r}V${pad.t + ih}Z`;
            const label = i % labelEvery === 0
                ? `<text x="${x + bw / 2}" y="${H - 8}" text-anchor="middle" fill="#8f867d" font-size="12">${periodLabel(b.period)}</text>` : '';
            return `<g data-i="${i}">
                <rect x="${pad.l + i * slot}" y="${pad.t}" width="${slot}" height="${ih}" fill="transparent" class="hit"/>
                <path d="${path}" fill="var(--primary)" class="bar"/>
                ${label}</g>`;
        }).join('');

        wrap.innerHTML = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Davrlar bo'yicha daromad">${grid}${bars}</svg>`;

        const tip = $('#tip');
        const svg = wrap.querySelector('svg');
        svg.addEventListener('mousemove', (e) => {
            const g = e.target.closest('g[data-i]');
            svg.querySelectorAll('.bar').forEach(p => p.setAttribute('opacity', g ? '0.45' : '1'));
            if (!g) { tip.classList.add('hidden'); return; }
            g.querySelector('.bar').setAttribute('opacity', '1');
            const b = data[Number(g.dataset.i)];
            tip.innerHTML = `
                <div class="d">${periodLabel(b.period, true)}</div>
                <div class="r"><span>Daromad</span><b>${money(b.revenue)}</b></div>
                <div class="r"><span>Tan narx</span>${money(b.cost)}</div>
                <div class="r"><span>Foyda</span>${money(b.profit)}</div>
                <div class="r"><span>Buyurtmalar</span>${b.orders_count}</div>`;
            tip.classList.remove('hidden');
            const tx = Math.min(e.clientX + 14, window.innerWidth - tip.offsetWidth - 8);
            tip.style.left = `${tx}px`;
            tip.style.top = `${e.clientY - tip.offsetHeight - 12}px`;
        });
        svg.addEventListener('mouseleave', () => {
            tip.classList.add('hidden');
            svg.querySelectorAll('.bar').forEach(p => p.setAttribute('opacity', '1'));
        });
    }

    function renderTable() {
        const rows = [...report.buckets].reverse();
        $('#report-table').innerHTML = rows.length ? `
            <table class="table">
                <thead><tr><th>Davr</th><th class="r">Buyurtmalar</th><th class="r">Daromad</th><th class="r">Tan narx</th><th class="r">Foyda</th></tr></thead>
                <tbody>${rows.map(b => `
                    <tr>
                        <td>${periodLabel(b.period, true)}</td>
                        <td class="r num">${b.orders_count}</td>
                        <td class="r num">${money(b.revenue)}</td>
                        <td class="r num muted">${money(b.cost)}</td>
                        <td class="r num" style="font-weight:600">${money(b.profit)}</td>
                    </tr>`).join('')}
                </tbody>
            </table>` : emptyState('ri-file-chart-line', "Ma'lumot yo'q");
    }

    async function loadReport() {
        $('#chart').innerHTML = loading('Hisobot yuklanmoqda...');
        try {
            report = await apiCall(`/reports/revenue?period=${period}&days=${days}`, 'GET');
            renderKpis(); renderChart(); renderTable();
        } catch {
            $('#chart').innerHTML = emptyState('ri-error-warning-line', "Hisobotni yuklab bo'lmadi");
        }
    }

    // ---------------- Xodimlar va qurilmalar ----------------
    async function loadStaff() {
        try {
            const data = await apiCall('/reports/staff-activity?days=30', 'GET');
            $('#staff').innerHTML = `
                <table class="table">
                    <thead><tr><th>Xodim</th><th>Rol</th><th>Oxirgi kirish</th><th>Holat</th></tr></thead>
                    <tbody>${data.staff.map(u => `
                        <tr class="${u.stale ? 'stale' : ''}">
                            <td><div class="person"><span class="avatar">${esc(initials(u.full_name || u.username))}</span>
                                <div><div class="n">${esc(u.full_name || u.username)}</div><div class="u">@${esc(u.username)}</div></div></div></td>
                            <td>${esc(ROLE_NAMES[u.role] || u.role)}</td>
                            <td class="num">${u.last_login_at ? dateTime(u.last_login_at) : '<span class="muted">hech qachon</span>'}</td>
                            <td>${!u.is_active ? '<span class="chip chip-muted">Faol emas</span>'
                                : u.stale ? '<span class="chip chip-warning"><i class="ri-alarm-warning-line"></i>30+ kun kirmagan</span>'
                                : '<span class="chip chip-success">Faol</span>'}</td>
                        </tr>`).join('')}
                    </tbody>
                </table>`;
            $('#devices').innerHTML = data.devices.length ? `
                <table class="table">
                    <thead><tr><th>Qurilma</th><th>Oxirgi ishlatilgan</th><th>Holat</th></tr></thead>
                    <tbody>${data.devices.map(d => `
                        <tr>
                            <td><div class="person"><span class="avatar" style="background:var(--surface-3);color:var(--text-2)"><i class="ri-tablet-line"></i></span>
                                <div><div class="n">${esc(d.name)}</div><div class="u">${dateTime(d.created_at)} dan</div></div></div></td>
                            <td class="num">${d.last_used_at ? dateTime(d.last_used_at) : '<span class="muted">—</span>'}</td>
                            <td>${d.is_active ? '<span class="chip chip-success">Faol</span>' : '<span class="chip chip-muted">O\'chirilgan</span>'}</td>
                        </tr>`).join('')}
                    </tbody>
                </table>` : emptyState('ri-tablet-line', "Qurilma yo'q", 'Boshqaruv panelida qurilma qo\'shing');
        } catch {
            $('#staff').innerHTML = emptyState('ri-error-warning-line', "Yuklab bo'lmadi");
            $('#devices').innerHTML = '';
        }
    }

    // ---------------- Hodisalar ----------------
    if (isOwner) {
        $('#period').addEventListener('click', (e) => {
            const b = e.target.closest('button[data-p]');
            if (!b || b.dataset.p === period) return;
            period = b.dataset.p;
            $('#period').querySelectorAll('button').forEach(x => x.classList.toggle('active', x === b));
            loadReport();
        });
        $('#days').addEventListener('change', (e) => { days = Number(e.target.value); loadReport(); });
        let resizeTimer;
        const onResize = () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(() => report && renderChart(), 150); };
        window.addEventListener('resize', onResize);
        page.cleanup = () => window.removeEventListener('resize', onResize);
        requestAnimationFrame(loadReport);   // grafik kengligi o'lchanishi uchun sahifa DOM'ga qo'shilgach
    }
    loadStaff();
    return page;
}
