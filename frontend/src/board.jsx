import React, { useState } from 'react';
import { Modal, Notice } from './forms.jsx';
import { arrangeArticles } from './ordering.js';
import { filterArticles, searchArticlesStub } from './articleFilters.js';
import { priorityLabel } from './priorities.js';

const formatDate = new Intl.DateTimeFormat('ru', { day: 'numeric', month: 'short', year: 'numeric' });
const emptyFilters = { tag: '', priority: '', from: '', to: '' };

export function Board({ view, stages, childrenByTask, hiddenTaskIds, onEdit, onCreate, onMove, onStatusChange, busy }) {
  const [dragged, setDragged] = useState(null);
  const [over, setOver] = useState(null);
  const [query, setQuery] = useState('');
  const [filtersByStage, setFiltersByStage] = useState({});
  const now = Date.now();
  const topLevelTasks = view.tasks.filter((article) => !hiddenTaskIds.has(article.id));
  const matches = searchArticlesStub(topLevelTasks, query);
  const tagNames = new Map((view.tags ?? []).map((tag) => [String(tag.id), tag.name]));

  function setFilters(stageId, value) {
    setFiltersByStage((previous) => ({ ...previous, [stageId]: value }));
  }

  return <>
    <form className="field-row board-search" role="search" onSubmit={(event) => {
      event.preventDefault();
      setQuery(new FormData(event.currentTarget).get('query').trim());
    }} onReset={() => setQuery('')}>
      <label>Поиск по доске<input type="search" name="query" placeholder="Название или описание" /></label>
      <button>Найти</button>
      {query && <button type="reset" className="quiet">Сбросить</button>}
    </form>
    <div className="lanes">
    {stages.map((stage) => {
      const stageArticles = topLevelTasks.filter((article) => article.category_id === stage.id);
      const filters = filtersByStage[stage.id] ?? emptyFilters;
      const tagIds = [...new Set(stageArticles.flatMap((article) => article.tag_ids ?? []).map(String))];
      const priorities = [...new Set(stageArticles.map((article) => article.priority).filter(Number.isFinite))]
        .sort((a, b) => b - a);
      const hasFilters = Object.values(filters).some(Boolean);
      const articles = arrangeArticles(filterArticles(
        matches.filter((article) => article.category_id === stage.id), filters,
      ));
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
        <details className="lane-filters">
          <summary>{hasFilters ? 'Фильтры включены' : 'Фильтры'}</summary>
          <div className="filter-fields">
            <label>Тег<select value={filters.tag} onChange={(event) => setFilters(stage.id, { ...filters, tag: event.target.value })}>
              <option value="">Все теги</option>
              {filters.tag && !tagIds.includes(filters.tag) && <option value={filters.tag}>{tagNames.get(filters.tag) ?? `Тег #${filters.tag}`}</option>}
              {tagIds.map((id) => <option key={id} value={id}>{tagNames.get(id) ?? `Тег #${id}`}</option>)}
            </select></label>
            <label>Приоритет<select value={filters.priority} onChange={(event) => setFilters(stage.id, { ...filters, priority: event.target.value })}>
              <option value="">Любой приоритет</option>
              {filters.priority && !priorities.includes(Number(filters.priority)) &&
                <option value={filters.priority}>{priorityLabel(filters.priority)}</option>}
              {priorities.map((priority) => <option key={priority} value={priority}>{priorityLabel(priority)}</option>)}
            </select></label>
            <label>Создана с<input type="date" value={filters.from} max={filters.to || undefined}
              onChange={(event) => setFilters(stage.id, { ...filters, from: event.target.value })} /></label>
            <label>Создана по<input type="date" value={filters.to} min={filters.from || undefined}
              onChange={(event) => setFilters(stage.id, { ...filters, to: event.target.value })} /></label>
            {hasFilters && <button className="quiet" onClick={() => setFilters(stage.id, emptyFilters)}>Сбросить фильтры</button>}
          </div>
        </details>
        <div className="cards">
          {articles.map((article) => {
            const deadline = article.deadline ? new Date(article.deadline) : null;
            const overdue = !article.status && deadline && deadline.getTime() < now;
            const state = article.status ? 'completed' : overdue ? 'overdue' : undefined;
            return <div key={article.id} className="card-wrapper">
              <input className="task-checkbox" type="checkbox" checked={article.status} disabled={busy}
                aria-label={`Задача «${article.title}» выполнена`}
                onChange={(event) => onStatusChange(article, event.target.checked)} />
              <button className="card" data-state={state} type="button" draggable={!busy}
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
                  {deadline && <time dateTime={article.deadline}>
                    {overdue && 'Просрочено · '}{formatDate.format(deadline)}
                  </time>}
                </span>
                {(childrenByTask.get(article.id) ?? []).map((child) =>
                  <span className="card-subtask" key={child.id}>{child.title}</span>)}
              </button>
            </div>;
          })}
          {!articles.length && (hasFilters || query) && <p className="muted filter-empty">Ничего не найдено</p>}
        </div>
        <button className="add" type="button" onClick={() => onCreate(stage.id)}>+ Добавить статью</button>
      </section>;
    })}
    {stages.length === 0 && <p className="muted">Добавьте этап в меню «Управление», чтобы создать статью.</p>}
    </div>
  </>;
}

export function Admin({ view, stages, onClose, mutate }) {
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
            if (confirming !== stage.id) { setConfirming(stage.id); return; }
            const baseUsn = view.tasks.reduce((latest, task) =>
              task.category_id === stage.id ? Math.max(latest, task.usn) : latest, stage.usn);
            run(() => mutate(`/category/${stage.id}`, 'DELETE', undefined,
              { base_usn: baseUsn, expected_usn: stage.usn }));
          }}>{confirming === stage.id ? 'Удалить этап и статьи' : 'Удалить'}</button>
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
      <Notice>{error}</Notice>
    </div>
  </Modal>;
}
