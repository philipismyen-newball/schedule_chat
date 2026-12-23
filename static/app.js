const form = document.querySelector('#form');
const input = document.querySelector('#input');
const messages = document.querySelector('#messages');
const send = document.querySelector('#send');
const history = [];
function append(role, text, error = false) {
  document.querySelector('.intro')?.remove();
  const row = document.createElement('div'); row.className = `row ${role}${error ? ' error' : ''}`;
  const bubble = document.createElement('div'); bubble.className = 'bubble'; bubble.textContent = text;
  row.appendChild(bubble); messages.appendChild(row); messages.scrollTop = messages.scrollHeight;
  return row;
}
document.querySelectorAll('.examples button').forEach(button => button.addEventListener('click', () => { input.value = button.textContent; input.focus(); }));
input.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); } });
form.addEventListener('submit', async e => {
  e.preventDefault(); const text = input.value.trim(); if (!text || send.disabled) return;
  append('user', text); input.value = ''; send.disabled = true;
  const pending = append('assistant', '正在处理…');
  try {
    const res = await fetch('/api/chat', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({message:text, history:history.slice(-20)})});
    const data = await res.json(); pending.remove();
    if (!res.ok) { append('assistant', data.error || '请求失败，请重试。', true); return; }
    append('assistant', data.reply); history.push({role:'user', content:text}, {role:'assistant', content:data.reply});
  } catch (_) { pending.remove(); append('assistant', '网络连接失败，请检查服务是否运行；也请先查询日程确认是否已写入。', true); }
  finally { send.disabled = false; input.focus(); }
});
