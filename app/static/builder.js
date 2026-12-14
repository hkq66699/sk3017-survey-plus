/* 问卷编辑器：动态增删题目/选项，保存时提交 JSON 到后端 */
const TYPE_LABEL = { single: '单选题', multiple: '多选题', text: '填空题' };
let questions = [];

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function addQuestion(qtype, data) {
  questions.push(data || { qtype, title: '', required: true, options: qtype === 'text' ? [] : ['', ''] });
  render();
}

function render() {
  const box = document.getElementById('questions');
  box.innerHTML = '';
  questions.forEach((q, qi) => {
    const card = el('div', 'card q-card');
    const head = el('div', 'q-head');
    head.appendChild(el('span', 'tag tag-blue', `${qi + 1}. ${TYPE_LABEL[q.qtype]}`));

    const ops = el('div', 'q-ops');
    if (!LOCKED) {
      const req = el('label', 'req-label');
      const cb = el('input'); cb.type = 'checkbox'; cb.checked = q.required;
      cb.onchange = () => q.required = cb.checked;
      req.appendChild(cb); req.appendChild(document.createTextNode(' 必填'));
      ops.appendChild(req);
      if (qi > 0) {
        const up = el('button', 'btn btn-sm', '↑');
        up.onclick = () => { [questions[qi - 1], questions[qi]] = [questions[qi], questions[qi - 1]]; render(); };
        ops.appendChild(up);
      }
      if (qi < questions.length - 1) {
        const down = el('button', 'btn btn-sm', '↓');
        down.onclick = () => { [questions[qi + 1], questions[qi]] = [questions[qi], questions[qi + 1]]; render(); };
        ops.appendChild(down);
      }
      const del = el('button', 'btn btn-sm btn-danger', '删除本题');
      del.onclick = () => { questions.splice(qi, 1); render(); };
      ops.appendChild(del);
    }
    head.appendChild(ops);
    card.appendChild(head);

    const title = el('input', 'q-title');
    title.placeholder = '请输入题干';
    title.maxLength = 300;
    title.value = q.title;
    title.disabled = LOCKED;
    title.oninput = () => q.title = title.value;
    card.appendChild(title);

    if (q.qtype !== 'text') {
      q.options.forEach((opt, oi) => {
        const row = el('div', 'opt-row');
        row.appendChild(el('span', 'opt-icon', q.qtype === 'single' ? '○' : '☐'));
        const inp = el('input');
        inp.value = opt; inp.placeholder = `选项 ${oi + 1}`; inp.maxLength = 200;
        inp.disabled = LOCKED;
        inp.oninput = () => q.options[oi] = inp.value;
        row.appendChild(inp);
        if (!LOCKED && q.options.length > 2) {
          const rm = el('button', 'btn btn-sm', '✕');
          rm.onclick = () => { q.options.splice(oi, 1); render(); };
          row.appendChild(rm);
        }
        card.appendChild(row);
      });
      if (!LOCKED && q.options.length < 20) {
        const add = el('button', 'btn btn-sm', '＋ 添加选项');
        add.onclick = () => { q.options.push(''); render(); };
        card.appendChild(add);
      }
    } else {
      card.appendChild(el('p', 'muted', '填写者将看到一个文本输入框'));
    }
    box.appendChild(card);
  });
}

async function save() {
  const msg = document.getElementById('save-msg');
  const payload = {
    id: INIT.id,
    title: document.getElementById('f-title').value,
    description: document.getElementById('f-desc').value,
    deadline: document.getElementById('f-deadline').value,
    questions,
  };
  msg.textContent = '保存中…';
  try {
    const res = await fetch('/survey/save', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!data.ok) { msg.textContent = '❌ ' + data.msg; msg.className = 'error-text'; return; }
    INIT.id = data.id;
    msg.className = 'success-text';
    msg.innerHTML = '';
    msg.appendChild(document.createTextNode('✅ 已保存！填写链接：'));
    const a = el('a', '', data.fill_url);
    a.href = data.fill_url; a.target = '_blank';
    msg.appendChild(a);
    const back = el('a', 'btn btn-sm', '返回列表');
    back.href = '/';
    msg.appendChild(back);
  } catch (err) {
    msg.textContent = '❌ 网络错误，保存失败，请重试';
    msg.className = 'error-text';
  }
}

document.getElementById('f-title').value = INIT.title || '';
document.getElementById('f-desc').value = INIT.description || '';
document.getElementById('f-deadline').value = INIT.deadline || '';
questions = INIT.questions || [];
render();
document.getElementById('btn-save').onclick = save;