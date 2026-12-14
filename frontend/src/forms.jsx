import React, { useEffect, useRef, useState } from 'react';
import { request } from './api.js';
import { priorityLabel, priorityLabels } from './priorities.js';

export function Notice({ children }) {
  return children ? <p className="notice" role="alert">{children}</p> : null;
}

export function Auth({ onLogin }) {
  const [registering, setRegistering] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true);
    setError('');
    try {
      if (registering) {
        const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
        await request('/auth/register', { method: 'POST', body: { ...data, timezone } });
      }
      await request('/auth/login', {
        method: 'POST', body: { email: data.email, password: data.password, device_name: 'ULTRApublisher Web' },
      });
      await onLogin();
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return <main className="auth-page">
    <form className="surface auth" onSubmit={submit}>
      <a className="brand" href="/">ULTRApublisher</a>
      <h1>{registering ? 'Создать аккаунт' : 'Войти в аккаунт'}</h1>
      {registering && <label>Имя<input name="username" required minLength={3} maxLength={50} autoComplete="username" /></label>}
      <label>Эл. почта<input type="email" name="email" required autoComplete="email" /></label>
      <label>Пароль<input type="password" name="password" required minLength={registering ? 8 : 1}
        maxLength={128} autoComplete={registering ? 'new-password' : 'current-password'} /></label>
      <Notice>{error}</Notice>
      <button className="primary" disabled={busy}>{registering ? 'Зарегистрироваться' : 'Войти'}</button>
      <button type="button" className="quiet" disabled={busy} onClick={() => { setError(''); setRegistering(!registering); }}>
        {registering ? 'У меня уже есть аккаунт' : 'Создать аккаунт'}
      </button>
    </form>
  </main>;
}

export function Modal({ title, onClose, children }) {
  const dialog = useRef(null);
  useEffect(() => {
    const element = dialog.current;
    element.showModal();
    return () => element.close();
  }, []);
  return <dialog ref={dialog} onCancel={(event) => { event.preventDefault(); onClose(); }} aria-label={title}>
    <header className="modal-header"><h2>{title}</h2><button className="quiet" onClick={onClose} aria-label="Закрыть">×</button></header>
    {children}
  </dialog>;
}

function localDateTime(value) {
  if (!value) return '';
  const date = new Date(value);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

export function ArticleForm({ article, stageId, stages, subtasks = [], onAddSubtask, onOpenSubtask, onClose, onSave, onDelete }) {
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [subtaskError, setSubtaskError] = useState('');
  async function run(action) {
    setError('');
    setBusy(true);
    try {
      await action();
      onClose();
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }
  function submit(event) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const title = data.get('title').trim();
    if (!title) {
      setError('Введите название статьи.');
      return;
    }
    const deadline = data.get('deadline');
    const priority = Number(data.get('priority'));
    run(() => onSave({
      title,
      description: data.get('description').trim(),
      category_id: Number(data.get('category_id')),
      ...(priority !== article?.priority && { priority }),
      deadline: deadline ? new Date(deadline).toISOString() : null,
    }));
  }
  return <Modal title={article ? 'Редактировать статью' : 'Новая статья'} onClose={() => !busy && onClose()}>
    <form className="fields" onSubmit={submit}>
      <label>Название<input name="title" defaultValue={article?.title} maxLength={200} required autoFocus /></label>
      <label>Описание<textarea name="description" rows={4} defaultValue={article?.description} /></label>
      <label>Этап<select name="category_id" defaultValue={article?.category_id ?? stageId} required>
        {stages.map((stage) => <option key={stage.id} value={stage.id}>{stage.name}</option>)}
      </select></label>
      <label>Приоритет<select name="priority" defaultValue={article?.priority ?? 0} required>
        {article && !Object.hasOwn(priorityLabels, article.priority) &&
          <option value={article.priority}>{priorityLabel(article.priority)}</option>}
        {Object.entries(priorityLabels).map(([value, label]) =>
          <option key={value} value={value}>{label}</option>)}
      </select></label>
      <label>Дата и время публикации<input type="datetime-local" name="deadline" defaultValue={localDateTime(article?.deadline)} /></label>
      <Notice>{error}</Notice>
      {confirming && <p>Удалить эту статью с доски?</p>}
      <div className="actions">
        {article && <button type="button" className="danger" disabled={busy}
          onClick={() => confirming ? run(onDelete) : setConfirming(true)}>{confirming ? 'Подтвердить удаление' : 'Удалить'}</button>}
        <button className="primary" disabled={busy}>{busy ? 'Сохранение…' : 'Сохранить'}</button>
      </div>
    </form>
    {article && <section className="settings-section subtasks">
      <h3>Подзадачи</h3>
      {subtasks.length > 0 && <ul>
        {subtasks.map((child) => <li key={child.id}>
          {typeof child.id === 'number'
            ? <button type="button" className="quiet" onClick={() => onOpenSubtask(child)}>{child.title}</button>
            : child.title}
        </li>)}
      </ul>}
      {onAddSubtask && <>
      <p className="muted">Новые подзадачи сохраняются в этом браузере.</p>
      <form className="field-row" onSubmit={(event) => {
        event.preventDefault();
        const form = event.currentTarget;
        const title = new FormData(form).get('subtask').trim();
        if (!title) return;
        try {
          onAddSubtask(title);
          setSubtaskError('');
          form.reset();
        } catch {
          setSubtaskError('Не удалось сохранить подзадачу в этом браузере.');
        }
      }}>
        <label>Новая подзадача<input name="subtask" required maxLength={200} /></label>
        <button type="submit" disabled={busy}>Добавить</button>
      </form>
      </>}
      <Notice>{subtaskError}</Notice>
    </section>}
  </Modal>;
}
