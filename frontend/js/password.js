import { store, showToast } from './store.js';
import { apiCall } from './api.js';
import { openModal } from './ui.js';

// Foydalanuvchi o'z parolini almashtiradi. Server boshqa barcha qurilmalardagi
// sessiyalarni bekor qiladi va shu qurilma uchun yangi tokenlar qaytaradi.
export function openChangePasswordModal() {
    if (document.querySelector('.modal-overlay #cp-form')) return;

    const { el, close } = openModal({
        title: '<i class="ri-lock-password-line"></i> Parolni o\'zgartirish',
        size: 'sm',
        body: `
            <form id="cp-form">
                <div class="input-group">
                    <label class="input-label">Joriy parol</label>
                    <input type="password" id="cp-old" class="input" required autocomplete="current-password">
                </div>
                <div class="input-group">
                    <label class="input-label">Yangi parol</label>
                    <input type="password" id="cp-new" class="input" required minlength="6" autocomplete="new-password">
                    <span class="input-hint">Kamida 6 belgi</span>
                </div>
                <div class="input-group">
                    <label class="input-label">Yangi parolni takrorlang</label>
                    <input type="password" id="cp-new2" class="input" required minlength="6" autocomplete="new-password">
                </div>
                <div class="device-banner" style="margin-bottom:18px">
                    <i class="ri-information-line" style="font-size:20px"></i>
                    <div class="s">Boshqa qurilmalardagi barcha sessiyalaringiz yopiladi.</div>
                </div>
                <div class="btn-row">
                    <button type="button" class="btn btn-secondary" data-close>Bekor</button>
                    <button type="submit" class="btn btn-primary" id="cp-submit">Saqlash</button>
                </div>
            </form>`,
    });
    el.querySelector('#cp-old').focus();

    el.querySelector('form').addEventListener('submit', async (e) => {
        e.preventDefault();
        const oldPw = el.querySelector('#cp-old').value;
        const newPw = el.querySelector('#cp-new').value;
        if (newPw !== el.querySelector('#cp-new2').value) {
            showToast('Yangi parollar bir xil emas', 'error');
            return;
        }
        const submit = el.querySelector('#cp-submit');
        submit.disabled = true;
        try {
            const res = await apiCall('/user/change-password', 'POST', { old_password: oldPw, new_password: newPw });
            store.login(res.access_token, store.user, res.refresh_token);
            showToast('Parol o\'zgartirildi', 'success');
            close();
        } catch {
            submit.disabled = false;
        }
    });
}
