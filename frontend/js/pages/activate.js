import { store, showToast } from '../store.js';
import { apiCall } from '../api.js';

// Restoran admini planshet/kassa kompyuterini bir marta faollashtiradi.
// Shundan keyin xodimlar bu qurilmada faqat login va parol bilan kiradi.
export default function renderActivate() {
    const container = document.createElement('div');
    container.className = 'login-view';

    container.innerHTML = `
        <div class="login-card glass">
            <div class="brand-icon">
                <i class="ri-shield-keyhole-fill"></i>
            </div>
            <h1 class="login-title">Qurilmani faollashtirish</h1>
            <p class="login-subtitle">Bu amalni restoran admini bir marta bajaradi</p>

            <form id="activate-form">
                <div class="input-group" style="text-align: left;">
                    <label class="input-label">Restoran kodi</label>
                    <input type="text" id="restaurant_code" class="input-field" placeholder="masalan: ziyofat" autocapitalize="off" required>
                </div>

                <div class="input-group" style="text-align: left;">
                    <label class="input-label">Qurilma nomi</label>
                    <input type="text" id="device_name" class="input-field" placeholder="masalan: Kassa-1, Oshxona planshet" maxlength="50" required>
                </div>

                <hr style="border-color: var(--c-border); margin: 20px 0;">

                <div class="input-group" style="text-align: left;">
                    <label class="input-label">Admin login</label>
                    <input type="text" id="username" class="input-field" placeholder="admin" autocapitalize="off" required>
                </div>

                <div class="input-group" style="text-align: left; margin-bottom: 32px;">
                    <label class="input-label">Admin parol</label>
                    <input type="password" id="password" class="input-field" placeholder="••••••••" required>
                </div>

                <button type="submit" class="btn btn-primary btn-block" id="submit-btn">
                    Faollashtirish <i class="ri-check-line"></i>
                </button>
            </form>

            <p style="margin-top: 20px; text-align: center;">
                <a href="#" id="go-login-link" style="color: var(--c-primary);">Kirish sahifasiga qaytish</a>
            </p>
        </div>
    `;

    const form = container.querySelector('#activate-form');
    const submitBtn = container.querySelector('#submit-btn');

    form.addEventListener('submit', async (e) => {
        e.preventDefault();

        const body = new URLSearchParams();
        body.append('restaurant_code', container.querySelector('#restaurant_code').value.trim());
        body.append('device_name', container.querySelector('#device_name').value.trim());
        body.append('username', container.querySelector('#username').value.trim());
        body.append('password', container.querySelector('#password').value);

        submitBtn.disabled = true;
        submitBtn.innerHTML = '<i class="ri-loader-4-line" style="animation: spin 1s linear infinite;"></i> Tekshirilmoqda...';

        try {
            const res = await apiCall('/auth/device/activate', 'POST', body);
            store.setDevice(res.device_token, res.device);
            showToast(`Qurilma faollashtirildi: ${res.device.restaurant.name}`, 'success');
            window.dispatchEvent(new CustomEvent('navTo', { detail: '/login' }));
        } catch (error) {
            submitBtn.disabled = false;
            submitBtn.innerHTML = 'Faollashtirish <i class="ri-check-line"></i>';
        }
    });

    container.querySelector('#go-login-link').addEventListener('click', (e) => {
        e.preventDefault();
        window.dispatchEvent(new CustomEvent('navTo', { detail: '/login' }));
    });

    return container;
}
