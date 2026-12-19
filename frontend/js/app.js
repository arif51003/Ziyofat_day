import { store, API_BASE, escapeHtml } from './store.js';
import { openChangePasswordModal } from './password.js';
import { appBar, emptyState } from './ui.js';

// ---- Router ----
const routes = {
    '/login': () => import('./pages/login.js').then(m => m.default()),
    '/register': () => import('./pages/register.js').then(m => m.default()),
    '/activate': () => import('./pages/activate.js').then(m => m.default()),
    '/dashboard': () => renderDashboard(),
};

// Joriy sahifa: undan chiqilganda uning intervallari (avto-yangilash) to'xtatiladi
let currentPage = null;

// Har sahifa yuqori panelidagi "Parol" va "Chiqish" tugmalari
function bindAccountButtons(root) {
    root.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-action]');
        if (!btn) return;
        if (btn.dataset.action === 'password') openChangePasswordModal();
        if (btn.dataset.action === 'logout') {
            store.logout();
            window.dispatchEvent(new CustomEvent('navTo', { detail: '/login' }));
        }
    });
}

async function navigateTo(path) {
    const publicPaths = ['/login', '/register', '/activate'];
    if (!publicPaths.includes(path) && !store.isAuthenticated()) {
        path = '/login';
    } else if (publicPaths.includes(path) && store.isAuthenticated()) {
        path = '/dashboard';
    }

    const appRoot = document.getElementById('app-root');
    if (!appRoot) return;

    currentPage?.cleanup?.();
    currentPage = null;

    appRoot.innerHTML = `<div class="page" style="justify-content:center">${emptyState('ri-loader-4-line spin', 'Yuklanmoqda...')}</div>`;

    const renderer = routes[path] || routes['/login'];
    try {
        const content = await renderer();
        appRoot.innerHTML = '';
        appRoot.appendChild(content);
        currentPage = content;
        if (path === '/dashboard') bindAccountButtons(content);
        if (window.location.pathname !== path) history.pushState(null, '', path);
    } catch (e) {
        console.error('Navigation error:', e);
        appRoot.innerHTML = errorView(e.message);
    }
}

function errorView(message) {
    return `
        <div class="page" style="justify-content:center;align-items:center">
            <div class="card" style="max-width:420px;padding:28px;text-align:center">
                <div class="confirm-icon danger"><i class="ri-error-warning-line"></i></div>
                <h3 style="margin-bottom:6px">Sahifani yuklab bo'lmadi</h3>
                <p class="muted" style="margin-bottom:18px">${escapeHtml(message || '')}</p>
                <button class="btn btn-primary" onclick="location.reload()"><i class="ri-refresh-line"></i> Qayta yuklash</button>
            </div>
        </div>`;
}

window.addEventListener('navTo', (e) => navigateTo(e.detail));

async function initApp() {
    let initialPath = window.location.pathname;
    if (initialPath === '/') initialPath = store.isAuthenticated() ? '/dashboard' : '/login';
    try {
        await navigateTo(initialPath);
    } catch (error) {
        console.error('Init error:', error);
        const appRoot = document.getElementById('app-root');
        if (appRoot) appRoot.innerHTML = errorView('Iltimos sahifani qayta yuklang.');
    }
}

// -----------------------------------------
// Rolga qarab sahifa
// -----------------------------------------
const ROLE_PAGES = {
    waiter: './pages/waiter.js',
    kitchen: './pages/kitchen.js',
    cashier: './pages/cashier.js',
    owner: './pages/admin.js',
    admin: './pages/admin.js',
};

async function renderDashboard() {
    if (store.user?.is_platform_owner) return renderPlatformOwner();

    const role = (store.user?.role || '').toLowerCase();
    const module = ROLE_PAGES[role];
    if (!module) {
        const page = document.createElement('div');
        page.className = 'page';
        page.innerHTML = `${appBar({ title: 'Ziyofat' })}<div class="page-body">${emptyState('ri-user-unfollow-line', 'Rolingiz aniqlanmadi', `Rol: ${role || '—'}. Administratorga murojaat qiling.`)}</div>`;
        return page;
    }
    const render = (await import(module)).default;
    return render();
}

function renderPlatformOwner() {
    const page = document.createElement('div');
    page.className = 'page';
    const url = API_BASE + (store.user.admin_url || '/admin/');
    page.innerHTML = `
        ${appBar({ title: 'Platforma boshqaruvi', icon: 'ri-building-line' })}
        <div class="page-body" style="display:grid;place-items:center">
            <div class="card" style="max-width:460px;padding:32px;text-align:center">
                <div class="confirm-icon"><i class="ri-building-2-line"></i></div>
                <h2 style="margin-bottom:8px">Restoranlar va obunalar</h2>
                <p class="muted" style="margin-bottom:22px">Yangi restoran qo'shish, obunani uzaytirish va restoran egalarini boshqarish platforma panelida.</p>
                <a class="btn btn-primary btn-lg" href="${escapeHtml(url)}"><i class="ri-external-link-line"></i> Platforma paneliga o'tish</a>
            </div>
        </div>`;
    return page;
}

window.addEventListener('popstate', () => navigateTo(window.location.pathname));
window.addEventListener('error', (event) => console.error('Global Error:', event.error));
window.addEventListener('unhandledrejection', (event) => console.error('Unhandled Promise Rejection:', event.reason));

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initApp);
} else {
    initApp();
}
