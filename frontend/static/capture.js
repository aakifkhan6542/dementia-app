/* Camera + microphone capture.
   - One MediaStream (camera + microphone) is opened in the room-check step and kept until the
     check-in ends. A hidden <video id="capVid"> plays it; frames are grabbed from that element, so
     re-rendering the page never interrupts capture.
   - Camera frames are un-mirrored 640 px wide JPEGs (the server mirrors them for the gaze test,
     exactly as the desktop app does).
   - Voice is recorded as raw PCM (echo cancellation / noise suppression / auto-gain off, like the
     desktop app's plain sounddevice stream) and sent as a 16-bit mono WAV at the device sample rate;
     the server resamples to 22.05 kHz. */
const Capture = (() => {
  let stream = null, audioCtx = null, analyser = null, srcNode = null;
  const canvas = document.createElement('canvas');
  const small = document.createElement('canvas');
  const vid = () => document.getElementById('capVid');

  async function start() {
    if (stream && stream.active) return stream;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      throw new Error('This browser cannot use the camera. Open the app at http://localhost:5000 in a current Chrome, Edge or Firefox.');
    }
    stream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: 'user' },
      audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 },
    });
    const v = vid();
    v.srcObject = stream;
    await v.play().catch(() => {});
    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    if (audioCtx.state === 'suspended') await audioCtx.resume().catch(() => {});
    srcNode = audioCtx.createMediaStreamSource(new MediaStream(stream.getAudioTracks()));
    analyser = audioCtx.createAnalyser();
    analyser.fftSize = 2048;
    srcNode.connect(analyser);
    return stream;
  }

  function stop() {
    if (stream) stream.getTracks().forEach((t) => t.stop());
    stream = null;
    if (audioCtx) audioCtx.close().catch(() => {});
    audioCtx = analyser = srcNode = null;
    const v = vid();
    if (v) v.srcObject = null;
  }

  const active = () => !!(stream && stream.active);

  /** Show the live camera in any <video data-live> inside root (mirrored by CSS). */
  function attach(root) {
    root.querySelectorAll('video[data-live]').forEach((el) => {
      if (stream && el.srcObject !== stream) { el.srcObject = stream; el.play().catch(() => {}); }
    });
  }

  let lastMs = null;
  function captureMs() { return lastMs; }

  /** One JPEG frame, 640 px wide, not mirrored. */
  function grabFrame() {
    const v = vid();
    if (!v || !v.videoWidth) return Promise.reject(new Error('The camera is not ready.'));
    const w = 640, h = Math.round(640 * v.videoHeight / v.videoWidth);
    canvas.width = w; canvas.height = h;
    canvas.getContext('2d').drawImage(v, 0, 0, w, h);
    lastMs = performance.now();                 // sent with the frame so the server times it by capture, not arrival
    return new Promise((resolve, reject) => canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('Could not read a camera frame.'))), 'image/jpeg', 0.8));
  }

  /** Average brightness 0-255 of the current camera image. */
  function brightness() {
    const v = vid();
    if (!v || !v.videoWidth) return null;
    small.width = 64; small.height = 48;
    const ctx = small.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(v, 0, 0, 64, 48);
    const d = ctx.getImageData(0, 0, 64, 48).data;
    let sum = 0;
    for (let i = 0; i < d.length; i += 4) sum += 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2];
    return sum / (d.length / 4);
  }

  /** RMS level (0-1) of the microphone right now. */
  function micLevel() {
    if (!analyser) return 0;
    const buf = new Float32Array(analyser.fftSize);
    analyser.getFloatTimeDomainData(buf);
    let s = 0;
    for (let i = 0; i < buf.length; i++) s += buf[i] * buf[i];
    return Math.sqrt(s / buf.length);
  }

  function encodeWav(chunks, sampleRate) {
    let n = 0;
    chunks.forEach((c) => (n += c.length));
    const buf = new ArrayBuffer(44 + n * 2);
    const dv = new DataView(buf);
    const str = (o, t) => { for (let i = 0; i < t.length; i++) dv.setUint8(o + i, t.charCodeAt(i)); };
    str(0, 'RIFF'); dv.setUint32(4, 36 + n * 2, true); str(8, 'WAVE'); str(12, 'fmt ');
    dv.setUint32(16, 16, true); dv.setUint16(20, 1, true); dv.setUint16(22, 1, true);
    dv.setUint32(24, sampleRate, true); dv.setUint32(28, sampleRate * 2, true);
    dv.setUint16(32, 2, true); dv.setUint16(34, 16, true); str(36, 'data'); dv.setUint32(40, n * 2, true);
    let o = 44;
    for (const c of chunks) {
      for (let i = 0; i < c.length; i++) {
        const x = Math.max(-1, Math.min(1, c[i]));
        dv.setInt16(o, x < 0 ? x * 0x8000 : x * 0x7fff, true);
        o += 2;
      }
    }
    return new Blob([buf], { type: 'audio/wav' });
  }

  /** Records the microphone until stop() is called. */
  class Recorder {
    constructor() { this.chunks = []; this.node = null; this.sink = null; this.samples = 0; }
    get sampleRate() { return audioCtx.sampleRate; }
    get seconds() { return this.samples / audioCtx.sampleRate; }
    async start() {
      if (!audioCtx || !srcNode) throw new Error('The microphone is not ready.');
      if (audioCtx.state === 'suspended') await audioCtx.resume();
      const onData = (f32) => { this.chunks.push(f32); this.samples += f32.length; };
      if (audioCtx.audioWorklet && window.AudioWorkletNode) {
        const code = 'class R extends AudioWorkletProcessor{process(i){const c=i[0]&&i[0][0];if(c)this.port.postMessage(c.slice(0));return true}}registerProcessor("crat-rec",R)';
        const url = URL.createObjectURL(new Blob([code], { type: 'application/javascript' }));
        await audioCtx.audioWorklet.addModule(url);
        URL.revokeObjectURL(url);
        this.node = new AudioWorkletNode(audioCtx, 'crat-rec');
        this.node.port.onmessage = (e) => onData(e.data);
      } else {                                           // older browsers
        this.node = audioCtx.createScriptProcessor(4096, 1, 1);
        this.node.onaudioprocess = (e) => onData(new Float32Array(e.inputBuffer.getChannelData(0)));
      }
      this.sink = audioCtx.createGain();                  // keeps the node pulled without playing the mic aloud
      this.sink.gain.value = 0;
      srcNode.connect(this.node);
      this.node.connect(this.sink);
      this.sink.connect(audioCtx.destination);
    }
    stop() {
      try { srcNode.disconnect(this.node); } catch (e) { /* already disconnected */ }
      try { this.node.disconnect(); this.sink.disconnect(); } catch (e) { /* ignore */ }
      if (this.node && this.node.port) this.node.port.onmessage = null;
      const wav = encodeWav(this.chunks, audioCtx.sampleRate);
      this.chunks = [];
      return wav;
    }
    cancel() { this.stop(); }
  }

  return { start, stop, active, attach, grabFrame, captureMs, brightness, micLevel, Recorder, encodeWav };
})();
