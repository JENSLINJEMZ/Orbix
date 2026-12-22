import {renderToolResult, showToolStatus, clearToolStatus, appendToolProgress, appendToolSources} from './tools.js';

const $ = id => document.getElementById(id);
let socket, connection, screen, microphone, captureContext, captureNode, playbackContext;
let frameTimer, nextPlay = 0, liveReady = false, generation = 0;
let lastSpeaker, lastMessage;
let activeTool, toolContext = '';
const playing = new Set();
const canvas = document.createElement('canvas');
const ctx = canvas.getContext('2d');

function status(text) {
  $('status').textContent = text;
  document.body.dataset.screen = String(Boolean(screen));
  document.body.dataset.sharing = String(Boolean(screen && liveReady));
  $('session-label').textContent = screen ? (liveReady ? 'Sharing live' : 'Connecting') : 'Not sharing';
  $('pet-share').textContent = screen ? 'Stop sharing' : 'Share screen';
}
function scrollMessages() {
  const messages = $('log').closest('.messages');
  messages.scrollTop = messages.scrollHeight;
}
function voiceState() {
  $('voice-state').textContent = microphone ? (playing.size ? 'Speaking · microphone on' : 'Listening') : 'Text & voice';
  $('mic').setAttribute('aria-label', microphone ? 'Stop voice conversation' : 'Start voice conversation');
  $('mic').title = microphone ? 'Stop voice conversation' : 'Start voice conversation';
}
function message(label, text, streaming = false) {
  if (streaming && lastSpeaker === label && lastMessage) {
    lastMessage.textContent += text;
  } else {
    const p = document.createElement('p');
    p.dataset.speaker = label;
    p.textContent = label + ': ' + text;
    $('log').append(p);
    lastSpeaker = streaming ? label : undefined;
    lastMessage = streaming ? p : undefined;
  }
  scrollMessages();
}
function packet(kind, bytes) {
  const result = new Uint8Array(bytes.byteLength + 1);
  result[0] = kind;
  result.set(new Uint8Array(bytes), 1);
  return result;
}
function stopPlayback() {
  for (const source of playing) { try { source.stop(); } catch {} }
  playing.clear();
  nextPlay = 0;
  voiceState();
}
function playAudio(encoded) {
  if (!$('sound').checked) return;
  playbackContext ??= new AudioContext();
  const raw = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
  const view = new DataView(raw.buffer);
  const count = Math.floor(raw.length / 2);
  if (!count) return;
  const buffer = playbackContext.createBuffer(1, count, 24000);
  const channel = buffer.getChannelData(0);
  for (let i = 0; i < count; i++) channel[i] = view.getInt16(i * 2, true) / 32768;
  const source = playbackContext.createBufferSource();
  source.buffer = buffer;
  source.connect(playbackContext.destination);
  const at = Math.max(playbackContext.currentTime + 0.02, nextPlay);
  source.start(at);
  nextPlay = at + buffer.duration;
  playing.add(source);
  voiceState();
  source.onended = () => { playing.delete(source); voiceState(); };
}
async function sendFrame() {
  const ws = socket;
  const video = $('preview');
  if (!screen || !liveReady || ws?.readyState !== WebSocket.OPEN || video.readyState < 2 || ws.bufferedAmount > 500000) return;
  const scale = Math.min(1, 1920 / video.videoWidth, 1920 / video.videoHeight);
  canvas.width = Math.round(video.videoWidth * scale);
  canvas.height = Math.round(video.videoHeight * scale);
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
  let blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.78));
  if (blob && blob.size > 1900000) {
    blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.55));
  }
  if (blob && blob.size > 1900000) return;
  if (!blob) return;
  const bytes = await blob.arrayBuffer();
  if (screen && socket === ws && ws.readyState === WebSocket.OPEN && ws.bufferedAmount < 500000) ws.send(packet(1, bytes));
}
function startFrames() {
  clearInterval(frameTimer);
  if (!screen || !liveReady) return;
  frameTimer = setInterval(() => sendFrame().catch(() => {}), 1000);
  sendFrame().catch(() => {});
}
function stopMic() {
  if (microphone && socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({type: 'audio_end'}));
  microphone?.getTracks().forEach(t => t.stop());
  captureNode?.disconnect();
  captureContext?.close().catch(() => {});
  microphone = captureNode = captureContext = undefined;
  $('mic-label').textContent = 'Enable microphone';
  $('mic').setAttribute('aria-pressed', 'false');
  voiceState();
}
function stopSharing() {
  generation++;
  clearInterval(frameTimer);
  if (screen && socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({type: 'screen_end'}));
  screen?.getTracks().forEach(t => t.stop());
  screen = undefined;
  $('preview').srcObject = null;
  $('start').disabled = false;
  $('stop').disabled = true;
  status(liveReady ? 'Gemini connected' : 'Disconnected');
}
function disconnect() {
  activeTool?.abort();
  activeTool = undefined;
  toolContext = '';
  const old = socket;
  socket = connection = undefined;
  liveReady = false;
  if (old && old.readyState < WebSocket.CLOSING) old.close();
  stopSharing();
  stopMic();
  stopPlayback();
  $('mic').disabled = false;
}
function requestedTool(text) {
  if (/\b(?:google|search the web)\b|கூகுள்|தேடிப் பார்|தேடி பாரு|தேடிட்டு வா|தேடிப் பாரு/i.test(text)) return 'research';
  if (/\b(?:documentation|docs)\b/i.test(text) && /\b(?:read|check|explain|summari[sz]e|learn)\b|படிச்சு|படிக்க|சொல்லு|விளக்கு/i.test(text)) return 'research';
  if (/^\s*(?:how (?:do|can|to)|what (?:is|are)|explain how)\b/i.test(text)) return null;
  if (/\b(?:generate|create|make|draw|design)\s+(?:(?:me|an?|the)\s+){0,2}(?:image|picture|illustration|art|photo|logo)\b/i.test(text)) return 'image';
  if (/https?:\/\/[^\s]+/i.test(text) && /\b(?:check|read|review|summari[sz]e|analy[sz]e|explain|visit|open|website|page)\b/i.test(text)) return 'site';
  if (/\b(?:research|search (?:the )?(?:web|internet|online)|look up|browse (?:the )?(?:web|internet)|find (?:the )?latest)\b/i.test(text)) return 'research';
  return null;
}
async function streamTool(mode, prompt) {
  const controller = new AbortController();
  activeTool = controller;
  showToolStatus(mode, mode === 'image' ? 'Generating image…' : 'Searching the web…');
  try {
    const response = await fetch('/api/tools/stream', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({mode, prompt}), signal: controller.signal
    });
    if (!response.ok || !response.body) throw new Error('Could not start the request.');
    const reader = response.body.getReader(), decoder = new TextDecoder();
    let buffer = '', completed = false;
    const consume = line => {
      if (!line.trim()) return;
      const event = JSON.parse(line);
      if (event.type === 'progress') appendToolProgress(mode, event.text);
      if (event.type === 'sources') appendToolSources(mode, event.sources, event.provider);
      if (event.type === 'result') {
        clearToolStatus(mode);
        renderToolResult(event);
        toolContext = event.text || '';
        completed = true;
      }
      if (event.type === 'error') {
        clearToolStatus(mode);
        showToolStatus('', event.text);
        completed = true;
      }
    };
    while (true) {
      const {value, done} = await reader.read();
      buffer += decoder.decode(value || new Uint8Array(), {stream: !done});
      const lines = buffer.split('\n');
      buffer = lines.pop();
      lines.forEach(consume);
      if (done) { consume(buffer); break; }
    }
    if (!completed) throw new Error('The request ended before a result arrived.');
  } catch (error) {
    clearToolStatus(mode);
    if (error.name !== 'AbortError') showToolStatus('', error.message || 'Request failed.');
  } finally {
    if (activeTool === controller) activeTool = undefined;
  }
}
function connect() {
  if (liveReady && socket?.readyState === WebSocket.OPEN) return Promise.resolve();
  if (connection) return connection;
  try {
    playbackContext ??= new AudioContext();
    playbackContext.resume().catch(() => {});
  } catch {}
  status('Connecting to Gemini');
  connection = new Promise((resolve, reject) => {
    let failureDetail = '';
    const ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host +
      '/ws' + (document.documentElement.classList.contains('pet-window') ? '?pet=1' : ''));
    socket = ws;
    ws.onmessage = event => {
      if (socket !== ws) return;
      const msg = JSON.parse(event.data);
      if (msg.type === 'ready') {
        liveReady = true;
        $('mic').disabled = false;
        status(msg.demo ? 'Demo mode' : 'Connected · ' + (msg.model || 'Gemini'));
        startFrames();
        resolve();
      } else if (msg.type === 'audio') playAudio(msg.data);
      else if (msg.type === 'interrupted') stopPlayback();
      else if (msg.type === 'transcript') message('Assistant', msg.text, true);
      else if (msg.type === 'user_transcript') message('You', msg.text, true);
      else if (msg.type === 'turn_complete') lastSpeaker = lastMessage = undefined;
      else if (msg.type === 'tool_pending') showToolStatus(msg.mode, 'Working…');
      else if (msg.type === 'tool_progress') appendToolProgress(msg.mode, msg.text);
      else if (msg.type === 'tool_sources') appendToolSources(msg.mode, msg.sources, msg.provider);
      else if (msg.type === 'tool_result') { clearToolStatus(msg.mode); renderToolResult(msg); }
      else if (msg.type === 'tool_error') { clearToolStatus(msg.mode); showToolStatus('', msg.text); }
      else if (msg.type === 'tool_cancelled') clearToolStatus();
      else if (msg.type === 'error' || msg.type === 'status') {
        if (msg.type === 'error') failureDetail = msg.text;
        message('Status', msg.text);
      }
    };
    ws.onclose = () => {
      reject(new Error(failureDetail || 'Gemini connection closed.'));
      if (socket !== ws) return;
      socket = connection = undefined;
      liveReady = false;
      stopSharing();
      stopMic();
      stopPlayback();
      $('mic').disabled = false;
      clearToolStatus();
      status('Disconnected');
    };
    ws.onerror = () => reject(new Error('Could not connect to Gemini.'));
  });
  return connection;
}

$('start').onclick = async () => {
  $('start').disabled = true;
  try {
    screen = await navigator.mediaDevices.getDisplayMedia({video: {displaySurface: 'monitor'}, audio: false});
    const track = screen.getVideoTracks()[0];
    const surface = track.getSettings().displaySurface;
    if (surface && surface !== 'monitor') throw new Error('Choose an entire screen in the browser picker.');
    track.onended = stopSharing;
    $('preview').srcObject = screen;
    $('stop').disabled = false;
    status('Connecting');
    await connect();
    startFrames();
  } catch (error) {
    stopSharing();
    message('Status', error.message || 'Screen sharing was cancelled.');
  }
};
$('stop').onclick = stopSharing;
$('mic').onclick = async () => {
  if (microphone) { stopMic(); return; }
  $('mic').disabled = true;
  const token = generation;
  try {
    await connect();
    const stream = await navigator.mediaDevices.getUserMedia({audio: {channelCount: 1, echoCancellation: true}});
    if (token !== generation) { stream.getTracks().forEach(t => t.stop()); return; }
    microphone = stream;
    captureContext = new AudioContext();
    await captureContext.audioWorklet.addModule('/pcm-worklet.js');
    if (token !== generation) return;
    captureNode = new AudioWorkletNode(captureContext, 'pcm-capture');
    captureNode.port.onmessage = ({data}) => {
      if (socket?.readyState === WebSocket.OPEN && socket.bufferedAmount < 500000) socket.send(packet(2, data));
    };
    captureContext.createMediaStreamSource(stream).connect(captureNode);
    captureNode.connect(captureContext.destination);
    await captureContext.resume();
    $('mic-label').textContent = 'Disable microphone';
    $('mic').setAttribute('aria-pressed', 'true');
    voiceState();
  } catch (error) {
    stopMic();
    message('Status', error.message);
  } finally { $('mic').disabled = false; }
};
$('question').onsubmit = async event => {
  event.preventDefault();
  const text = $('prompt').value.trim();
  if (!text || $('send').disabled) return;
  $('send').disabled = true;
  try {
    const mode = requestedTool(text);
    if (mode && !liveReady && !screen) {
      message('You', text);
      $('prompt').value = '';
      await streamTool(mode, text);
      return;
    }
    await connect();
    if (socket?.readyState !== WebSocket.OPEN) throw new Error('Gemini is disconnected.');
    const request = toolContext ? 'Previous web result for context:\n' + toolContext.slice(0, 6000) + '\nUser request: ' + text : text;
    toolContext = '';
    socket.send(JSON.stringify({type: 'text', text: request}));
    message('You', text);
    $('prompt').value = '';
  } catch (error) { message('Status', error.message); }
  finally { $('send').disabled = false; $('prompt').focus(); }
};
$('new-chat').onclick = () => {
  disconnect();
  $('log').replaceChildren();
  lastSpeaker = lastMessage = undefined;
  $('prompt').value = '';
  $('prompt').focus();
};
$('sound').onchange = () => { if (!$('sound').checked) stopPlayback(); };
$('collapse').onclick = () => {
  const collapsed = $('assistant-panel').classList.toggle('collapsed');
  $('collapse').setAttribute('aria-expanded', String(!collapsed));
  $('collapse').setAttribute('aria-label', collapsed ? 'Expand assistant' : 'Collapse assistant');
};
window.addEventListener('pagehide', disconnect);

const petWindow = document.documentElement.classList.contains('pet-window');
async function updatePetButton() {
  try {
    const response = await fetch('/api/pet/status');
    const data = await response.json();
    $('pet-toggle').textContent = data.running ? 'Close desktop pet' : 'Open desktop pet';
  } catch {}
}
$('pet-toggle').onclick = async () => {
  try {
    const status = await (await fetch('/api/pet/status')).json();
    await fetch('/api/pet/' + (status.running ? 'stop' : 'start'), {method: 'POST'});
    await updatePetButton();
  } catch (error) { message('Status', error.message); }
};
$('pet-share').onclick = () => screen ? stopSharing() : $('start').click();
if (!petWindow) updatePetButton();
if (petWindow) {
  $('pet-share').style.display = '';
  $('pet-share').textContent = 'Share screen';
  const reportActivity = () => {
    const state = microphone ? (playing.size ? 'speaking' : 'listening') : 'idle';
    fetch('/api/pet/activity?state=' + state, {method: 'POST', keepalive: true}).catch(() => {});
  };
  setInterval(reportActivity, 1500);
  window.addEventListener('pagehide', () => {
    fetch('/api/pet/activity?state=idle', {method: 'POST', keepalive: true}).catch(() => {});
  });
  if (new URLSearchParams(location.search).has('voice')) {
    setTimeout(() => $('mic').click(), 300);
  }
}
