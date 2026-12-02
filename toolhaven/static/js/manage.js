(function () {
  const csrfToken = () => document.querySelector('meta[name="csrf-token"]').content;

  async function postJSON(url, data) {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify(data),
    });
    let body = {};
    try { body = await res.json(); } catch (e) { /* no JSON body */ }
    return { ok: res.ok && body.ok !== false, body };
  }

  function toast(message, options) {
    const opts = options || {};
    const el = document.createElement(opts.href ? 'a' : 'div');
    if (opts.href) el.href = opts.href;
    el.setAttribute('role', 'status');
    el.className =
      'fixed bottom-6 right-6 z-50 max-w-sm rounded-xl px-5 py-4 text-white shadow-xl ' +
      (opts.error ? 'bg-red-600' : 'bg-haven-navy');
    el.textContent = message;
    document.body.appendChild(el);
    setTimeout(() => el.remove(), opts.duration || 3000);
  }

  function setBadge(id, count) {
    const badge = document.getElementById(id);
    if (!badge) return;
    badge.textContent = count;
    badge.classList.toggle('hidden', !count);
  }

  // New order / message notifications (checks every 20 seconds)
  let lastNewOrders = null;
  async function poll() {
    try {
      const res = await fetch('/api/admin/notifications/', { headers: { Accept: 'application/json' } });
      if (!res.ok) return;
      const data = await res.json();
      setBadge('badge-orders', data.new_orders);
      setBadge('badge-messages', data.unread_messages);
      if (lastNewOrders !== null && data.new_orders > lastNewOrders && data.latest_order) {
        const o = data.latest_order;
        const who = o.number + ' from ' + o.customer;
        let text = 'New order ' + who + ' (₱' + o.total + ')';
        if (o.return_requested) {
          text = 'Return/refund request for order ' + who + '.';
        } else if (o.status === 'cancelled') {
          text = 'Order ' + who + ' was cancelled' + (o.payment_status === 'refund_due' ? '. Refund due.' : '.');
        } else if (o.payment_status === 'submitted') {
          text = 'Payment submitted for order ' + who + ' (₱' + o.total + '). Please verify.';
        }
        toast(text, {
          href: '/manage/orders/' + o.id + '/',
          duration: 12000,
        });
      }
      lastNewOrders = data.new_orders;
    } catch (e) {
      /* offline or server restarting: try again next time */
    }
  }
  poll();
  setInterval(poll, 20000);

  // Quick stock edit
  document.querySelectorAll('[data-stock-form]').forEach((form) => {
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const input = form.querySelector('input');
      const { ok, body } = await postJSON('/api/admin/stock/', {
        product_id: form.dataset.productId,
        stock: input.value,
      });
      if (ok) {
        toast('Stock saved.');
        setTimeout(() => window.location.reload(), 600);
      } else {
        toast(body.message || 'Could not save stock.', { error: true });
      }
    });
  });

  // Show a preview when an image file is picked
  document.querySelectorAll('input[type="file"][data-preview]').forEach((input) => {
    input.addEventListener('change', () => {
      const target = document.querySelector(input.dataset.preview);
      const file = input.files && input.files[0];
      if (target && file) {
        target.src = URL.createObjectURL(file);
        target.classList.remove('hidden');
      }
    });
  });
})();