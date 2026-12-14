import React, { useEffect, useMemo, useRef, useState } from 'react';
import { dependencyChoices } from './dependencies.js';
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

export function TagCreator({ tags, onCreate, onSelect, busy, setBusy }) {
  const [name, setName] = useState('');
  const [error, setError] = useState('');
  const trimmed = name.trim();
  const existing = tags.find((tag) => tag.name.toLowerCase() === trimmed.toLowerCase());

  async function add() {
    if (busy || !trimmed) return;
    if (existing && !onSelect) {
      setError('Такой тег уже есть.');
      return;
    }
    setBusy(true);
    setError('');
    try {
      const tag = existing ?? await onCreate(trimmed);
      onSelect?.(tag.id);
      setName('');
    } catch (failure) {
      setError(failure.status === 409 ? 'Такой тег уже есть. Проверьте список тегов.' : failure.message);
    } finally {
      setBusy(false);
    }
  }

  return <>
    <div className="field-row">
      <label>Новый тег<input type="text" maxLength={50} disabled={busy} value={name}
        placeholder="Например, учёба" onChange={(event) => { setName(event.target.value); setError(''); }}
        onKeyDown={(event) => {
          if (event.key === 'Enter' && !event.nativeEvent.isComposing) {
            event.preventDefault();
            add();
          }
        }} /></label>
      <button type="button" disabled={busy || !trimmed} onClick={add}>
        {existing && onSelect ? 'Выбрать' : 'Создать тег'}
      </button>
    </div>
    <Notice>{error}</Notice>
  </>;
}

export function ArticleForm({ article, stageId, stages, tags, onCreateTag, tasks, onAddSubtask, onClose, onSave, onDelete }) {
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [subtaskId, setSubtaskId] = useState(() => crypto.randomUUID());
  const [subtaskMessage, setSubtaskMessage] = useState('');
  const [tagIds, setTagIds] = useState(article?.tag_ids ?? []);
  const choices = useMemo(() => dependencyChoices(tasks, article?.id), [tasks, article?.id]);
  const previous = article?.dependency_ids ?? [];
  const [dependencyIds, setDependencyIds] = useState(previous);

  function toggleDependency(id) {
    setDependencyIds((ids) => ids.includes(id) ? ids.filter((item) => item !== id) : [...ids, id]);
  }

  function selectTag(id, selected) {
    setTagIds((previous) => selected
      ? [...new Set([...previous, id])]
      : previous.filter((value) => value !== id));
  }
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
  async function addSubtask(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const title = new FormData(form).get('subtask').trim();
    if (busy || !title) return;
    setBusy(true);
    setSubtaskMessage('');
    try {
      const child = await onAddSubtask({ client_id: subtaskId, title });
      setDependencyIds((ids) => [...ids, child.id]);
      setSubtaskId(crypto.randomUUID());
      setSubtaskMessage(`Подзадача «${title}» добавлена в зависимости.`);
      form.reset();
    } catch (failure) {
      setSubtaskMessage(failure.message);
    } finally {
      setBusy(false);
    }
  }
  function submit(event) {
    event.preventDefault();
    if (busy) return;
    const data = new FormData(event.currentTarget);
    const title = data.get('title').trim();
    if (!title) {
      setError('Введите название статьи.');
      return;
    }
    const deadline = data.get('deadline');
    const body = {
      title,
      description: data.get('description').trim(),
      category_id: Number(data.get('category_id')),
      priority: Number(data.get('priority')),
      deadline: deadline ? new Date(deadline).toISOString() : null,
    };
    if (article) {
      // Editing only tags must not rewrite the task or round its deadline to minutes.
      if (deadline === localDateTime(article.deadline)) delete body.deadline;
      for (const key of Object.keys(body)) {
        if (body[key] === article[key]) delete body[key];
      }
    }
    if (dependencyIds.length !== previous.length || dependencyIds.some((id) => !previous.includes(id))) {
      body.dependency_ids = dependencyIds;
    }
    run(() => onSave(body, tagIds));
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
      <label>Дата и время публикации ({Intl.DateTimeFormat().resolvedOptions().timeZone})
        <input type="datetime-local" name="deadline" defaultValue={localDateTime(article?.deadline)} />
      </label>
      {choices.length > 0 && <fieldset className="tag-picker" disabled={busy}>
        <legend>Зависимости</legend>
        <div className="dependency-list">
          {choices.map((task) => <div key={task.id} className="dependency-row">
            <span>#{task.id} {task.title}{task.status && ' · выполнено'}</span>
            <button type="button" onClick={() => toggleDependency(task.id)}>
              {dependencyIds.includes(task.id) ? 'Убрать связь' : 'Связать'}
            </button>
          </div>)}
        </div>
        <p className="muted">Связанные задачи нужно выполнить раньше этой. Изменения связей применятся при сохранении.</p>
      </fieldset>}
      <fieldset className="tag-picker" disabled={busy}>
        <legend>Теги</legend>
        <div className="tag-list">
          {tags.map((tag) => <label key={tag.id} className="tag-choice">
            <input type="checkbox" checked={tagIds.includes(tag.id)}
              onChange={(event) => selectTag(tag.id, event.target.checked)} />
            {tag.name}
          </label>)}
          {tagIds.filter((id) => !tags.some((tag) => tag.id === id)).map((id) =>
            <button type="button" key={id} onClick={() => selectTag(id, false)}>Убрать тег #{id} ×</button>)}
        </div>
        <TagCreator tags={tags} onCreate={onCreateTag} onSelect={(id) => selectTag(id, true)}
          busy={busy} setBusy={setBusy} />
        <p className="muted">Новый тег сразу появится в списке. Выбор применится при сохранении статьи.</p>
      </fieldset>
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
      {article.status ? <p className="muted">Чтобы добавить подзадачу, снимите отметку о выполнении статьи.</p> : <>
        <p className="muted">Подзадача сразу сохранится в том же этапе. Завершите её на доске перед основной задачей.</p>
        <form className="field-row" onSubmit={addSubtask}>
          <label>Новая подзадача<input name="subtask" disabled={busy} required maxLength={200} /></label>
          <button type="submit" disabled={busy}>Добавить</button>
        </form>
        {subtaskMessage && <p role="status">{subtaskMessage}</p>}
      </>}
    </section>}
  </Modal>;
}
