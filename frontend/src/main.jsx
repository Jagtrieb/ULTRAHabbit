import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { request } from './api.js';
import { Admin, Board } from './board.jsx';
import { ArticleForm, Auth, Modal, Notice } from './forms.jsx';
import { appendSubtask, groupSubtasks, readSubtasks } from './subtasks.js';
import './style.css';

const sessionKey = 'ultrapunlisher-token';
const inviteFromLocation = () => {
  const match = /^#share\/(\d+)\/([\w-]{43})$/.exec(location.hash);
  return match ? { id: Number(match[1]), share: match[2] } : null;
};

function NewBoard({ token, onCreated, onClose }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const clientId = useRef(crypto.randomUUID());

  async function submit(event) {
    event.preventDefault();
    const name = new FormData(event.currentTarget).get('name').trim();
    if (!name) return;
    setBusy(true);
    setError('');
    try {
      const board = await request('/boards', {
        token, method: 'POST', body: { name, client_id: clientId.current },
      });
      onCreated(board);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return <Modal title="Новая доска" onClose={() => !busy && onClose()}>
    <form className="fields" onSubmit={submit}>
      <label>Название<input name="name" required maxLength={200} autoFocus /></label>
      <Notice>{error}</Notice>
      <button className="primary" disabled={busy}>Создать доску</button>
    </form>
  </Modal>;
}

function Workspace({ token, invite, onLogout }) {
  const [profile, setProfile] = useState(null);
  const [boards, setBoards] = useState([]);
  const [selection, select] = useState(null);
  const [view, setView] = useState(null);
  const [error, setError] = useState('');
  const [modal, setModal] = useState(null);
  const [localSubtasks, setLocalSubtasks] = useState({});
  const [busy, setBusy] = useState(false);
  const viewId = invite?.id ?? selection;
  const share = invite?.share;
  const loadSequence = useRef(0);

  useEffect(() => {
    setLocalSubtasks(profile?.id && viewId ? readSubtasks(profile.id, viewId) : {});
  }, [profile?.id, viewId]);

  function handleError(failure) {
    if (failure.status === 401) onLogout();
    else if (failure.name !== 'AbortError') setError(failure.message);
  }

  useEffect(() => {
    const controller = new AbortController();
    const options = { token, signal: controller.signal };
    Promise.all([request('/users/me', options), request('/boards', options)]).then(([user, items]) => {
      setProfile(user);
      setBoards(items);
      select((previous) => previous ?? items[0]?.id ?? null);
    }).catch(handleError);
    return () => controller.abort();
  }, [token]);

  async function loadBoard(id, shared, signal) {
    const sequence = ++loadSequence.current;
    try {
      const data = await request(`/boards/${id}`, { token, share: shared, signal });
      if (sequence === loadSequence.current) {
        setError('');
        setView(data);
        if (data.can_manage) {
          setBoards((previous) => previous.map((board) => board.id === id ? data.board : board));
        }
      }
    } catch (failure) {
      if (sequence === loadSequence.current) {
        if (failure.status === 404) setView(null);
        handleError(failure);
      }
    }
  }

  useEffect(() => {
    setView(null);
    setError('');
    setModal(null);
    if (!viewId) return;
    const controller = new AbortController();
    const refresh = () => loadBoard(viewId, share, controller.signal);
    refresh();
    const timer = setInterval(refresh, 12000);
    return () => {
      ++loadSequence.current;
      controller.abort();
      clearInterval(timer);
    };
  }, [viewId, share, token]);

  async function mutate(path, method, body, query = {}) {
    const search = new URLSearchParams(query);
    const suffix = search.size ? `?${search}` : '';
    try {
      const result = await request(`/boards/${viewId}${path}${suffix}`, { token, share, method, body });
      await loadBoard(viewId, share);
      return result;
    } catch (failure) {
      if (failure.status === 409 || failure.status === 404) await loadBoard(viewId, share);
      if (failure.status === 401) onLogout();
      throw failure;
    }
  }

  async function move(article, stageId) {
    setBusy(true);
    try {
      await mutate(`/tasks/${article.id}`, 'PATCH', { category_id: stageId }, { expected_usn: article.usn });
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  const stages = view ? [...view.categories].sort((a, b) => a.position - b.position || a.id - b.id) : [];
  const { childrenByTask, hiddenTaskIds } = groupSubtasks(view?.tasks ?? [], localSubtasks);
  return <>
    <header className="topbar">
      <a className="brand" href="/">ULTRApublisher</a>
      <div className="account">{profile?.username}<button className="quiet" onClick={onLogout}>Выйти</button></div>
    </header>
    <main className="workspace">
      <div className="toolbar">
        {invite ? <a href="#">← Мои доски</a> : <div className="board-picker">
          <label>Мои доски<select value={selection ?? ''} disabled={busy} onChange={(event) => select(Number(event.target.value))}>
            {boards.length === 0 && <option value="">Нет досок</option>}
            {boards.map((board) => <option key={board.id} value={board.id}>{board.name}</option>)}
          </select></label>
          <button disabled={busy} onClick={() => setModal({ type: 'new-board' })}>+ Доска</button>
        </div>}
      </div>
      <Notice>{error}</Notice>
      {view && <>
        <div className="board-heading">
          <div><h1>{view.board.name}</h1>{view.board.description && <p className="muted">{view.board.description}</p>}</div>
          {view.can_manage && <div className="actions">
            <button onClick={() => setModal({ type: 'admin' })}>Управление</button>
            <button className="primary" onClick={() => setModal({ type: 'share' })}>Поделиться</button>
          </div>}
        </div>
        <Board key={view.board.id} view={view} stages={stages} busy={busy} onMove={move}
          childrenByTask={childrenByTask} hiddenTaskIds={hiddenTaskIds}
          onEdit={(article) => setModal({ type: 'article', article })}
          onCreate={(stageId) => setModal({ type: 'article', stageId, clientId: crypto.randomUUID() })} />
      </>}
      {!view && !error && !viewId && profile && <div className="surface empty">
        <h1>Ваши доски</h1>
        <button className="primary" onClick={() => setModal({ type: 'new-board' })}>Создать доску</button>
      </div>}
      {!view && !error && (!profile || viewId) && <p role="status">Загрузка…</p>}
    </main>
    {modal?.type === 'new-board' && <NewBoard token={token} onClose={() => setModal(null)} onCreated={(board) => {
      setBoards((previous) => [...previous, board]);
      select(board.id);
      setModal(null);
    }} />}
    {['admin', 'share'].includes(modal?.type) && view?.can_manage &&
      <Admin view={view} stages={stages} shareOnly={modal.type === 'share'} mutate={mutate} onClose={() => setModal(null)} />}
    {modal?.type === 'article' && view && <ArticleForm key={modal.article?.id ?? modal.clientId}
      article={modal.article} stageId={modal.stageId} stages={stages}
      subtasks={childrenByTask.get(modal.article?.id)}
      onOpenSubtask={(article) => setModal({ type: 'article', article })}
      onAddSubtask={profile?.id && modal.article ? (title) => {
        const id = modal.article.id;
        const children = appendSubtask(profile.id, view.board.id, id, title);
        setLocalSubtasks((previous) => ({ ...previous, [id]: children }));
      } : undefined}
      onClose={() => setModal(null)}
      onSave={(body) => modal.article
        ? mutate(`/tasks/${modal.article.id}`, 'PATCH', body, { expected_usn: modal.article.usn })
        : mutate('/tasks', 'POST', { ...body, client_id: modal.clientId, position: 0 })}
      onDelete={() => mutate(`/tasks/${modal.article.id}`, 'DELETE', undefined, { expected_usn: modal.article.usn })} />}
  </>;
}

function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem(sessionKey));
  const [invite, setInvite] = useState(inviteFromLocation);
  useEffect(() => {
    const update = () => setInvite(inviteFromLocation());
    window.addEventListener('hashchange', update);
    return () => window.removeEventListener('hashchange', update);
  }, []);
  return token
    ? <Workspace key={invite ? `${invite.id}/${invite.share}` : "personal"} token={token} invite={invite} onLogout={() => { sessionStorage.removeItem(sessionKey); setToken(null); }} />
    : <Auth invited={Boolean(invite)} onLogin={(value) => { sessionStorage.setItem(sessionKey, value); setToken(value); }} />;
}

createRoot(document.getElementById('root')).render(<App />);
