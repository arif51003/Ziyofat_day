export const API_BASE = ''; // Frontend is served by the same FastAPI app, so requests are same-origin

// HTML ichiga qo'yiladigan har qanday foydalanuvchi/server matnini shu orqali
// o'tkazing - aks holda izoh yoki taom nomidagi <script>/<img onerror> ishlab ketadi (XSS).
export function escapeHtml(value) {
    if (value === null || value === undefined) return '';
    return String(value)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function readJSON(key) {
    try {
        return JSON.parse(localStorage.getItem(key));
    } catch {
        return null;
    }
}

// Store for global state
export const store = {
    token: localStorage.getItem('access_token') || null,
    refreshToken: localStorage.getItem('refresh_token') || null,
    user: readJSON('user'),
    // Faollashtirilgan qurilma: token (maxfiy) va restoran/qurilma nomi (ko'rsatish uchun).
    // Logout qilinganda ham saqlanib qoladi - u odamga emas, qurilmaga tegishli.
    deviceToken: localStorage.getItem('device_token') || null,
    device: readJSON('device'),

    setDevice(token, device) {
        this.deviceToken = token;
        this.device = device;
        localStorage.setItem('device_token', token);
        localStorage.setItem('device', JSON.stringify(device));
    },

    updateDeviceInfo(device) {
        this.device = device;
        localStorage.setItem('device', JSON.stringify(device));
    },

    clearDevice() {
        this.deviceToken = null;
        this.device = null;
        localStorage.removeItem('device_token');
        localStorage.removeItem('device');
    },

    login(token, user, refreshToken = null) {
        this.token = token;
        this.user = user;
        this.refreshToken = refreshToken;
        localStorage.setItem('access_token', token);
        localStorage.setItem('user', JSON.stringify(user));
        if (refreshToken) localStorage.setItem('refresh_token', refreshToken);
        else localStorage.removeItem('refresh_token');
    },

    setAccessToken(token) {
        this.token = token;
        localStorage.setItem('access_token', token);
    },

    // serverSide=false: token allaqachon yaroqsiz bo'lganda (401) faqat lokal tozalash
    logout(serverSide = true) {
        if (serverSide && this.token) {
            // Access va refresh tokenlarni serverda bekor qilamiz; bu admin
            // cookie'sini ham (u xuddi shu access token) yaroqsiz qiladi.
            fetch(`${API_BASE}/auth/logout`, {
                method: 'POST',
                credentials: 'include',
                headers: {
                    'Authorization': `Bearer ${this.token}`,
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ refresh_token: this.refreshToken }),
            }).catch(() => {});
        }
        if (this.user?.is_admin || this.user?.is_platform_owner) {
            fetch(`${API_BASE}${this.user.admin_url || '/admin/'}logout`, { credentials: 'include' }).catch(() => {});
        }
        this.token = null;
        this.refreshToken = null;
        this.user = null;
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        localStorage.removeItem('user');
    },

    isAuthenticated() {
        return !!this.token;
    }
};

// UI Utils (Toast)
export function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    
    const iconMap = {
        success: 'ri-checkbox-circle-fill',
        error: 'ri-error-warning-fill',
        warning: 'ri-alert-fill',
        info: 'ri-information-fill'
    };

    toast.innerHTML = `
        <i class="${iconMap[type] || iconMap.info}" style="font-size: 24px;"></i>
        <div style="flex:1;">${escapeHtml(message)}</div>
    `;

    container.appendChild(toast);

    setTimeout(() => {
        toast.style.animation = 'fadeOut 0.3s forwards';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}
