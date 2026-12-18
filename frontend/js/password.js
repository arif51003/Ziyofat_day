import { store, showToast } from './store.js';
import { apiCall } from './api.js';

// Foydalanuvchi o'z parolini almashtiradi. Server boshqa barcha qurilmalardagi
// sessiyalarni bekor qiladi va shu qurilma uchun yangi tokenlar qaytaradi.
export function openChangePasswordModal() {
    if (document.getElementById('change-password-modal')) return;

    const overlay = document.createElement('div');
    overlay.id = 'change-password-modal';
    overlay.style.cssText = 'position: fixed; inset: 0; background: rgba(0,0,0,0.7); z-index: 2000; display: flex; justify-content: center; align-items: center;';
    overlay.innerHTML = `
        <form style="background: var(--bg-primary); border-radius: var(--border-radius-lg, 12px); padding: 24px; max-width: 400px; width: 90%; box-shadow: 0 20px 60px rgba(0,0,0,0.3);">
            <h3 style="margin: 0 0 16px;"><i class="ri-lock-password-line"></i> Parolni o'zgartirish</h3>
            <div class="input-group">
                <label class="input-label">Joriy parol</label>
                <input type="password" id="cp-old" class="input-field" required autocomplete="current-password">
            </div>
            <div class="input-group">
                <label class="input-label">Yangi parol (kamida 6 belgi)</label>
                <input type="password" id="cp-new" class="input-field" required minlength="6" autocomplete="new-password">
            </div>
            <div class="input-group">
                <label class="input-label">Yangi parolni takrorlang</label>
                <input type="password" id="cp-new2" class="input-field" required minlength="6" autocomplete="new-password">
            </div>
            <p style="color: var(--text-muted); font-size: 0.85rem; margin: 0 0 16px;">Boshqa qurilmalardagi barcha sessiyalaringiz yopiladi.</p>
            <div style="display: flex; gap: 8px;">
                <button type="button" class="btn" id="cp-cancel" style="flex: 1; background: transparent; border: 1px solid var(--c-border);">Bekor</button>
                <button type="submit" class="btn btn-primary" id="cp-submit" style="flex: 1;">Saqlash</button>
            </div>
        </form>
    `;
    document.body.appendChild(overlay);

    const close = () => overlay.remove();
    overlay.querySelector('#cp-cancel').addEventListener('click', close);
    overlay.addEventListener('click', (e) => { if (e.target === overlay) close(); });
    overlay.querySelector('#cp-old').focus();

    overlay.querySelector('form').addEventListener('submit', async (e) => {
        e.preventDefault();
        const oldPw = overlay.querySelector('#cp-old').value;
        const newPw = overlay.querySelector('#cp-new').value;
        if (newPw !== overlay.querySelector('#cp-new2').value) {
            showToast('Yangi parollar bir xil emas', 'error');
            return;
        }
        const submit = overlay.querySelector('#cp-submit');
        submit.disabled = true;
        try {
            const res = await apiCall('/user/change-password', 'POST', { old_password: oldPw, new_password: newPw });
            store.login(res.access_token, store.user, res.refresh_token);
            showToast('Parol o\'zgartirildi', 'success');
            close();
        } catch (err) {
            submit.disabled = false;
        }
    });
}
