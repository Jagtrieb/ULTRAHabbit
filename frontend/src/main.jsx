import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { loadBoardData, request } from './api.js';
import { Admin, Board } from './board.jsx';
import { ArticleForm, Auth, Modal, Notice } from './forms.jsx';
import { Statistics } from './statistics.jsx';
import { TaskImport } from './TaskImport.jsx';
import { appendSubtask, readSubtasks } from './subtasks.js';
import './style.css';

function NewBoard({ onCreated, onClose }) {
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
      const board = await request('/board', {
        method: 'POST', body: { name, client_id: clientId.current },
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

function Workspace({ profile, onLogout, onSessionExpired }) {
  const [boards, setBoards] = useState([]);
  const [selection, select] = useState(null);
  const [boardQuery, setBoardQuery] = useState('');
  const [view, setView] = useState(null);
  const [error, setError] = useState('');
  const [modal, setModal] = useState(null);
  const [localSubtasks, setLocalSubtasks] = useState({});
  const [busy, setBusy] = useState(false);
  const viewId = selection;
  const loadSequence = useRef(0);

  function selectBoard(id) {
    select(id);
    setBoardQuery('');
  }

  useEffect(() => {
    setLocalSubtasks(profile?.id && viewId ? readSubtasks(profile.id, viewId) : {});
  }, [profile?.id, viewId]);

  function handleError(failure) {
    if (failure.status === 401) onSessionExpired();
    else if (failure.name !== 'AbortError') setError(failure.message);
  }

  useEffect(() => {
    const controller = new AbortController();
    request('/board', { signal: controller.signal }).then((items) => {
      setBoards(items);
      select((previous) => previous ?? items[0]?.id ?? null);
    }).catch(handleError);
    return () => controller.abort();
  }, []);

  async function loadBoard(id, signal) {
    const sequence = ++loadSequence.current;
    try {
      const data = await loadBoardData(id, signal, boardQuery);
      if (sequence === loadSequence.current) {
        setError('');
        setView(data);
        setBoards((previous) => previous.map((board) => board.id === id ? data.board : board));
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
  }, [viewId]);

  useEffect(() => {
    if (!viewId) return;
    const controller = new AbortController();
    const refresh = () => loadBoard(viewId, controller.signal);
    refresh();
    const timer = setInterval(refresh, 12000);
    return () => {
      ++loadSequence.current;
      controller.abort();
      clearInterval(timer);
    };
  }, [viewId, boardQuery]);

  async function withBoardRefresh(action) {
    try {
      const result = await action();
      await loadBoard(viewId);
      return result;
    } catch (failure) {
      if (failure.status === 409 || failure.status === 404 || failure.taskSaved) await loadBoard(viewId);
      if (failure.status === 401) onSessionExpired();
      throw failure;
    }
  }

  function mutate(path, method, body, query = {}) {
    const search = new URLSearchParams(query);
    const suffix = search.size ? `?${search}` : '';
    return withBoardRefresh(() => request(`${path}${suffix}`, { method, body }));
  }

  function createTag(name) {
    return mutate('/tag', 'POST', { name, client_id: crypto.randomUUID() });
  }

  async function openArticle(article, stageId) {
    setBusy(true);
    try {
      // The dependency picker needs the entire board, including filtered-out tasks.
      const { tasks } = view.filtered ? await loadBoardData(viewId) : view;
      setModal({ type: 'article', article, stageId, tasks, clientId: article?.client_id ?? crypto.randomUUID() });
    } catch (failure) {
      handleError(failure);
    } finally {
      setBusy(false);
    }
  }

  function saveArticle(body, tagIds) {
    const { article, clientId } = modal;
    const previous = article?.tag_ids ?? [];
    const tagsChanged = previous.length !== tagIds.length || tagIds.some((id) => !previous.includes(id));

    return withBoardRefresh(async () => {
      let task = article;
      if (!article) {
        task = await request('/task', { method: 'POST', body: { ...body, client_id: clientId, position: 0 } });
      } else if (Object.keys(body).length) {
        task = await request(`/task/${article.id}?expected_usn=${article.usn}`, { method: 'PATCH', body });
      }
      if (!tagsChanged) return;

      try {
        await request(`/task/${task.id}/tags?expected_usn=${task.usn}`, {
          method: 'PUT', body: { tag_ids: tagIds },
        });
      } catch (failure) {
        // A retry must reuse the ID and version from the successful POST or PATCH.
        const taskSaved = task !== article;
        if (taskSaved) setModal({ ...modal, article: { ...task, tag_ids: previous } });
        const prefix = taskSaved ? 'Статья сохранена. ' : '';
        const reason = {
          404: 'Привязка тегов, статья или один из тегов недоступны.',
          405: 'Сервер пока не поддерживает изменение тегов статьи.',
          409: 'Статья изменилась. Откройте её заново и проверьте теги.',
        }[failure.status] ?? failure.message;
        throw Object.assign(new Error(`${prefix}Не удалось сохранить теги. ${reason}`), {
          status: failure.status, taskSaved,
        });
      }
    });
  }

  async function move(article, stageId) {
    setBusy(true);
    try {
      await mutate(`/task/${article.id}`, 'PATCH', { category_id: stageId }, { expected_usn: article.usn });
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  async function changeStatus(article, status) {
    setBusy(true);
    try {
      await mutate(`/task/${article.id}`, 'PATCH', { status }, { expected_usn: article.usn });
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  const stages = view ? [...view.categories].sort((a, b) => a.position - b.position || a.id - b.id) : [];
  return <>
    <header className="topbar">
      <a className="brand" href="/">ULTRApublisher</a>
      <div className="account">{profile?.username}<button className="quiet" onClick={onLogout}>Выйти</button></div>
    </header>
    <main className="workspace">
      <div className="toolbar">
        <div className="board-picker">
          <label>Мои доски<select value={selection ?? ''} disabled={busy} onChange={(event) => selectBoard(Number(event.target.value))}>
            {boards.length === 0 && <option value="">Нет досок</option>}
            {boards.map((board) => <option key={board.id} value={board.id}>{board.name}</option>)}
          </select></label>
          <button disabled={busy} onClick={() => setModal({ type: 'new-board' })}>+ Доска</button>
        </div>
      </div>
      <Notice>{error}</Notice>
      {view && <>
        <div className="board-heading">
          <div><h1>{view.board.name}</h1>{view.board.description && <p className="muted">{view.board.description}</p>}</div>
          <div className="actions">
            <button disabled={busy} onClick={() => setModal({ type: 'import' })}>Импорт задач</button>
            <button disabled={busy} onClick={() => setModal({ type: 'stats' })}>Статистика</button>
            <button onClick={() => setModal({ type: 'admin' })}>Управление</button>
          </div>
        </div>
        <Board key={view.board.id} view={view} stages={stages} busy={busy} onMove={move} onStatusChange={changeStatus}
          onQueryChange={setBoardQuery}
          localSubtasks={localSubtasks}
          onEdit={openArticle}
          onCreate={(stageId) => openArticle(null, stageId)} />
      </>}
      {!view && !error && !viewId && profile && <div className="surface empty">
        <h1>Ваши доски</h1>
        <button className="primary" onClick={() => setModal({ type: 'new-board' })}>Создать доску</button>
      </div>}
      {!view && !error && (!profile || viewId) && <p role="status">Загрузка…</p>}
    </main>
    {modal?.type === 'new-board' && <NewBoard onClose={() => setModal(null)} onCreated={(board) => {
      setBoards((previous) => [...previous, board]);
      selectBoard(board.id);
      setModal(null);
    }} />}
    {modal?.type === 'import' && view &&
      <TaskImport stages={stages} filtered={view.filtered} onClose={() => setModal(null)}
        onImport={(body, stageId) => mutate(`/board/${view.board.id}/import`, 'POST', body, { category_id: stageId })} />}
    {modal?.type === 'stats' && view &&
      <Statistics boardId={view.board.id} onClose={() => setModal(null)} />}
    {modal?.type === 'admin' && view &&
      <Admin view={view} stages={stages} mutate={mutate} onCreateTag={createTag} onClose={() => setModal(null)} />}
    {modal?.type === 'article' && view && <ArticleForm key={modal.clientId ?? modal.article.id}
      article={modal.article} stageId={modal.stageId} stages={stages} tags={view.tags} onCreateTag={createTag}
      tasks={modal.tasks} subtasks={localSubtasks[modal.article?.id]}
      onAddSubtask={profile?.id && modal.article ? (title) => {
        const id = modal.article.id;
        const children = appendSubtask(profile.id, view.board.id, id, title);
        setLocalSubtasks((previous) => ({ ...previous, [id]: children }));
      } : undefined}
      onClose={() => setModal(null)}
      onSave={saveArticle}
      onDelete={() => mutate(`/task/${modal.article.id}`, 'DELETE', undefined, { expected_usn: modal.article.usn })} />}
  </>;
}

function App() {
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    request('/users/me', { signal: controller.signal }).then(setProfile).catch((failure) => {
      if (failure.status !== 401 && failure.name !== 'AbortError') setError(failure.message);
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, []);

  async function logout() {
    try {
      await request('/auth/logout', { method: 'POST' });
      setProfile(null);
      setError('');
    } catch (failure) {
      if (failure.status === 401) setProfile(null);
      else setError(failure.message);
    }
  }

  if (loading) return <main className="workspace"><p role="status">Загрузка…</p></main>;
  return <>
    <Notice>{error}</Notice>
    {profile ? <Workspace profile={profile} onSessionExpired={() => setProfile(null)} onLogout={logout} />
      : <Auth onLogin={async () => { setProfile(await request('/users/me')); setError(''); }} />}
  </>;
}

createRoot(document.getElementById('root')).render(<App />);
