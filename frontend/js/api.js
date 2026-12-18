import { store, showToast, API_BASE } from './store.js';

// Bir vaqtda kelgan bir nechta 401 uchun bitta refresh so'rovi
let refreshPromise = null;

async function tryRefresh() {
    if (!store.refreshToken) return false;
    if (!refreshPromise) {
        refreshPromise = fetch(`${API_BASE}/auth/refresh/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh_token: store.refreshToken }),
        })
            .then(async (r) => {
                if (!r.ok) return false;
                const data = await r.json();
                store.setAccessToken(data.access_token);
                return true;
            })
            .catch(() => false)
            .finally(() => { refreshPromise = null; });
    }
    return refreshPromise;
}

export async function apiCall(endpoint, method = 'GET', body = null, _retried = false) {
    const headers = {
        'Content-Type': 'application/json',
    };

    if (store.token) {
        headers['Authorization'] = `Bearer ${store.token}`;
    }
    if (store.deviceToken) {
        headers['X-Device-Token'] = store.deviceToken;
    }

    const config = {
        method,
        headers,
        credentials: 'include', // let the browser store/send the admin session cookie set by /auth/login/
    };

    if (body) {
        // Special case for URL encoded form (OAuth2 Password Bearer)
        if (body instanceof URLSearchParams) {
            delete headers['Content-Type']; // Let browser set form-urlencoded
            headers['Content-Type'] = 'application/x-www-form-urlencoded';
            config.body = body.toString();
        } else {
            config.body = JSON.stringify(body);
        }
    }

    try {
        const response = await fetch(`${API_BASE}${endpoint}`, config);
        let data;
        const contentType = response.headers.get('content-type');
        if (contentType && contentType.includes('application/json')) {
            data = await response.json();
        } else {
            const text = await response.text();
            data = { detail: text };
        }

        if (!response.ok) {
            // Handle token expiration / 401
            // Login/register so'rovidagi 401 - bu shunchaki noto'g'ri parol
            const isAuthEndpoint = endpoint.startsWith('/auth/login') || endpoint.startsWith('/auth/register') || endpoint.startsWith('/auth/device');
            // Admin qurilmani o'chirgan bo'lsa - qurilma tokenini unutamiz
            if (response.status === 401 && typeof data.detail === 'string' && data.detail.includes('qurilma faolsizlantirilgan')) {
                store.clearDevice();
            }
            if (response.status === 401 && !isAuthEndpoint) {
                // Access token muddati o'tgan bo'lsa - refresh token bilan yangilab, qayta urinamiz
                if (!_retried && await tryRefresh()) {
                    return apiCall(endpoint, method, body, true);
                }
                store.logout(false);
                window.dispatchEvent(new CustomEvent('navTo', { detail: '/login' }));
                throw new Error("Sessiya muddati tugadi. Iltimos qayta kiring.");
            }
            
            // Handle 404
            if (response.status === 404) {
                console.error(`API 404: ${method} ${endpoint}`, data);
                throw new Error(data.detail || `Endpoint topilmadi: ${endpoint}`);
            }
            
            throw new Error(data.detail || `API xatosi: ${response.status}`);
        }

        return data;
    } catch (error) {
        console.error(`API Error (${method} ${endpoint}):`, error.message);
        // Only show toast if it's not an already-handled error
        if (!error.message.includes('Sessiya muddati')) {
            showToast(error.message, 'error');
        }
        throw error;
    }
}

export { showToast };
