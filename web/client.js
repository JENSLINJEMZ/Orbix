const $ = id => document.getElementById(id);
let socket, screen, microphone, captureContext, captureNode, playbackContext;
let frameTimer, nextPlay = 0, playing = new Set(), generation = 0;
const canvas = document.createElement('canvas');
const ctx = canvas.getContext('2d');

function status(text) { $('status').textContent = text; }
function log(label, text) {
  const p = document.createElement('p');
  p.textContent = `${label}: ${text}`;
  $('log').append(p);
}
function mediaPacket(kind, bytes) {
  const packet = new Uint8Array(bytes.byteLength + 1);
  packet[0] = kind;
  packet.set(new Uint8Array(bytes), 1);
  return packet;
}
function stopPlayback() {
  for (const source of playing) { try { source.stop(); } catch {} }
  playing.clear();
  nextPlay = 0;
}
function playAudio(encoded) {
  if (!$('sound').checked) return;
  playbackContext ??= new AudioContext();
  const raw = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
  const view = new DataView(raw.buffer);
  const count = Math.floor(raw.length / 2);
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
  source.onended = () => playing.delete(source);
}
function stop() {
  generation++;
  clearInterval(frameTimer);
  screen?.getTracks().forEach(t => t.stop());
  microphone?.getTracks().forEach(t => t.stop());
  captureNode?.disconnect();
  captureContext?.close().catch(() => {});
  captureContext = captureNode = microphone = screen = undefined;
  const old = socket;
  socket = undefined;
  if (old && old.readyState < WebSocket.CLOSING) old.close();
  stopPlayback();
  $('preview').srcObject = null;
  $('start').disabled = false;
  $('stop').disabled = $('mic').disabled = $('send').disabled = true;
  $('mic').textContent = 'Enable microphone';
  status('Disconnected');
}
async function sendFrame() {
  const ws = socket;
  const video = $('preview');
  if (!ws || ws.readyState !== WebSocket.OPEN || video.readyState < 2 || ws.bufferedAmount > 500000) return;
  const scale = Math.min(1, 1280 / video.videoWidth, 1280 / video.videoHeight);
  canvas.width = Math.round(video.videoWidth * scale);
  canvas.height = Math.round(video.videoHeight * scale);
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
  const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.75));
  if (!blob) return;
  const bytes = await blob.arrayBuffer();
  if (socket === ws && ws.readyState === WebSocket.OPEN && ws.bufferedAmount < 500000) ws.send(mediaPacket(1, bytes));
}
$('start').onclick = async () => {
  $('start').disabled = true;
  try {
    // The browser presents its own source picker and may ignore the monitor hint.
    screen = await navigator.mediaDevices.getDisplayMedia({video: {displaySurface: 'monitor'}, audio: false});
    const track = screen.getVideoTracks()[0];
    const surface = track.getSettings().displaySurface;
    if (surface && surface !== 'monitor') throw new Error('Choose an entire screen in the browser picker.');
    track.onended = stop;
    $('preview').srcObject = screen;
    $('stop').disabled = false;
    playbackContext ??= new AudioContext();
    await playbackContext.resume();
    const ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`);
    socket = ws;
    status('Connecting');
    ws.onmessage = event => {
      if (socket !== ws) return;
      const msg = JSON.parse(event.data);
      if (msg.type === 'ready') {
        status(msg.demo ? 'Sharing · demo mode' : 'Sharing · Gemini connected');
        $('mic').disabled = $('send').disabled = false;
        frameTimer = setInterval(() => sendFrame().catch(() => {}), 1000);
        sendFrame().catch(() => {});
      } else if (msg.type === 'audio') playAudio(msg.data);
      else if (msg.type === 'interrupted') stopPlayback();
      else if (msg.type === 'transcript') log('Assistant', msg.text);
      else if (msg.type === 'user_transcript') log('You', msg.text);
      else if (msg.type === 'error' || msg.type === 'status') log('Status', msg.text);
    };
    ws.onclose = () => { if (socket === ws) { stop(); status('Connection closed'); } };
    ws.onerror = () => { if (socket === ws) log('Status', 'WebSocket connection failed.'); };
  } catch (error) {
    stop();
    status(error.message || 'Screen sharing was cancelled.');
  }
};
$('stop').onclick = stop;
$('mic').onclick = async () => {
  if (microphone) {
    microphone.getTracks().forEach(t => t.stop());
    captureNode?.disconnect();
    captureContext?.close().catch(() => {});
    microphone = captureNode = captureContext = undefined;
    $('mic').textContent = 'Enable microphone';
    return;
  }
  const token = generation;
  $('mic').disabled = true;
  try {
    const stream = await navigator.mediaDevices.getUserMedia({audio: {channelCount: 1, echoCancellation: true}});
    if (token !== generation) { stream.getTracks().forEach(t => t.stop()); return; }
    microphone = stream;
    captureContext = new AudioContext();
    await captureContext.audioWorklet.addModule('/pcm-worklet.js');
    if (token !== generation) return;
    captureNode = new AudioWorkletNode(captureContext, 'pcm-capture');
    captureNode.port.onmessage = ({data}) => {
      if (socket?.readyState === WebSocket.OPEN && socket.bufferedAmount < 500000) socket.send(mediaPacket(2, data));
    };
    const source = captureContext.createMediaStreamSource(stream);
    source.connect(captureNode);
    // The worklet produces silence, keeping the graph active without microphone feedback.
    captureNode.connect(captureContext.destination);
    await captureContext.resume();
    $('mic').textContent = 'Disable microphone';
  } catch (error) {
    microphone?.getTracks().forEach(t => t.stop());
    captureContext?.close().catch(() => {});
    microphone = captureContext = captureNode = undefined;
    log('Status', error.message);
  } finally { if (token === generation && socket?.readyState === WebSocket.OPEN) $('mic').disabled = false; }
};
$('question').onsubmit = event => {
  event.preventDefault();
  const text = $('prompt').value.trim();
  if (!text || socket?.readyState !== WebSocket.OPEN) return;
  socket.send(JSON.stringify({type: 'text', text}));
  log('You', text);
  $('prompt').value = '';
};
$('sound').onchange = () => { if (!$('sound').checked) stopPlayback(); };
window.addEventListener('pagehide', stop);
