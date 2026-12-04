(function () {
  // Each rule turns green with a check mark once the password meets it.
  const tests = {
    length: (v) => v.length >= 8,
    lower: (v) => /[a-z]/.test(v),
    upper: (v) => /[A-Z]/.test(v),
    number: (v) => /[0-9]/.test(v),
    special: (v) => /[^A-Za-z0-9\s]/.test(v),
  };

  const off = {
    row: ['text-neutral-600'],
    icon: ['border-neutral-400', 'text-transparent'],
  };
  const on = {
    row: ['text-green-700', 'font-semibold'],
    icon: ['border-green-600', 'bg-green-600', 'text-white'],
  };

  document.querySelectorAll('[data-password-rules]').forEach((list) => {
    const input = document.getElementById(list.dataset.passwordRules);
    if (!input) return;

    function update() {
      const value = input.value;
      list.querySelectorAll('[data-rule]').forEach((row) => {
        const ok = tests[row.dataset.rule](value);
        const icon = row.querySelector('[data-icon]');
        row.classList.remove(...(ok ? off.row : on.row));
        row.classList.add(...(ok ? on.row : off.row));
        icon.classList.remove(...(ok ? off.icon : on.icon));
        icon.classList.add(...(ok ? on.icon : off.icon));
      });
    }

    input.addEventListener('input', update);
    update();
  });
})();