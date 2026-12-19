import { store, showToast, escapeHtml as esc } from '../store.js';
import { apiCall } from '../api.js';
import { authHero, confirmDialog } from '../ui.js';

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
            <div class="device-banner">
                <i class="ri-store-2-line"></i>
                <div><div class="t">${esc(device.restaurant?.name)}</div><div class="s"><i class="ri-tablet-line" style="font-size:inherit;color:inherit"></i> ${esc(device.name)}</div></div>
            </div>`
        : `
            <div class="device-banner warn">
                <div class="head"><i class="ri-error-warning-line"></i> Bu qurilma faollashtirilmagan</div>
                <p>Ofitsiant, oshxona va kassa xodimlari faqat faollashtirilgan qurilmadan kiradi. Bu yerda restoran egasi yoki admini restoran kodi bilan kira oladi.</p>
                <button type="button" class="btn btn-secondary btn-sm" id="go-activate-btn"><i class="ri-shield-keyhole-line"></i> Qurilmani faollashtirish</button>
            </div>`;

    const codeField = device
        ? ''
        : `
                <div class="input-group">
                    <label class="input-label">Restoran kodi</label>
                    <input type="text" id="restaurant_code" name="restaurant_code" class="input-field" placeholder="masalan: ziyofat" autocapitalize="off">
                    <span class="input-hint">Platforma egasi bo'sh qoldiradi</span>
                </div>`;

    container.innerHTML = `
        ${authHero()}
        <div class="login-panel"><div class="login-card">
            <h1 class="login-title">Tizimga kirish</h1>
            <p class="login-subtitle">Xush kelibsiz! Davom etish uchun hisobingizga kiring.</p>

            ${deviceBanner}

            <form id="login-form">
                ${codeField}

                <div class="input-group">
                    <label class="input-label">Login</label>
                    <input type="text" id="username" name="username" class="input-field" placeholder="login" autocapitalize="off" required>
                </div>

                <div class="input-group">
                    <label class="input-label">Parol</label>
                    <input type="password" id="password" name="password" class="input-field" placeholder="••••••••" required>
                </div>

                <button type="submit" class="btn btn-primary btn-block" id="submit-btn">
                    Tizimga kirish <i class="ri-arrow-right-line"></i>
                </button>
            </form>

            <p class="login-foot">
                ${device
                    ? `<a href="#" id="forget-device-link">Bu qurilmani boshqa restoranga o'tkazish</a>`
                    : allowRegistration
                        ? `Restoraningiz yo'qmi? <a href="#" id="go-register-link">Ro'yxatdan o'ting</a>`
                        : `<span>Restoraningizni ulash uchun platforma administratoriga murojaat qiling</span>`}
            </p>
        </div></div>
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
        submitBtn.innerHTML = '<i class="ri-loader-4-line spin"></i> Tekshirilmoqda...';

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

    container.querySelector('#forget-device-link')?.addEventListener('click', async (e) => {
        e.preventDefault();
        const ok = await confirmDialog({
            title: 'Qurilma restorandan uzilsinmi?',
            text: "Qayta ishlatish uchun admin uni yana faollashtirishi kerak bo'ladi.",
            confirmText: 'Uzish',
            danger: true,
        });
        if (ok) {
            store.clearDevice();
            window.dispatchEvent(new CustomEvent('navTo', { detail: '/activate' }));
        }
    });

    return container;
}
