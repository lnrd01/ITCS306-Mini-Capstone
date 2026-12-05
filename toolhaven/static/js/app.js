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
    if (res.status === 401) {
      // Not logged in: go to the login page, then come back here.
      const next = encodeURIComponent(window.location.pathname + window.location.search);
      window.location.href = (body.login_url || '/login/') + '?next=' + next;
    }
    return { ok: res.ok && body.ok !== false, body };
  }

  function toast(message, isError) {
    const el = document.createElement('div');
    el.setAttribute('role', 'status');
    el.className =
      'fixed bottom-6 left-1/2 z-50 -translate-x-1/2 rounded-lg px-5 py-3 text-white shadow-lg ' +
      (isError ? 'bg-red-600' : 'bg-haven-navy');
    el.textContent = message;
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 2800);
  }

  function setCartCount(n) {
    const badge = document.getElementById('cart-count');
    if (!badge) return;
    badge.textContent = n;
    badge.classList.toggle('hidden', n === 0);
  }

  // Mobile menu
  const menuToggle = document.getElementById('menu-toggle');
  const mobileMenu = document.getElementById('mobile-menu');
  if (menuToggle && mobileMenu) {
    const setMenu = (open) => {
      mobileMenu.classList.toggle('open', open);
      menuToggle.setAttribute('aria-expanded', String(open));
      menuToggle.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
    };
    menuToggle.addEventListener('click', () => setMenu(!mobileMenu.classList.contains('open')));
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') setMenu(false);
    });
    window.addEventListener('resize', () => {
      if (window.innerWidth >= 1024) setMenu(false);
    });
  }

  // Add to cart (products page)
  document.querySelectorAll('[data-add-to-cart]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      btn.disabled = true;
      const { ok, body } = await postJSON('/api/cart/add/', {
        product_id: btn.dataset.addToCart,
        quantity: 1,
      });
      if (ok) setCartCount(body.count);
      toast(body.message || 'Something went wrong. Try again.', !ok);
      btn.disabled = false;
    });
  });

  // Cart page controls
  document.querySelectorAll('[data-cart-row]').forEach((row) => {
    row.addEventListener('click', async (event) => {
      const button = event.target.closest('[data-cart-action]');
      if (!button) return;
      const current = parseInt(row.dataset.quantity, 10);
      const action = button.dataset.cartAction;
      const quantity = action === 'inc' ? current + 1 : action === 'dec' ? current - 1 : 0;
      const { ok, body } = await postJSON('/api/cart/update/', {
        product_id: row.dataset.productId,
        quantity: quantity,
      });
      if (ok) {
        window.location.reload();
      } else {
        toast(body.message || 'Could not update your cart.', true);
      }
    });
  });

  // Cart page: tick the items you want to check out. Only ticked items are added to the total.
  const cartList = document.querySelector('[data-cart-list]');
  if (cartList) {
    const rows = Array.from(cartList.querySelectorAll('[data-cart-row]'));
    const boxes = rows.map((row) => row.querySelector('[data-select]'));
    const selectAll = document.getElementById('select-all');
    const totalEl = document.getElementById('cart-selected-total');
    const countEl = document.getElementById('cart-selected-count');
    const checkout = document.getElementById('checkout-selected');
    const KEY = 'cartSelected';

    let saved = [];
    try { saved = JSON.parse(sessionStorage.getItem(KEY) || '[]'); } catch (e) { /* ignore */ }
    boxes.forEach((box) => { box.checked = saved.includes(box.value); });

    const money = (n) => '₱' + n.toLocaleString('en-PH', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

    function update() {
      let total = 0;
      const ids = [];
      boxes.forEach((box, i) => {
        const on = box.checked;
        rows[i].classList.toggle('bg-[#dcebfb]', on);
        if (on) {
          total += parseFloat(rows[i].dataset.subtotal);
          ids.push(box.value);
        }
      });
      totalEl.textContent = money(total);
      countEl.textContent = String(ids.length);
      selectAll.checked = ids.length === boxes.length && ids.length > 0;
      selectAll.indeterminate = ids.length > 0 && ids.length < boxes.length;
      checkout.href = '/checkout/?items=' + ids.join(',');
      checkout.setAttribute('aria-disabled', String(ids.length === 0));
      checkout.classList.toggle('opacity-50', ids.length === 0);
      checkout.classList.toggle('cursor-not-allowed', ids.length === 0);
      try { sessionStorage.setItem(KEY, JSON.stringify(ids)); } catch (e) { /* ignore */ }
    }

    boxes.forEach((box) => box.addEventListener('change', update));
    selectAll.addEventListener('change', () => {
      boxes.forEach((box) => { box.checked = selectAll.checked; });
      update();
    });
    checkout.addEventListener('click', (event) => {
      if (checkout.getAttribute('aria-disabled') === 'true') {
        event.preventDefault();
        toast('Tick at least one item to check out.', true);
      }
    });
    update();
  }

  // Contact form
  const form = document.getElementById('contact-form');
  if (form) {
    const status = document.getElementById('contact-status');
    const submit = document.getElementById('contact-submit');

    const showStatus = (message, isError) => {
      status.textContent = message;
      status.className =
        'mt-4 rounded-lg px-4 py-3 text-sm ' +
        (isError ? 'bg-red-50 text-red-700' : 'bg-green-50 text-green-700');
    };

    const clearErrors = () => {
      status.className = 'mt-4 hidden rounded-lg px-4 py-3 text-sm';
      form.querySelectorAll('[data-error]').forEach((p) => {
        p.textContent = '';
        p.classList.add('hidden');
      });
    };

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      clearErrors();
      submit.disabled = true;
      submit.textContent = 'Sending...';

      const { ok, body } = await postJSON('/api/contact/', Object.fromEntries(new FormData(form)));

      if (ok) {
        form.reset();
        showStatus(body.message, false);
      } else {
        showStatus(body.message || 'Could not send your message. Try again.', true);
        Object.entries(body.errors || {}).forEach(([field, message]) => {
          const p = form.querySelector('[data-error="' + field + '"]');
          if (p) {
            p.textContent = message;
            p.classList.remove('hidden');
          }
        });
      }
      submit.disabled = false;
      submit.textContent = 'Submit';
    });
  }

  // Checkout form
  const checkoutForm = document.getElementById('checkout-form');
  if (checkoutForm) {
    const status = document.getElementById('checkout-status');
    const button = document.getElementById('checkout-submit');

    // "Place order" for cash on delivery, "Continue to payment" for GCash / bank transfer
    const updateLabel = () => {
      const picked = checkoutForm.querySelector('input[name="payment_method"]:checked');
      button.textContent = picked && picked.value !== 'COD' ? 'Continue to payment' : 'Place order';
    };
    checkoutForm.querySelectorAll('input[name="payment_method"]').forEach((radio) => {
      radio.addEventListener('change', updateLabel);
    });

    // Delivery or pick up: hide the address box and show the store address for pick up
    const addressField = document.getElementById('address-field');
    const pickupInfo = document.getElementById('pickup-info');
    const codTitle = document.getElementById('cod-title');
    const codDesc = document.getElementById('cod-desc');
    const updateDelivery = () => {
      const picked = checkoutForm.querySelector('input[name="delivery_method"]:checked');
      const pickup = !!picked && picked.value === 'PICKUP';
      if (addressField) addressField.classList.toggle('hidden', pickup);
      if (pickupInfo) pickupInfo.classList.toggle('hidden', !pickup);
      if (codTitle) codTitle.textContent = pickup ? 'Cash on Pickup' : 'Cash on Delivery (COD)';
      if (codDesc) codDesc.textContent = pickup ? 'Pay in cash when you pick up your order.' : 'Pay when your order arrives.';
    };
    checkoutForm.querySelectorAll('input[name="delivery_method"]').forEach((radio) => {
      radio.addEventListener('change', updateDelivery);
    });
    updateDelivery();

    checkoutForm.addEventListener('submit', async (event) => {
      event.preventDefault();
      status.classList.add('hidden');
      checkoutForm.querySelectorAll('[data-error]').forEach((p) => {
        p.textContent = '';
        p.classList.add('hidden');
      });
      button.disabled = true;
      button.textContent = 'Placing order...';

      const { ok, body } = await postJSON('/api/checkout/', Object.fromEntries(new FormData(checkoutForm)));

      if (ok) {
        window.location.href = body.redirect;
        return;
      }
      status.textContent = body.message || 'Could not place your order. Try again.';
      status.classList.remove('hidden');
      Object.entries(body.errors || {}).forEach(([field, message]) => {
        const p = checkoutForm.querySelector('[data-error="' + field + '"]');
        if (p) {
          p.textContent = message;
          p.classList.remove('hidden');
        }
      });
      button.disabled = false;
      updateLabel();
    });
  }
})();