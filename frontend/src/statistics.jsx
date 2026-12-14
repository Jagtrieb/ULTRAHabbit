import React, { useEffect, useState } from 'react';
import { request } from './api.js';
import { Modal, Notice } from './forms.jsx';
import { priorityLabel } from './priorities.js';

export function Statistics({ boardId, onClose }) {
  const [stats, setStats] = useState(null);
  const [tasks, setTasks] = useState([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    Promise.all([
      request(`/board/${boardId}/statistics`, options),
      request(`/board/${boardId}/top?n=5&algorithm=sort`, options),
    ]).then(([summary, top]) => {
      setStats(summary);
      setTasks(top);
    }).catch((failure) => {
      if (!controller.signal.aborted) setError(failure.message);
    });
    return () => controller.abort();
  }, [boardId]);

  async function showTop(event) {
    event.preventDefault();
    const query = new URLSearchParams(new FormData(event.currentTarget));
    setBusy(true);
    setError('');
    try {
      setTasks(await request(`/board/${boardId}/top?${query}`));
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return <Modal title="Статистика доски" onClose={onClose}>
    <Notice>{error}</Notice>
    {!stats && !error && <p role="status">Загрузка…</p>}
    {stats && <div className="fields">
      <div className="stats-summary">
        <span>Всего <strong>{stats.total}</strong></span>
        <span>Выполнено <strong>{stats.completed}</strong></span>
        <span>Осталось <strong>{stats.uncompleted}</strong></span>
      </div>
      <label>Прогресс — {stats.completion_rate}%
        <progress value={stats.completion_rate} max="100" />
      </label>
      <section className="settings-section">
        <h3>Задачи по приоритетам</h3>
        {Object.entries(stats.priority_distribution).map(([priority, count]) =>
          <div className="stats-row" key={priority}>
            <span className="priority-badge" data-priority={priority}>{priorityLabel(priority)}</span>
            <progress aria-label={priorityLabel(priority)} value={count} max={stats.total || 1} />
            <strong>{count}</strong>
          </div>)}
      </section>
      {stats.total === 0 ? <p className="muted">На доске пока нет задач.</p> :
        <section className="settings-section">
          <h3>Задачи с наивысшим приоритетом</h3>
          <form className="field-row stats-controls" onSubmit={showTop}>
            <label>Количество<input type="number" name="n" min="1" defaultValue="5" required /></label>
            <label>Метод<select name="algorithm">
              <option value="sort">Полная сортировка</option>
              <option value="bst">Дерево поиска (BST)</option>
            </select></label>
            <button className="primary" disabled={busy}>Показать</button>
          </form>
          <ol className="top-tasks" aria-live="polite">
            {tasks.map((task) => <li key={task.id}>
              <span className="priority-badge" data-priority={task.priority}>{priorityLabel(task.priority)}</span>
              {task.status ? <s>{task.title}</s> : task.title}
            </li>)}
          </ol>
        </section>}
    </div>}
  </Modal>;
}
