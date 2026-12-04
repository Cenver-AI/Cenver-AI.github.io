(() => {
  const key = 'cenver-theme';
  const root = document.documentElement;
  const system = window.matchMedia('(prefers-color-scheme: dark)');
  let preference;
  let button;

  try {
    preference = localStorage.getItem(key);
  } catch {
    // Storage can be unavailable in private browsing or for local files.
  }

  let followSystem = preference !== 'light' && preference !== 'dark';

  function applyTheme(theme) {
    root.dataset.theme = theme;
    document.querySelector('meta[name="theme-color"]').content = theme === 'dark' ? '#0b0e14' : '#f8fafc';
    if (button) {
      const next = theme === 'dark' ? '浅色' : '深色';
      button.setAttribute('aria-label', `切换到${next}模式`);
      button.title = `切换到${next}模式`;
      button.querySelector('.theme-label').textContent = next;
    }
  }

  applyTheme(followSystem ? (system.matches ? 'dark' : 'light') : preference);

  document.addEventListener('DOMContentLoaded', () => {
    button = document.getElementById('theme-toggle');
    applyTheme(root.dataset.theme);
    button.hidden = false;
    button.addEventListener('click', () => {
      const theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
      followSystem = false;
      applyTheme(theme);
      try {
        localStorage.setItem(key, theme);
      } catch {
        // The current page can still switch when saving is blocked.
      }
    });
  });

  system.addEventListener('change', event => {
    if (followSystem) applyTheme(event.matches ? 'dark' : 'light');
  });
})();
