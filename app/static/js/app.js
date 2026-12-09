/**
 * Shared frontend helpers using Fetch API for Travel Itinerary & Disruption System
 */

async function apiFetch(url, options = {}) {
  const defaults = {
    headers: { 'Content-Type': 'application/json' },
    credentials: 'same-origin',
  };
  const cfg = { ...defaults, ...options };
  if (options.headers) {
    cfg.headers = { ...defaults.headers, ...options.headers };
  }
  const resp = await fetch(url, cfg);
  let data = null;
  const contentType = resp.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    data = await resp.json();
  } else {
    data = await resp.text();
  }
  if (!resp.ok) {
    const msg = (data && data.detail) ? data.detail : `Request failed (${resp.status})`;
    const conflicts = (data && data.conflicts) ? `\n• ${data.conflicts.join('\n• ')}` : '';
    throw new Error(msg + conflicts);
  }
  return data;
}

function showAlert(containerId, message, type = 'danger') {
  const el = document.getElementById(containerId);
  if (!el) return;
  el.innerHTML = `<div class="alert alert-${type} alert-dismissible fade show" role="alert">
    <span style="white-space: pre-line;">${message}</span>
    <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
  </div>`;
}

async function logoutUser() {
  await apiFetch('/api/auth/logout', { method: 'POST' });
  window.location.href = '/login';
}

async function markNotificationRead(id) {
  try {
    await apiFetch(`/api/notifications/${id}/read`, { method: 'POST' });
  } catch (_) {}
}

function showLivePopupToast(notif) {
  const container = document.getElementById('liveAlertToastContainer');
  if (!container) return;

  const targetUrl = notif.disruption_id ? `/disruptions/${notif.disruption_id}` : '/alerts';
  const toastEl = document.createElement('div');
  toastEl.className = 'toast border-danger shadow-lg';
  toastEl.setAttribute('role', 'alert');
  toastEl.setAttribute('aria-live', 'assertive');
  toastEl.setAttribute('aria-atomic', 'true');
  toastEl.innerHTML = `
    <div class="toast-header bg-danger text-white">
      <i class="bi bi-exclamation-triangle-fill me-2"></i>
      <strong class="me-auto">Trip Alert</strong>
      <small>Just now</small>
      <button type="button" class="btn-close btn-close-white" data-bs-dismiss="toast" aria-label="Close"></button>
    </div>
    <div class="toast-body">
      <div class="fw-semibold mb-1">${notif.subject}</div>
      <div class="small text-muted mb-2">${notif.message}</div>
      <div class="d-flex gap-2">
        <a href="${targetUrl}" class="btn btn-sm btn-primary" onclick="markNotificationRead(${notif.notification_id})">View &amp; Rebook</a>
        <button type="button" class="btn btn-sm btn-outline-secondary" data-bs-dismiss="toast" onclick="markNotificationRead(${notif.notification_id})">Dismiss</button>
      </div>
    </div>
  `;
  container.appendChild(toastEl);
  const toast = new bootstrap.Toast(toastEl, { delay: 12000 });
  toast.show();

  if ('Notification' in window && Notification.permission === 'granted') {
    new Notification(notif.subject, { body: notif.message });
  }
}

async function pollLiveNotifications() {
  try {
    const notifications = await apiFetch('/api/notifications');
    const seen = new Set(JSON.parse(sessionStorage.getItem('seen_notif_ids') || '[]'));
    for (const n of notifications) {
      if (n.channel === 'IN_APP' && !n.is_read && !seen.has(n.notification_id)) {
        seen.add(n.notification_id);
        showLivePopupToast(n);
      }
    }
    sessionStorage.setItem('seen_notif_ids', JSON.stringify(Array.from(seen)));
  } catch (_) {}
}

document.addEventListener('DOMContentLoaded', () => {
  if (document.body.dataset.authenticated === 'true') {
    if ('Notification' in window && Notification.permission === 'default') {
      Notification.requestPermission().catch(() => {});
    }
    pollLiveNotifications();
    setInterval(pollLiveNotifications, 5000);
  }
});
