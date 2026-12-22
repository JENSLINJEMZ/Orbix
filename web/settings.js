const el = id => document.getElementById(id);
const dialog = el('settings-dialog');
const status = el('settings-status');

function tab(name) {
  for (const button of dialog.querySelectorAll('[data-settings-tab]')) {
    button.setAttribute('aria-selected', String(button.dataset.settingsTab === name));
  }
  el('settings-general').hidden = name !== 'general';
  el('settings-pages').hidden = name !== 'pages';
}

function render(state) {
  el('setting-captions').checked = state.captions;
  el('setting-headphones').checked = state.headphones;
  const list = el('page-list');
  list.replaceChildren();
  for (const page of state.pages) {
    const label = document.createElement('label');
    label.className = 'page-choice';
    const image = document.createElement('img');
    image.src = '/api/pet/preview/' + encodeURIComponent(page.id);
    image.alt = '';
    const title = document.createElement('span');
    title.textContent = page.label;
    const radio = document.createElement('input');
    radio.type = 'radio';
    radio.name = 'pet-page';
    radio.checked = page.id === state.selected;
    radio.addEventListener('change', () => save({selected: page.id}));
    label.append(image, title, radio);
    list.append(label);
  }
}

async function load() {
  const response = await fetch('/api/pet/settings');
  if (!response.ok) throw new Error('Could not load settings.');
  render(await response.json());
}

async function save(change) {
  try {
    const response = await fetch('/api/pet/settings', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(change)
    });
    if (!response.ok) throw new Error('Could not save settings.');
    render(await response.json());
    status.textContent = 'Saved';
  } catch (error) {
    status.textContent = error.message;
    await load().catch(() => {});
  }
}

async function openSettings() {
  status.textContent = '';
  tab('general');
  dialog.showModal();
  try { await load(); } catch (error) { status.textContent = error.message; }
}
el('open-settings').addEventListener('click', openSettings);
if (new URLSearchParams(location.search).get('settings') === '1') openSettings();
el('close-settings').addEventListener('click', () => dialog.close());
for (const button of dialog.querySelectorAll('[data-settings-tab]')) {
  button.addEventListener('click', () => tab(button.dataset.settingsTab));
}
el('setting-captions').addEventListener('change', event => save({captions: event.target.checked}));
el('setting-headphones').addEventListener('change', event => save({headphones: event.target.checked}));
