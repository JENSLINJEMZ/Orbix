const $ = id => document.getElementById(id);
const names = {image: 'Image generation', research: 'Web research', site: 'Website review'};

export function showToolStatus(mode, text) {
  const card = document.createElement('article');
  card.className = 'tool-result';
  const title = document.createElement('strong');
  title.textContent = names[mode] || 'Assistant tool';
  card.append(title);
  if (text) {
    const p = document.createElement('p');
    p.textContent = text;
    card.append(p);
  }
  if (mode) card.dataset.pendingTool = mode;
  $('log').append(card);
  const messages = $('log').closest('.messages');
  messages.scrollTop = messages.scrollHeight;
  return card;
}
export function clearToolStatus(mode) {
  document.querySelectorAll('[data-pending-tool]').forEach(card => {
    if (!mode || card.dataset.pendingTool === mode) card.remove();
  });
}
export function appendToolProgress(mode, text) {
  const card = Array.from(document.querySelectorAll('[data-pending-tool]'))
    .find(item => item.dataset.pendingTool === mode);
  if (!card) return;
  let paragraph = card.querySelector('p');
  if (!paragraph) { paragraph = document.createElement('p'); card.append(paragraph); }
  if (!card.dataset.started) {
    paragraph.textContent = '';
    card.dataset.started = 'true';
  }
  paragraph.textContent += text;
  const messages = card.closest('.messages');
  messages.scrollTop = messages.scrollHeight;
}
export function appendToolSources(mode, sources, provider) {
  const card = Array.from(document.querySelectorAll('[data-pending-tool]'))
    .find(item => item.dataset.pendingTool === mode);
  if (!card) return;
  const label = document.createElement('small');
  label.textContent = 'Sources · ' + provider;
  card.append(label);
  for (const source of sources || []) {
    let url;
    try { url = new URL(source.url); } catch { continue; }
    if (!['http:', 'https:'].includes(url.protocol)) continue;
    const link = document.createElement('a');
    link.href = url.href;
    link.textContent = source.title || url.hostname;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    card.append(link);
  }
}
export function renderToolResult(data) {
  const card = showToolStatus(data.mode, data.text);
  delete card.dataset.pendingTool;
  if (data.search_notice) {
    const notice = document.createElement('small');
    notice.textContent = data.search_notice;
    card.append(notice);
  }
  if (data.provider === 'Google Search' && data.search_suggestions) {
    const suggestions = document.createElement('iframe');
    suggestions.title = 'Google Search suggestions';
    suggestions.setAttribute('sandbox', 'allow-popups allow-popups-to-escape-sandbox');
    suggestions.srcdoc = data.search_suggestions;
    suggestions.style.cssText = 'width:100%;height:64px;border:0';
    card.append(suggestions);
  }
  if (data.provider) {
    const provider = document.createElement('small');
    provider.textContent = 'Source provider: ' + data.provider;
    card.append(provider);
  }
  if (data.mode === 'image' && data.image) {
    const mime = ['image/png', 'image/jpeg', 'image/webp'].includes(data.mime) ? data.mime : 'image/png';
    const src = 'data:' + mime + ';base64,' + data.image;
    const image = document.createElement('img');
    image.src = src;
    image.alt = 'Generated image';
    card.append(image);
    const actions = document.createElement('div');
    actions.className = 'tool-actions';
    const view = document.createElement('button');
    view.type = 'button';
    view.textContent = 'Enlarge';
    view.onclick = () => { $('large-image').src = src; $('image-dialog').showModal(); };
    const download = document.createElement('a');
    download.href = src;
    download.download = 'gemini-image.' + ({'image/jpeg':'jpg', 'image/webp':'webp'}[mime] || 'png');
    download.textContent = 'Download';
    actions.append(view, download);
    card.append(actions);
  }
  for (const source of data.sources || []) {
    let url;
    try { url = new URL(source.url); } catch { continue; }
    if (!['http:', 'https:'].includes(url.protocol)) continue;
    const link = document.createElement('a');
    link.href = url.href;
    link.textContent = source.title || url.hostname;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    card.append(link);
  }
  const messages = $('log').closest('.messages');
  messages.scrollTop = messages.scrollHeight;
}
$('close-image').onclick = () => $('image-dialog').close();
$('image-dialog').addEventListener('close', () => $('large-image').removeAttribute('src'));
