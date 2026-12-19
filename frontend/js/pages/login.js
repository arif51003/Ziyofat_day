import { store, showToast, escapeHtml as esc } from '../store.js';
import { apiCall } from '../api.js';

function userFromResponse(u) {
    return {
        id: u.id,
        username: u.username,
        role: u.role,
        first_name: u.first_name,
        last_name: u.last_name,
        is_admin: u.is_admin,
        is_platform_owner: u.is_platform_owner,
        restaurant: u.restaurant,
        admin_url: u.admin_url,
    };
}

export default async function renderLogin() {
    const container = document.createElement('div');
    container.className = 'login-view';

    // Qurilma faollashtirilgan bo'lsa, u hali ham faolligini va restoran nomini tekshiramiz
    if (store.deviceToken) {
        try {
            const info = await apiCall('/auth/device/info', 'GET');
            store.updateDeviceInfo(info);
        } catch (err) {
            // 401 bo'lsa apiCall tokenni allaqachon o'chirgan (admin qurilmani faolsizlantirgan)
        }
    }

    const device = store.deviceToken ? store.device : null;

    let allowRegistration = false;
    if (!device) {
        try {
            allowRegistration = (await apiCall('/auth/public-config', 'GET')).allow_registration;
        } catch (err) { /* ko'rsatmaymiz */ }
    }

    const deviceBanner = device
        ? `
            <div style="background: var(--c-primary-alpha, rgba(99,102,241,0.1)); border-radius: 8px; padding: 12px; margin-bottom: 20px; text-align: left;">
                <div style="font-weight: 600; font-size: 1.05rem;"><i class="ri-store-2-line"></i> ${esc(device.restaurant?.name)}</div>
                <div style="color: var(--text-muted); font-size: 0.85rem; margin-top: 2px;"><i class="ri-tablet-line"></i> ${esc(device.name)}</div>
            </div>`
        : `
            <div style="background: rgba(245,158,11,0.1); border-radius: 8px; padding: 12px; margin-bottom: 20px; text-align: left; font-size: 0.9rem;">
                <div style="font-weight: 600; color: var(--c-warning);"><i class="ri-error-warning-line"></i> Bu qurilma faollashtirilmagan</div>
                <div style="color: var(--text-muted); margin-top: 4px;">Xodimlar (ofitsiant, oshxona, kassa) faqat faollashtirilgan qurilmadan kira oladi. Bu yerda faqat admin restoran kodi bilan kira oladi.</div>
                <button type="button" class="btn btn-primary" id="go-activate-btn" style="margin-top: 10px; width: 100%;">
                    <i class="ri-shield-keyhole-line"></i> Qurilmani faollashtirish
                </button>
            </div>`;

    const codeField = device
        ? ''
        : `
                <div class="input-group" style="text-align: left;">
                    <label class="input-label">Restoran kodi (faqat admin)</label>
                    <input type="text" id="restaurant_code" name="restaurant_code" class="input-field" placeholder="masalan: ziyofat" autocapitalize="off">
                    <small style="color: var(--text-muted);">Platforma egasi bo'sh qoldiradi</small>
                </div>`;

    container.innerHTML = `
        <div class="login-card glass">
            <div class="brand-icon">
                <i class="ri-restaurant-2-fill"></i>
            </div>
            <h1 class="login-title">Tizimga kirish</h1>
            <p class="login-subtitle">Ziyofat-day boshqaruv paneli</p>

            ${deviceBanner}

            <form id="login-form">
                ${codeField}

                <div class="input-group" style="text-align: left;">
                    <label class="input-label">Login (Username)</label>
                    <input type="text" id="username" name="username" class="input-field" placeholder="login" autocapitalize="off" required>
                </div>

                <div class="input-group" style="text-align: left; margin-bottom: 32px;">
                    <label class="input-label">Parol (Password)</label>
                    <input type="password" id="password" name="password" class="input-field" placeholder="••••••••" required>
                </div>

                <button type="submit" class="btn btn-primary btn-block" id="submit-btn">
                    Tizimga kirish <i class="ri-arrow-right-line"></i>
                </button>
            </form>

            <p style="margin-top: 20px; text-align: center; font-size: 0.9rem;">
                ${device
                    ? `<a href="#" id="forget-device-link" style="color: var(--text-muted);">Bu qurilmani boshqa restoranga o'tkazish</a>`
                    : allowRegistration
                        ? `Restoraningiz yo'qmi? <a href="#" id="go-register-link" style="color: var(--c-primary);">Ro'yxatdan o'ting</a>`
                        : `<span style="color: var(--text-muted);">Restoraningizni ulash uchun platforma administratoriga murojaat qiling</span>`}
            </p>
        </div>
    `;

    const form = container.querySelector('#login-form');
    const submitBtn = container.querySelector('#submit-btn');

    form.addEventListener('submit', async (e) => {
        e.preventDefault();

        const restaurant_code = container.querySelector('#restaurant_code')?.value.trim() || '';
        const username = container.querySelector('#username').value.trim();
        const password = container.querySelector('#password').value;

        if (!username || !password) {
            showToast('Login va parolni to\'ldiring!', 'error');
            return;
        }

        submitBtn.disabled = true;
        submitBtn.innerHTML = '<i class="ri-loader-4-line" style="animation: spin 1s linear infinite;"></i> Tekshirilmoqda...';

        try {
            const body = new URLSearchParams();
            body.append('username', username);
            body.append('password', password);
            if (restaurant_code) body.append('restaurant_code', restaurant_code);

            const tokenData = await apiCall('/auth/login/', 'POST', body);
            store.login(tokenData.access_token, userFromResponse(tokenData.user), tokenData.refresh_token);
            showToast('Muvaffaqiyatli kirdingiz!', 'success');
            window.dispatchEvent(new CustomEvent('navTo', { detail: '/dashboard' }));
        } catch (error) {
            submitBtn.disabled = false;
            submitBtn.innerHTML = 'Tizimga kirish <i class="ri-arrow-right-line"></i>';
            // Qurilma shu orada o'chirilgan bo'lsa - sahifani yangilab, ogohlantirishni ko'rsatamiz
            if (!store.deviceToken && device) {
                window.dispatchEvent(new CustomEvent('navTo', { detail: '/login' }));
            }
        }
    });

    container.querySelector('#go-activate-btn')?.addEventListener('click', () => {
        window.dispatchEvent(new CustomEvent('navTo', { detail: '/activate' }));
    });

    container.querySelector('#go-register-link')?.addEventListener('click', (e) => {
        e.preventDefault();
        window.dispatchEvent(new CustomEvent('navTo', { detail: '/register' }));
    });

    container.querySelector('#forget-device-link')?.addEventListener('click', (e) => {
        e.preventDefault();
        if (confirm('Bu qurilma restoranidan uziladi. Qayta ishlatish uchun admin uni yana faollashtirishi kerak bo\'ladi. Davom etasizmi?')) {
            store.clearDevice();
            window.dispatchEvent(new CustomEvent('navTo', { detail: '/activate' }));
        }
    });

    return container;
}

// Add global style for spin if not exist
const style = document.createElement('style');
style.innerHTML = `
@keyframes spin { 100% { transform: rotate(360deg); } }
`;
document.head.appendChild(style);
