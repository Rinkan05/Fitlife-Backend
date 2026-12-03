// ============================================================================
// FitLife Frontend Desacoplado - Capa Compartida API Gateway & JWT
// ============================================================================
const isLocalFitLife = ['localhost', '127.0.0.1'].includes(window.location.hostname);
const FITLIFE_CONFIG = {
    API_GATEWAY_URL: isLocalFitLife
        ? 'http://127.0.0.1:8000'
        : 'https://957bra09p9.execute-api.us-east-1.amazonaws.com',
    BACKEND_DIRECT_URL: isLocalFitLife
        ? 'http://127.0.0.1:8000'
        : 'https://fitlife-inacap.duckdns.org',
    TOKEN_KEYS: {
        ACCESS: 'fitlife_access_token',
        REFRESH: 'fitlife_refresh_token',
        USERNAME: 'fitlife_username',
    },
};

function getAccessToken() {
    return localStorage.getItem(FITLIFE_CONFIG.TOKEN_KEYS.ACCESS) || '';
}

function getRefreshToken() {
    return localStorage.getItem(FITLIFE_CONFIG.TOKEN_KEYS.REFRESH) || '';
}

function getUsername() {
    return localStorage.getItem(FITLIFE_CONFIG.TOKEN_KEYS.USERNAME) || '';
}

function isAuthenticated() {
    return Boolean(getAccessToken());
}

function setSession(username, access, refresh) {
    localStorage.setItem(FITLIFE_CONFIG.TOKEN_KEYS.USERNAME, username);
    localStorage.setItem(FITLIFE_CONFIG.TOKEN_KEYS.ACCESS, access);
    if (refresh) {
        localStorage.setItem(FITLIFE_CONFIG.TOKEN_KEYS.REFRESH, refresh);
    }
}

function clearSession() {
    localStorage.removeItem(FITLIFE_CONFIG.TOKEN_KEYS.USERNAME);
    localStorage.removeItem(FITLIFE_CONFIG.TOKEN_KEYS.ACCESS);
    localStorage.removeItem(FITLIFE_CONFIG.TOKEN_KEYS.REFRESH);
}

function logoutAndRedirect() {
    clearSession();
    window.location.href = 'login.html';
}

async function refreshAccessToken() {
    const refresh = getRefreshToken();
    if (!refresh) return false;

    try {
        const resp = await fetch(`${FITLIFE_CONFIG.API_GATEWAY_URL}/api/token/refresh/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh }),
        });
        if (!resp.ok) {
            clearSession();
            return false;
        }
        const data = await resp.json();
        if (data.access) {
            localStorage.setItem(FITLIFE_CONFIG.TOKEN_KEYS.ACCESS, data.access);
            if (data.refresh) {
                localStorage.setItem(FITLIFE_CONFIG.TOKEN_KEYS.REFRESH, data.refresh);
            }
            return true;
        }
        return false;
    } catch (err) {
        console.error('Error refrescando token JWT:', err);
        return false;
    }
}

/**
 * Wrapper de fetch hacia Amazon API Gateway con inyección automática de JWT
 * y renovación transparente ante 401 si existe refresh token.
 */
async function apiFetch(endpoint, options = {}, retry = true) {
    const url = endpoint.startsWith('http')
        ? endpoint
        : `${FITLIFE_CONFIG.API_GATEWAY_URL}${endpoint}`;

    const headers = {
        Accept: 'application/json',
        ...(options.body && !options.isFormData ? { 'Content-Type': 'application/json' } : {}),
        ...(options.headers || {}),
    };

    const token = getAccessToken();
    if (token && options.skipAuth !== true) {
        headers['Authorization'] = `Bearer ${token}`;
    }

    const response = await fetch(url, { ...options, headers });

    if (response.status === 401 && retry && options.skipAuth !== true && getRefreshToken()) {
        const refreshed = await refreshAccessToken();
        if (refreshed) {
            return apiFetch(endpoint, options, false);
        }
    }

    return response;
}

function showAlert(message, type = 'info') {
    const container = document.getElementById('fitlife-alerts');
    if (!container) return;

    const icons = {
        success: 'bi-check-circle-fill',
        warning: 'bi-exclamation-triangle-fill',
        danger: 'bi-x-circle-fill',
        info: 'bi-info-circle-fill',
    };

    const alertEl = document.createElement('div');
    alertEl.className = `alert alert-${type} alert-dismissible fade show shadow-sm`;
    alertEl.role = 'alert';
    alertEl.innerHTML = `
        <i class="bi ${icons[type] || icons.info} me-2"></i>
        <span>${message}</span>
        <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
    `;
    container.prepend(alertEl);
}

function formatDateCL(isoStr) {
    if (!isoStr) return '-';
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return isoStr;
    return d.toLocaleDateString('es-CL', { day: '2-digit', month: '2-digit', year: 'numeric' });
}

function formatDateTimeCL(isoStr) {
    if (!isoStr) return '-';
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return isoStr;
    return d.toLocaleString('es-CL', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
    });
}

function formatTimeCL(isoStr) {
    if (!isoStr) return '-';
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return isoStr;
    return d.toLocaleTimeString('es-CL', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

function formatCLP(value) {
    const num = Number(value);
    if (Number.isNaN(num)) return value;
    return num.toLocaleString('es-CL');
}

function initFitLifeLayout(activePage = '') {
    const navHost = document.getElementById('fitlife-navbar');
    const footerHost = document.getElementById('fitlife-footer');
    const username = getUsername();
    const loggedIn = isAuthenticated();

    const navLinks = [
        { id: 'index', href: 'index.html', icon: 'bi-speedometer2', label: 'Dashboard Aforo' },
        { id: 'clases', href: 'clases.html', icon: 'bi-calendar-event', label: 'Clases Grupales' },
        { id: 'mi_membresia', href: 'mi_membresia.html', icon: 'bi-qr-code', label: 'Mi Membresía & QR' },
        { id: 'simulador_acceso', href: 'simulador_acceso.html', icon: 'bi-upc-scan', label: 'Simulador Torniquete' },
        { id: 'planes', href: 'planes.html', icon: 'bi-tags', label: 'Planes' },
    ];

    if (username === 'admin') {
        navLinks.push({
            id: 'usuarios',
            href: 'usuarios.html',
            icon: 'bi-people',
            label: 'Usuarios',
        });
    }

    if (navHost) {
        const linksHtml = navLinks
            .map(
                (item) => `
                <li class="nav-item">
                    <a class="nav-link ${item.id === activePage ? 'active' : ''} ${item.extraClass || ''}" href="${item.href}">
                        <i class="bi ${item.icon}"></i> ${item.label}
                    </a>
                </li>`
            )
            .join('');

        const authHtml = loggedIn
            ? `
                <div class="dropdown">
                    <button class="btn btn-dark btn-sm dropdown-toggle border" type="button" data-bs-toggle="dropdown">
                        <i class="bi bi-person-circle"></i> ${username || 'Usuario'}
                    </button>
                    <ul class="dropdown-menu dropdown-menu-end shadow">
                        <li><a class="dropdown-item" href="mi_membresia.html"><i class="bi bi-person"></i> Mi Perfil</a></li>
                        <li><hr class="dropdown-divider"></li>
                        <li><button class="dropdown-item text-danger" type="button" onclick="logoutAndRedirect()"><i class="bi bi-box-arrow-right"></i> Cerrar Sesión</button></li>
                    </ul>
                </div>`
            : `<a href="login.html" class="btn btn-primary btn-sm">
                   <i class="bi bi-box-arrow-in-right"></i> Iniciar Sesión
               </a>`;

        navHost.innerHTML = `
            <nav class="navbar navbar-expand-lg navbar-dark navbar-fitlife sticky-top">
                <div class="container">
                    <a class="navbar-brand brand-logo" href="index.html">
                        <i class="bi bi-activity"></i> FIT<span>LIFE</span>
                    </a>
                    <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarFitlife">
                        <span class="navbar-toggler-icon"></span>
                    </button>
                    <div class="collapse navbar-collapse" id="navbarFitlife">
                        <ul class="navbar-nav me-auto mb-2 mb-lg-0">${linksHtml}</ul>
                        <div class="d-flex align-items-center gap-2">${authHtml}</div>
                    </div>
                </div>
            </nav>`;
    }

    if (footerHost) {
        footerHost.innerHTML = `
            <footer class="footer text-center">
                <div class="container">
                    <p class="mb-0">FitLife Frontend &amp; API &copy; 2026 - Arquitectura Desacoplada AWS (Nginx + API Gateway + DRF + RDS)</p>
                    <small class="text-secondary">EC2 Frontend → Amazon API Gateway → EC2 Backend DRF → Amazon RDS PostgreSQL</small>
                    <div class="mt-1 small">
                        ${
                            username === 'admin'
                                ? `<a href="${FITLIFE_CONFIG.BACKEND_DIRECT_URL}/admin/" target="_blank" rel="noopener noreferrer" class="text-secondary text-decoration-none opacity-75">Django Admin</a>
                                   <span class="mx-2 text-secondary opacity-50">·</span>`
                                : ''
                        }
                        <a href="api_cliente.html" class="text-secondary text-decoration-none opacity-75">Consola API &amp; JWT</a>
                    </div>
                </div>
            </footer>`;
    }
}
