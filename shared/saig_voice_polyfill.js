(() => {
  "use strict";
  let active;
  const release = stream => stream?.getTracks().forEach(track => track.stop());
  const VIRTUAL_MIC = /steam|virtual|虚拟|网易|cable|voicemeeter|nvidia|stereo mix|立体声混音|oculus/i;
  const REAL_MIC = /阵列|array|intel|英特尔|realtek|microphone|麦克风|usb|headset|earphone/i;

  async function pickRealMicStream() {
    let stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    try {
      const track = stream.getAudioTracks()[0];
      const curLabel = track?.label || "";
      if (VIRTUAL_MIC.test(curLabel)) {
        const devs = (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === "audioinput" && d.deviceId);
        const preferred = devs.find(d => !VIRTUAL_MIC.test(d.label) && REAL_MIC.test(d.label))
          || devs.find(d => !VIRTUAL_MIC.test(d.label) && d.deviceId !== "default" && d.deviceId !== "communications");
        if (preferred) {
          release(stream);
          stream = await navigator.mediaDevices.getUserMedia({ audio: { deviceId: { exact: preferred.deviceId } } });
        }
      }
    } catch {}
    return stream;
  }

  class LocalRecognition extends EventTarget {
    lang = "zh-CN";
    interimResults = false;
    continuous = false;
    maxAlternatives = 1;
    onstart = null;
    onresult = null;
    onerror = null;
    onend = null;

    emit(type, fields = {}) {
      const event = Object.assign(new Event(type), fields);
      this.dispatchEvent(event);
      try { this["on" + type]?.(event); } catch (err) { console.error(err); }
    }

    start() {
      if (this.session) throw new DOMException("Already recording", "InvalidStateError");
      active?.abort();
      active = this;
      const s = this.session = { controller: new AbortController(), chunks: [] };
      const panel = s.panel = document.createElement("div");
      panel.style.cssText = "position:fixed;bottom:6vh;left:50%;transform:translateX(-50%);z-index:2147483647;display:flex;align-items:center;gap:12px;background:#172535;color:white;padding:12px 18px;border-radius:20px;box-shadow:0 6px 24px #0004;font:15px system-ui;white-space:nowrap";
      s.label = document.createElement("span");
      s.label.textContent = "等待麦克风授权…";
      panel.append(s.label);
      const button = (name, action) => {
        const b = document.createElement("button");
        b.type = "button";
        b.textContent = name;
        b.style.cssText = "all:initial;cursor:pointer;background:white;color:#172535;padding:7px 12px;border-radius:15px;font:14px system-ui";
        b.onclick = action;
        panel.append(b);
        return b;
      };
      s.stop = button("结束录音", () => this.stop());
      button("取消", () => this.abort());
      (document.querySelector("dialog[open]") || document.body).append(panel);
      this.record(s);
    }

    async record(s) {
      try {
        const stream = await pickRealMicStream();
        if (s !== this.session) return release(stream);
        s.stream = stream;
        const micName = (stream.getAudioTracks()[0]?.label || "麦克风").slice(0, 18);
        const rec = s.rec = new MediaRecorder(stream);
        rec.ondataavailable = e => { if (e.data.size) s.chunks.push(e.data); };
        rec.onerror = () => this.finish(s, "audio-capture");
        rec.onstop = () => this.upload(s);
        rec.start(250);
        const start = Date.now();
        const tick = () => {
          const elapsed = Math.floor((Date.now() - start) / 1000);
          s.label.textContent = "🔴 录音中 00:" + String(elapsed).padStart(2, "0") + " · " + micName;
        };
        tick();
        s.timer = setInterval(tick, 250);
        s.limit = setTimeout(() => this.stop(), 15000);
        this.emit("start");
      } catch (err) {
        this.finish(s, err.name === "NotAllowedError" ? "not-allowed" : "audio-capture");
      }
    }

    stop() {
      const s = this.session;
      if (!s || s.uploading) return;
      if (!s.rec) return this.abort();
      if (s.rec.state !== "inactive") s.rec.stop();
      release(s.stream);
    }

    abort() { if (this.session) this.finish(this.session, "aborted"); }

    async upload(s) {
      if (s !== this.session) return;
      s.uploading = true;
      clearInterval(s.timer);
      clearTimeout(s.limit);
      release(s.stream);
      s.label.textContent = "正在识别…";
      s.stop.remove();
      const type = s.chunks[0]?.type || s.rec.mimeType;
      const ext = type.includes("ogg") ? "ogg" : type.includes("mp4") ? "m4a" : "webm";
      const form = new FormData();
      form.append("file", new Blob(s.chunks, { type }), "speech." + ext);
      s.limit = setTimeout(() => this.finish(s, "network"), 60000);
      try {
        const response = await fetch("http://127.0.0.1:8000/api/media/stt", {
          method: "POST", body: form, signal: s.controller.signal
        });
        const data = await response.json();
        if (!response.ok || !data.ok) return this.finish(s, "network", data.detail);
        const text = data.text?.trim();
        if (!text) return this.finish(s, "no-speech");
        this.finish(s, null, text);
      } catch { this.finish(s, "network"); }
    }

    finish(s, error, text) {
      if (this.session !== s) return;
      this.session = active = null;
      clearTimeout(s.limit);
      clearInterval(s.timer);
      s.controller.abort();
      if (s.rec?.state === "recording") s.rec.stop();
      release(s.stream);
      s.panel.remove();
      if (error) this.emit("error", { error, message: text || error });
      else {
        const result = Object.assign([{ transcript: text, confidence: 1 }], { isFinal: true });
        this.emit("result", { resultIndex: 0, results: [result] });
      }
      this.emit("end");
    }
  }
  window.SpeechRecognition = window.webkitSpeechRecognition = LocalRecognition;
})();
