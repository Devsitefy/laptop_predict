const form = document.querySelector('#estimate');
if (form) {
  const out = document.querySelector('#prediction');
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const button = form.querySelector('button');
    button.disabled = true;
    out.textContent = 'Ищем предложения…';
    try {
      const data = Object.fromEntries(new FormData(form));
      for (const key of ['ram_gb', 'ssd_gb', 'screen_in']) data[key] = Number(data[key]);
      data.budget = data.budget ? Number(data.budget) : null;
      const response = await fetch('/match', {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)
      });
      if (!response.ok) {
        const result = await response.json();
        throw new Error(typeof result.detail === 'string' ? result.detail : 'Проверьте характеристики и бюджет.');
      }
      out.innerHTML = await response.text();
    } catch (error) {
      out.textContent = error.message || 'Не удалось получить оценку.';
    } finally {
      button.disabled = false;
    }
  });
}
