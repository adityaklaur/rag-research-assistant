const state = {
  sessionId: localStorage.getItem('rag_session_id') || crypto.randomUUID(),
  busy: false,
};
localStorage.setItem('rag_session_id', state.sessionId);

const el = (id) => document.getElementById(id);
const fileInput = el('fileInput');
const uploadBtn = el('uploadBtn');
const selectedFiles = el('selectedFiles');
const uploadMessage = el('uploadMessage');
const documentList = el('documentList');
const chatMessages = el('chatMessages');
const questionInput = el('questionInput');
const sendBtn = el('sendBtn');
const chatError = el('chatError');

function setText(node, text, className = '') {
  node.textContent = text;
  node.className = `message ${className}`.trim();
}

async function api(path, options = {}) {
  const response = await fetch(path, options);
  let data = null;
  try { data = await response.json(); } catch { data = {}; }
  if (!response.ok) {
    throw new Error(data.detail || data.message || `Request failed (${response.status})`);
  }
  return data;
}

async function loadHealth() {
  const badge = el('statusBadge');
  try {
    const data = await api('/health');
    if (data.status !== 'ok') {
      badge.textContent = `Missing: ${data.missing_dependencies.join(', ')}`;
      badge.className = 'status status-error';
    } else if (!data.configured) {
      badge.textContent = 'Gemini key not configured';
      badge.className = 'status status-warn';
    } else {
      badge.textContent = `Ready · ${data.generation_model}`;
      badge.className = 'status status-ok';
    }
  } catch (err) {
    badge.textContent = 'Backend unavailable';
    badge.className = 'status status-error';
  }
}

function renderSelectedFiles() {
  const names = [...fileInput.files].map((file) => file.name);
  selectedFiles.textContent = names.length ? names.join(' · ') : '';
}

async function loadDocuments() {
  try {
    const data = await api('/documents');
    const docs = data.documents || [];
    documentList.replaceChildren();
    if (!docs.length) {
      const p = document.createElement('p');
      p.className = 'muted';
      p.textContent = 'No documents indexed yet.';
      documentList.appendChild(p);
      return;
    }
    docs.forEach((doc) => {
      const row = document.createElement('div');
      row.className = 'document';
      const info = document.createElement('div');
      const title = document.createElement('strong');
      title.textContent = doc.file;
      const meta = document.createElement('span');
      meta.textContent = `${doc.chunks} indexed chunk${doc.chunks === 1 ? '' : 's'}`;
      info.append(title, meta);
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.title = `Remove ${doc.file}`;
      remove.textContent = 'Remove';
      remove.addEventListener('click', async () => {
        if (!confirm(`Remove ${doc.file} from the index?`)) return;
        try {
          await api(`/documents/${encodeURIComponent(doc.file)}`, { method: 'DELETE' });
          await loadDocuments();
        } catch (err) {
          setText(uploadMessage, err.message, 'error');
        }
      });
      row.append(info, remove);
      documentList.appendChild(row);
    });
  } catch (err) {
    documentList.innerHTML = '';
    const p = document.createElement('p');
    p.className = 'muted';
    p.textContent = err.message;
    documentList.appendChild(p);
  }
}

async function uploadFiles() {
  const files = [...fileInput.files];
  if (!files.length || state.busy) {
    if (!files.length) setText(uploadMessage, 'Choose at least one file.', 'error');
    return;
  }

  const form = new FormData();
  files.forEach((file) => form.append('files', file));
  state.busy = true;
  uploadBtn.disabled = true;
  uploadBtn.textContent = 'Indexing…';
  setText(uploadMessage, 'Uploading and generating embeddings…');

  try {
    const data = await api('/upload', { method: 'POST', body: form });
    const summary = data.files.map((f) => `${f.file}: ${f.chunks} chunks`).join(' · ');
    setText(uploadMessage, summary || data.message, 'success');
    fileInput.value = '';
    renderSelectedFiles();
    await loadDocuments();
  } catch (err) {
    setText(uploadMessage, err.message, 'error');
  } finally {
    state.busy = false;
    uploadBtn.disabled = false;
    uploadBtn.textContent = 'Upload & Index';
  }
}

function ensureChatStarted() {
  const empty = chatMessages.querySelector('.empty-state');
  if (empty) empty.remove();
}

function addMessage(role, text, sources = []) {
  ensureChatStarted();
  const row = document.createElement('div');
  row.className = `message-row ${role}`;
  const bubble = document.createElement('div');
  bubble.className = 'bubble';
  const content = document.createElement('div');
  content.textContent = text;
  bubble.appendChild(content);

  if (role === 'assistant' && sources.length) {
    const sourceBox = document.createElement('div');
    sourceBox.className = 'sources';
    const seen = new Set();
    sources.forEach((source) => {
      const key = `${source.source}:${source.chunk_index}`;
      if (seen.has(key)) return;
      seen.add(key);
      const chip = document.createElement('span');
      chip.className = 'source-chip';
      chip.textContent = `${source.source} · chunk ${source.chunk_index}`;
      sourceBox.appendChild(chip);
    });
    bubble.appendChild(sourceBox);
  }
  row.appendChild(bubble);
  chatMessages.appendChild(row);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

async function ask(question) {
  const q = question.trim();
  if (!q || state.busy) return;
  state.busy = true;
  sendBtn.disabled = true;
  questionInput.disabled = true;
  chatError.textContent = '';
  addMessage('user', q);
  questionInput.value = '';

  const loadingRow = document.createElement('div');
  loadingRow.className = 'message-row assistant';
  const loadingBubble = document.createElement('div');
  loadingBubble.className = 'bubble';
  loadingBubble.textContent = 'Searching your documents…';
  loadingRow.appendChild(loadingBubble);
  chatMessages.appendChild(loadingRow);
  chatMessages.scrollTop = chatMessages.scrollHeight;

  try {
    const data = await api('/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: q, session_id: state.sessionId }),
    });
    loadingRow.remove();
    addMessage('assistant', data.answer, data.sources || []);
  } catch (err) {
    loadingRow.remove();
    chatError.textContent = err.message;
  } finally {
    state.busy = false;
    sendBtn.disabled = false;
    questionInput.disabled = false;
    questionInput.focus();
  }
}

async function clearChat() {
  try { await api(`/history/${encodeURIComponent(state.sessionId)}`, { method: 'DELETE' }); } catch {}
  chatMessages.innerHTML = `
    <div class="empty-state">
      <div class="spark">✦</div>
      <h3>Ask your documents</h3>
      <p>Upload a file, then ask for a summary, key findings, methodology, definitions, or evidence.</p>
    </div>`;
  chatError.textContent = '';
}

fileInput.addEventListener('change', renderSelectedFiles);
uploadBtn.addEventListener('click', uploadFiles);
el('refreshDocsBtn').addEventListener('click', loadDocuments);
el('clearBtn').addEventListener('click', clearChat);
el('chatForm').addEventListener('submit', (event) => {
  event.preventDefault();
  ask(questionInput.value);
});
questionInput.addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault();
    el('chatForm').requestSubmit();
  }
});
document.querySelectorAll('[data-prompt]').forEach((button) => {
  button.addEventListener('click', () => ask(button.dataset.prompt || ''));
});

loadHealth();
loadDocuments();
