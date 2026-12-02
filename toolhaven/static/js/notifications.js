(function () {
  const button = document.getElementById('bell-button');
  if (!button) return; // not logged in

  const panel = document.getElementById('bell-panel');
  const badge = document.getElementById('bell-badge');
  const list = document.getElementById('bell-list');
  const readButton = document.getElementById('bell-read');
  const csrfToken = () => document.querySelector('meta[name="csrf-token"]').content;

  function emptyRow(text) {
    const li = document.createElement('li');
    li.className = 'px-4 py-6 text-center text-sm text-neutral-500';
    li.textContent = text;
    return li;
  }

  function render(data) {
    const count = data.unread || 0;
    badge.textContent = count > 9 ? '9+' : String(count);
    badge.classList.toggle('hidden', count === 0);

    list.replaceChildren();
    if (!data.items.length) {
      list.appendChild(emptyRow('No updates yet.'));
      return;
    }
    data.items.forEach((item) => {
      const li = document.createElement('li');
      const row = document.createElement(item.url ? 'a' : 'div');
      if (item.url) row.href = item.url;
      row.className =
        'block px-4 py-3 text-sm hover:bg-haven-fog/50 ' +
        (item.is_read ? 'text-neutral-600' : 'bg-haven-sky/10 font-semibold text-haven-navy');

      const message = document.createElement('span');
      message.textContent = item.message; // text only, never HTML
      row.appendChild(message);

      if (item.time) {
        const time = document.createElement('span');
        time.className = 'mt-0.5 block text-xs font-normal text-neutral-500';
        time.textContent = item.time;
        row.appendChild(time);
      }
      li.appendChild(row);
      list.appendChild(li);
    });
  }

  async function load() {
    try {
      const res = await fetch('/api/notifications/', { headers: { Accept: 'application/json' } });
      if (!res.ok) return;
      render(await res.json());
    } catch (e) {
      /* offline or server restarting: try again next time */
    }
  }

  function closePanel() {
    panel.classList.add('hidden');
    button.setAttribute('aria-expanded', 'false');
  }

  button.addEventListener('click', (event) => {
    event.stopPropagation();
    const opening = panel.classList.contains('hidden');
    panel.classList.toggle('hidden', !opening);
    button.setAttribute('aria-expanded', String(opening));
    if (opening) load();
  });

  document.addEventListener('click', (event) => {
    if (!panel.contains(event.target)) closePanel();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') closePanel();
  });

  readButton.addEventListener('click', async () => {
    try {
      await fetch('/api/notifications/read/', {
        method: 'POST',
        headers: { 'X-CSRFToken': csrfToken() },
      });
    } catch (e) {
      /* ignore */
    }
    load();
  });

  load();
  setInterval(load, 30000);
})();