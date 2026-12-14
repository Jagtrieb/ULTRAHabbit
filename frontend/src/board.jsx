import React, { useState } from 'react';
import { Modal, Notice, TagCreator } from './forms.jsx';
import { priorityLabel, priorityLabels } from './priorities.js';
import { isBlocked } from './dependencies.js';

const emptyQuery = {
  search: '', search_algorithm: 'linear', status: '', priority: [], tag_id: [],
  deadline_from: '', deadline_to: '', sort_by: '', sort_algorithm: 'merge', order: 'asc',
};

function BoardControls({ tags, onQueryChange, busy, timeZone }) {
  const [fields, setFields] = useState(emptyQuery);
  const [expanded, setExpanded] = useState(false);
  const filterCount = [fields.status, fields.priority.length, fields.tag_id.length, fields.deadline_from, fields.deadline_to]
    .filter(Boolean).length;

  function field(name) {
    return {
      name,
      value: fields[name],
      onChange: (event) => setFields({ ...fields, [name]: event.target.value }),
    };
  }

  function choices(name, options) {
    const selected = fields[name];
    return options.map(([id, label]) => <label className="tag-choice" key={id}>
      <input type="checkbox" name={name} value={id} checked={selected.includes(id)}
        onChange={(event) => setFields({ ...fields, [name]: event.target.checked
          ? [...selected, id] : selected.filter((item) => item !== id) })} />
      {label}
    </label>);
  }

  function apply(event) {
    event.preventDefault();
    const params = new URLSearchParams();
    for (const [name, value] of new FormData(event.currentTarget)) {
      if (value.trim()) params.append(name, value.trim());
    }
    onQueryChange(params.toString());
  }

  function reset() {
    setFields(emptyQuery);
    onQueryChange('');
  }

  return <form className="board-controls" role="search" aria-label="Поиск и фильтры по доске" onSubmit={apply}>
    <div className="query-row">
      <label className="search-field">Поиск по доске
        <input type="search" placeholder={fields.search_algorithm === 'binary' ? 'Целое слово' : 'Часть названия'} {...field('search')} />
      </label>
      <label>Сортировка<select {...field('sort_by')}>
        <option value="">Без сортировки</option>
        <option value="priority">По приоритету</option>
        <option value="deadline">По сроку</option>
        <option value="title">По названию</option>
      </select></label>
      <label>Порядок<select {...field('order')} disabled={!fields.sort_by}>
        <option value="asc">По возрастанию</option>
        <option value="desc">По убыванию</option>
      </select></label>
    </div>
    <div className="query-actions">
      <button type="button" aria-expanded={expanded} aria-controls="board-filters"
        onClick={() => setExpanded(!expanded)}>
        Фильтры и алгоритмы{filterCount > 0 && ` (${filterCount})`}
      </button>
      <button type="submit" className="primary" disabled={busy}>Применить</button>
      <button type="button" className="quiet" disabled={busy} onClick={reset}>Сбросить</button>
    </div>
    <div className="query-filters" id="board-filters" hidden={!expanded}>
      <label>Статус<select {...field('status')}>
        <option value="">Все задачи</option>
        <option value="false">Невыполненные</option>
        <option value="true">Выполненные</option>
      </select></label>
      <label>Поиск<select {...field('search_algorithm')} disabled={!fields.search.trim()}>
        <option value="linear">Линейный</option>
        <option value="binary">Бинарный</option>
      </select></label>
      <label>Алгоритм сортировки<select {...field('sort_algorithm')} disabled={!fields.sort_by}>
        <option value="merge">Слиянием</option>
        <option value="quick">Быстрая</option>
        <option value="insertion">Вставками</option>
      </select></label>
      <label>Срок с ({timeZone})<input type="date" max={fields.deadline_to || undefined} {...field('deadline_from')} /></label>
      <label>Срок по<input type="date" min={fields.deadline_from || undefined} {...field('deadline_to')} /></label>
      <fieldset className="tag-list">
        <legend>Приоритеты</legend>
        {choices('priority', Object.entries(priorityLabels))}
      </fieldset>
      {tags.length > 0 && <fieldset className="tag-list">
        <legend>Теги</legend>
        {choices('tag_id', tags.map((tag) => [tag.id, tag.name]))}
      </fieldset>}
    </div>
  </form>;
}

export function Board({ view, stages, onEdit, onCreate, onMove, onStatusChange, onQueryChange, busy, timeZone }) {
  const [dragged, setDragged] = useState(null);
  const [over, setOver] = useState(null);
  const now = Date.now();
  const formatDate = new Intl.DateTimeFormat('ru', { day: 'numeric', month: 'short', year: 'numeric', timeZone });
  const blockedIds = view.blocked_task_ids && new Set(view.blocked_task_ids);
  const tagNames = new Map(view.tags.map((tag) => [tag.id, tag.name]));
  const tasksById = new Map(view.tasks.map((task) => [task.id, task]));
  const byStage = new Map(stages.map((stage) => [stage.id, []]));
  for (const task of view.tasks) {
    byStage.get(task.category_id)?.push(task);
  }

  return <>
    <BoardControls tags={view.tags} onQueryChange={onQueryChange} busy={busy} timeZone={timeZone} />
    {view.filtered && <p className="query-summary" role="status">
      {view.tasks.length ? `Найдено задач на доске: ${view.tasks.length}` : 'По этим условиям ничего не найдено.'}
    </p>}
    <div className="lanes">
    {stages.map((stage) => {
      const articles = byStage.get(stage.id);
      return <section key={stage.id} className={over === stage.id ? 'lane over' : 'lane'} aria-label={stage.name}
        onDragOver={(event) => {
          if (dragged && dragged.category_id !== stage.id && !busy) {
            event.preventDefault();
            setOver(stage.id);
          }
        }}
        onDragLeave={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setOver(null); }}
        onDrop={(event) => {
          event.preventDefault();
          if (dragged && dragged.category_id !== stage.id && !busy) onMove(dragged, stage.id);
          setDragged(null);
          setOver(null);
        }}>
        <header className="lane-header"><h2>{stage.name}</h2><span aria-label="Количество статей">{articles.length}</span></header>
        <div className="cards">
          {articles.map((article) => {
            const deadline = article.deadline ? new Date(article.deadline) : null;
            const overdue = !article.status && deadline && deadline.getTime() < now;
            const state = article.status ? 'completed' : overdue ? 'overdue' : undefined;
            const dependencies = article.dependency_ids ?? [];
            const blocked = !article.status && isBlocked(article, tasksById, blockedIds);
            return <div key={article.id} className="card-wrapper">
              <input className="task-checkbox" type="checkbox" checked={article.status} disabled={busy || blocked}
                aria-label={`Задача «${article.title}» выполнена`}
                onChange={(event) => onStatusChange(article, event.target.checked)} />
              <button className="card" data-state={state} type="button" disabled={busy} draggable={!busy}
                onDragStart={(event) => {
                  event.dataTransfer.setData('text/plain', String(article.id));
                  event.dataTransfer.effectAllowed = 'move';
                  setDragged(article);
                }}
                onDragEnd={() => { setDragged(null); setOver(null); }}
                onClick={() => onEdit(article)}>
                <strong>{article.title}</strong>
                {article.description && <span className="card-description">{article.description}</span>}
                <span className="card-meta">
                  <span className="priority-badge" data-priority={article.priority}>
                    {priorityLabel(article.priority)}
                  </span>
                  {deadline && <time dateTime={article.deadline} title={timeZone}>
                    {overdue && 'Просрочено · '}{formatDate.format(deadline)}
                  </time>}
                </span>
                {article.tag_ids?.length > 0 && <span className="tag-list">
                  {article.tag_ids.map((id) =>
                    <span className="tag-badge" key={id}>#{tagNames.get(id) ?? id}</span>)}
                </span>}
                {blocked && <span className="card-subtask">Сначала завершите связанные задачи.</span>}
                {dependencies.map((id) => {
                  const task = tasksById.get(id);
                  return <span className="card-subtask" key={id}>
                    {task ? (task.status ? '✓ ' : 'Сначала — ') + task.title : `Задача #${id} скрыта фильтром`}
                  </span>;
                })}
              </button>
            </div>;
          })}
        </div>
        <button className="add" type="button" disabled={busy} onClick={() => onCreate(stage.id)}>+ Добавить статью</button>
      </section>;
    })}
    {stages.length === 0 && <p className="muted">Добавьте этап в меню «Управление», чтобы создать статью.</p>}
    </div>
  </>;
}

export function Admin({ view, stages, onClose, mutate, onCreateTag }) {
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(null);

  async function run(action) {
    setBusy(true);
    setError('');
    try {
      return await action();
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  function moveStage(index, offset) {
    const stage = stages[index];
    const ordered = stages.filter((item) => item.id !== stage.id);
    const target = index + offset;
    const previous = ordered[target - 1]?.position;
    const next = ordered[target]?.position;
    const position = previous === undefined ? next - 1
      : next === undefined ? previous + 1
        : previous / 2 + next / 2;
    const updatePosition = (item, value) =>
      mutate(`/category/${item.id}`, 'PATCH', { position: value }, { expected_usn: item.usn });

    run(async () => {
      if (Number.isFinite(position) && position > (previous ?? -Infinity) && position < (next ?? Infinity)) {
        await updatePosition(stage, position);
        return;
      }

      // Older boards can have identical positions from the numeric order field.
      ordered.splice(target, 0, stage);
      for (const [order, item] of ordered.entries()) {
        if (item.position !== order) await updatePosition(item, order);
      }
    });
  }

  return <Modal title="Управление доской" onClose={() => !busy && onClose()}>
    <div className="fields">
      <form className="field-row" onSubmit={(event) => {
        event.preventDefault();
        const name = new FormData(event.currentTarget).get('name').trim();
        if (name) run(() => mutate(`/board/${view.board.id}`, 'PATCH', { name }, { expected_usn: view.board.usn }));
      }}>
        <label>Название доски<input name="name" defaultValue={view.board.name} maxLength={200} required /></label>
        <button disabled={busy}>Сохранить</button>
      </form>
      <section className="settings-section">
        <h3>Этапы публикации</h3>
        {view.filtered && <p className="muted">При удалении этапа удалятся и задачи, скрытые фильтрами или поиском.</p>}
        {stages.map((stage, index) => <form key={stage.id} className="stage-form" onSubmit={(event) => {
          event.preventDefault();
          const fields = new FormData(event.currentTarget);
          const name = fields.get('name').trim();
          if (name) run(() => mutate(`/category/${stage.id}`, 'PATCH', { name },
            { expected_usn: stage.usn }));
        }}>
          <label>Название<input key={stage.name} name="name" defaultValue={stage.name} required maxLength={100} /></label>
          <div className="stage-order" role="group" aria-label={`Порядок этапа «${stage.name}»`}>
            <button type="button" disabled={busy || index === 0} onClick={() => moveStage(index, -1)}
              aria-label={`Поднять этап «${stage.name}»`} title="Поднять">↑</button>
            <button type="button" disabled={busy || index === stages.length - 1} onClick={() => moveStage(index, 1)}
              aria-label={`Опустить этап «${stage.name}»`} title="Опустить">↓</button>
          </div>
          <button type="submit" disabled={busy}>Сохранить</button>
          <button type="button" className="danger" disabled={busy} onClick={() => {
            if (confirming?.id !== stage.id) {
              setConfirming({ id: stage.id, base_usn: view.base_usn, expected_usn: stage.usn });
              return;
            }
            const { base_usn, expected_usn } = confirming;
            setConfirming(null);
            run(() => mutate(`/category/${stage.id}`, 'DELETE', undefined, { base_usn, expected_usn }));
          }}>{confirming?.id === stage.id ? 'Удалить этап и статьи' : 'Удалить'}</button>
        </form>)}
        <form className="field-row" onSubmit={(event) => {
          event.preventDefault();
          const form = event.currentTarget;
          const name = new FormData(form).get('name').trim();
          if (name) run(async () => {
            const position = stages.length ? Math.max(...stages.map((stage) => stage.position)) + 1 : 0;
            await mutate('/category', 'POST', { name, position, board_id: view.board.id, client_id: crypto.randomUUID() });
            form.reset();
          });
        }}>
          <label>Новый этап<input name="name" required maxLength={100} /></label>
          <button disabled={busy}>Добавить</button>
        </form>
      </section>
      <section className="settings-section">
        <h3>Теги для всех досок</h3>
        <div className="tag-list">
          {view.tags.map((tag) => <span className="tag-badge" key={tag.id}>#{tag.name}</span>)}
        </div>
        <TagCreator tags={view.tags} onCreate={onCreateTag} busy={busy} setBusy={setBusy} />
      </section>
      <Notice>{error}</Notice>
    </div>
  </Modal>;
}
