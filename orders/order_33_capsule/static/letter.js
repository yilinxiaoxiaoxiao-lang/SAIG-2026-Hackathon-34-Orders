function renderChips(chips, source) {
  $('chipHint').textContent = source ? '✨ 根据刚才对话实时生成' + (source === 'offline_fallback' ? ' · 本地建议' : '') : '从一句话开始 · 点击填入后可修改';
  $('chipsBox').replaceChildren(...chips.map(text => {
    const button = document.createElement('button');
    button.className = 'chip';
    button.textContent = text;
    button.onclick = () => { $('chatInput').value = text; $('chatInput').focus(); };
    return button;
  }));
}

function invalidatePreview() {
  $('confirmSealChk').checked = false;
  $('memorialBox').classList.add('hidden');
  $('reviewMsg').textContent = '';
}
function syncPaperPreview() {
  $('paperNick').textContent = $('nicknameInput').value.trim() || '我';
  if (rawMode) return;
  $('paperTitle').value = $('letterTitle').value;
  $('paperBody').textContent = $('letterBody').value;
  invalidatePreview();
}
function bindPaper() {
  for (const id of ['paperTitle','paperBody','letterTitle','letterBody']) {
    $(id).addEventListener('input', () => { editRevision++; manuallyEdited = true; });
  }
  $('paperTitle').oninput = () => { $('letterTitle').value = $('paperTitle').value; invalidatePreview(); };
  $('paperBody').oninput = () => {
    $('letterBody').value = $('paperBody').innerText;
    invalidatePreview();
  };
  $('themeSelect').onchange = invalidatePreview;
}
function goSeal() {
  if (!draftId) return;
  $('reviewPanel').classList.remove('hidden');
  setStep(3);
  $('passcodeInput').focus({preventScroll:true});
  $('passcodeInput').parentElement.scrollIntoView({behavior:'smooth',block:'center'});
}
function busy(value) {
  for(const id of ['sendBtn','orgBtn','polish','sealBtn']) $(id).disabled = value;
  document.querySelectorAll('[onclick="startNewDraft()"]').forEach(b => b.disabled = value);
}
function lockPaper(locked) {
  showVersion(false);
  if (locked) {
    $('paperBody').contentEditable = 'false';
    $('paperTitle').readOnly = true;
    $('goSeal').disabled = $('paperWax').disabled = true;
    $('paperNote').textContent = '已封存 · 只读';
  }
  $('aiVersion').disabled = locked;
  $('rawVersion').disabled = locked || !rawBody;
}

let reading;
function stopReading() {
  if (reading) {
    reading.abort();
    reading = null;
    window.speechSynthesis?.cancel();
  }
  $('read').textContent = '🔊 朗读这封信';
}
async function readLetter() {
  if (reading) return stopReading();
  if (!$('letterBody').value.trim()) return alert('请先写下正文');
  const task = reading = new AbortController();
  $('read').textContent = '■ 停止朗读';
  const text = $('letterTitle').value + '\n' + $('letterBody').value;
  let local = false;
  try {
    for (const part of text.match(/[\s\S]{1,220}/gu)) {
      if (task.signal.aborted) return;
      if (!part.trim()) continue;
      if (!local) {
        try {
          const response = await fetch('/api/media/tts', {method:'POST',signal:task.signal,
            headers:{'Content-Type':'application/json'},body:JSON.stringify({text:part})});
          if (!response.ok) throw Error();
          const url = URL.createObjectURL(await response.blob());
          try {
            if (task.signal.aborted) return;
            await new Promise((resolve,reject)=>{
              const audio = new Audio(url);
              task.signal.addEventListener('abort',()=>{audio.pause();resolve();},{once:true});
              audio.onended = resolve;
              audio.onerror = reject;
              audio.play().catch(reject);
            });
          } finally { URL.revokeObjectURL(url); }
          continue;
        } catch { local = true; }
      }
      if (task.signal.aborted) return;
      $('read').textContent = '■ 停止本机朗读';
      await new Promise((resolve,reject)=>{
        const voice = new SpeechSynthesisUtterance(part);
        voice.lang = 'zh-CN';
        voice.onend = resolve;
        voice.onerror = reject;
        speechSynthesis.speak(voice);
      });
    }
  } catch { if (!task.signal.aborted) alert('未能播放，请检查浏览器中文语音和声音权限。'); }
  finally { if (task === reading) stopReading(); }
}

function exportLetter() {
  const canvas = document.createElement('canvas'), ctx = canvas.getContext('2d');
  const body = $('letterBody').value;
  if (!body.trim()) return alert('请先写下正文');
  const font = '30px SimSun,serif', heading = 'bold 42px SimSun,serif';
  function wrap(text, style, width) {
    ctx.font = style;
    const lines = [];
    for (const paragraph of text.split('\n')) {
      let line = '';
      for (const ch of paragraph) {
        if (ctx.measureText(line+ch).width > width) { lines.push(line); line=''; }
        line += ch;
      }
      lines.push(line);
    }
    return lines;
  }
  const titles = wrap($('letterTitle').value,heading,840);
  const lines = wrap(body,font,1160);
  const top = 210 + titles.length*62;
  const height = Math.max(1660,top+lines.length*54+250);
  if (height > 32000) return alert('空行过多，请减少空行再导出。');
  canvas.width = 1360; canvas.height = height;
  const paper = ctx.createLinearGradient(0,0,0,height);
  paper.addColorStop(0,'#fbf5e6'); paper.addColorStop(1,'#f1e4c8');
  ctx.fillStyle=paper;ctx.fillRect(0,0,1360,height);
  ctx.fillStyle='#826649';ctx.font='24px Georgia';
  ctx.fillText('MARK   /   TIME CAPSULE      ·      2026 — 2036',100,104);
  ctx.save();ctx.translate(1110,132);ctx.rotate(.09);
  ctx.strokeStyle=ctx.fillStyle='#982f29';ctx.lineWidth=3;ctx.setLineDash([9,6]);
  ctx.strokeRect(-138,-66,276,132);ctx.textAlign='center';ctx.font='bold 32px SimSun';
  ctx.fillText($('paperStamp').textContent,0,-9);ctx.font='22px SimSun';
  ctx.fillText(document.querySelector('.postmark small').textContent,0,35);ctx.restore();
  ctx.font=heading;ctx.fillStyle='#36281c';
  titles.forEach((line,i)=>ctx.fillText(line,100,191+i*62));
  ctx.font=font;
  for(let y=top+12;y<height-200;y+=54) {ctx.fillStyle='#97733c38';ctx.fillRect(100,y,1160,1);}
  ctx.fillStyle='#36281c';
  lines.forEach((line,i)=>ctx.fillText(line,100,top+i*54));
  ctx.fillText('落款  '+$('paperNick').textContent,100,height-126,900);
  ctx.fillStyle='#932c26';ctx.beginPath();ctx.arc(1170,height-134,78,0,2*Math.PI);ctx.fill();
  ctx.strokeStyle='#e8b98a';ctx.beginPath();ctx.arc(1170,height-134,69,0,2*Math.PI);ctx.stroke();
  ctx.fillStyle='#ffeed0';ctx.textAlign='center';ctx.font='bold 36px SimSun';
  ctx.fillText($('paperWax').textContent,1170,height-121);
  canvas.toBlob(blob=>{
    if (!blob) return alert('导出失败，请缩短信件后重试');
    const link = document.createElement('a');
    link.href=URL.createObjectURL(blob);link.download='Mark-2036.png';link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),30000);
  });
}
let rawBody = '', turns = 0, editRevision = 0, manuallyEdited = false;
let letterNote = '', rawMode = false;

function resetVersions() {
  rawBody = '';
  turns = 0;
  manuallyEdited = false;
  letterNote = '从左边聊起，或点击正文直接写信';
  showVersion(false);
}
function showVersion(raw) {
  rawMode = raw;
  $('aiVersion').setAttribute('aria-pressed', String(!raw));
  $('rawVersion').setAttribute('aria-pressed', String(raw));
  $('rawVersion').disabled = !rawBody;
  $('paperBody').contentEditable = raw ? 'false' : 'plaintext-only';
  $('paperTitle').readOnly = raw;
  $('paperNote').textContent = raw ? '逐字保留每轮发言 · 仅供对照，封存以书信版为准' : letterNote;
  $('paperTitle').value = raw ? '我的原话 · ' + turns + ' 轮对话' : $('letterTitle').value;
  $('paperBody').textContent = raw ? rawBody : $('letterBody').value;
  $('paperBody').scrollTop = 0;
  for (const id of ['read','export','goSeal','paperWax']) $(id).disabled = raw;
}
function applyLetter(letter, preserve) {
  rawBody = letter.raw_body;
  if (preserve) {
    letterNote = '已保留你的手改稿 · 新对话已收入原话，点击重新润色可合并';
  } else {
    $('letterTitle').value = letter.title;
    $('letterBody').value = letter.body;
    manuallyEdited = false;
    letterNote = letter.source === 'offline_fallback' ? '本次 AI 转写未成功 · 已保留原文，可重新润色'
      : (turns ? '✨ AI 已根据 ' + turns + ' 轮对话自动转写为书信' : '✨ AI 已润色书信') + ' · 点击正文可自由微调';
  }
  showVersion(false);
  invalidatePreview();
}
