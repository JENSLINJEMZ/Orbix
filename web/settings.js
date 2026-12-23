const el = id => document.getElementById(id);
const dialog = el('settings-dialog');
const status = el('settings-status');

function tab(name) {
  for (const button of dialog.querySelectorAll('[data-settings-tab]')) {
    const selected = button.dataset.settingsTab === name;
    button.setAttribute('aria-selected', String(selected));
    button.tabIndex = selected ? 0 : -1;
  }
  el('settings-general').hidden = name !== 'general';
  el('settings-pages').hidden = name !== 'pages';
}

function render(state) {
  el('setting-captions').checked = state.captions;
  el('setting-headphones').checked = state.headphones;
  const list = el('page-list');
  const focusedPage = document.activeElement?.name === 'pet-page' ? document.activeElement.value : null;
  list.replaceChildren();
  if (!state.pages.length) {
    const empty = document.createElement('p');
    empty.className = 'page-empty';
    empty.textContent = 'No companion artwork was found. Rebuild ORBits or add a pet folder with main.gif, main.png, or processed/main.webp.';
    list.append(empty);
    return;
  }
  for (const page of state.pages) {
    const label = document.createElement('label');
    label.className = 'page-choice';
    const image = document.createElement('img');
    image.src = '/api/pet/preview/' + encodeURIComponent(page.id);
    image.alt = '';
    const art = document.createElement('span');
    art.className = 'page-art';
    art.append(image);
    const details = document.createElement('span');
    details.className = 'page-details';
    const title = document.createElement('strong');
    title.textContent = page.label;
    const caption = document.createElement('small');
    caption.textContent = page.id === state.selected ? 'Active companion' : 'Desktop companion';
    details.append(title, caption);
    const radio = document.createElement('input');
    radio.type = 'radio';
    radio.name = 'pet-page';
    radio.value = page.id;
    radio.checked = page.id === state.selected;
    radio.addEventListener('change', () => save({selected: page.id}));
    label.append(art, details, radio);
    list.append(label);
    if (focusedPage === page.id) radio.focus();
  }
}

async function loadApiStatus() {
  const response = await fetch('/api/settings/gemini');
  if (!response.ok) throw new Error('Could not check API key.');
  const state = await response.json();
  el('api-key-status').textContent = state.configured ? 'Saved key ' + state.masked : 'Add a Gemini API key to connect.';
  el('edit-api-key').textContent = state.configured ? 'Update key' : 'Add key';
  return state;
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
  status.textContent = 'Changes save automatically';
  tab('general');
  dialog.showModal();
  try { await load(); } catch (error) { status.textContent = error.message; }
  try { await loadApiStatus(); } catch (error) { el('api-key-status').textContent = error.message; }
}
el('open-settings').addEventListener('click', openSettings);
if (new URLSearchParams(location.search).get('settings') === '1') openSettings();
el('close-settings').addEventListener('click', () => dialog.close());
for (const button of dialog.querySelectorAll('[data-settings-tab]')) {
  button.addEventListener('click', () => tab(button.dataset.settingsTab));
  button.addEventListener('keydown', event => {
    if (!['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    const name = event.key === 'Home' ? 'general' : event.key === 'End' ? 'pages'
      : button.dataset.settingsTab === 'general' ? 'pages' : 'general';
    tab(name);
    el('tab-' + name).focus();
  });
}
el('setting-captions').addEventListener('change', event => save({captions: event.target.checked}));
el('setting-headphones').addEventListener('change', event => save({headphones: event.target.checked}));
el('edit-api-key').addEventListener('click', () => {
  el('api-key-editor').hidden = false;
  el('api-key-input').value = '';
  el('api-key-message').textContent = '';
  el('api-key-input').focus();
});
el('cancel-api-key').addEventListener('click', () => { el('api-key-editor').hidden = true; });
el('toggle-api-key').addEventListener('click', () => {
  const input = el('api-key-input');
  const reveal = input.type === 'password';
  input.type = reveal ? 'text' : 'password';
  el('toggle-api-key').textContent = reveal ? 'Hide' : 'Show';
  el('toggle-api-key').setAttribute('aria-label', reveal ? 'Hide API key' : 'Show API key');
});
el('save-api-key').addEventListener('click', async () => {
  const input = el('api-key-input');
  const message = el('api-key-message');
  if (!input.value.trim()) { message.textContent = 'Enter an API key first.'; return; }
  message.textContent = 'Saving…';
  try {
    const response = await fetch('/api/settings/gemini', {
      method: 'PUT', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({api_key: input.value.trim()})
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || 'Could not save API key.');
    input.value = '';
    el('api-key-editor').hidden = true;
    await loadApiStatus();
    status.textContent = 'Gemini API key saved';
  } catch (error) {
    message.textContent = error.message;
  }
});
