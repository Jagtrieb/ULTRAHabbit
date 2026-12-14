import assert from 'node:assert/strict';
import test from 'node:test';
import { dependencyChoices, isBlocked } from '../src/dependencies.js';

const tasks = [
  { id: 1, dependency_ids: [2], status: false },
  { id: 2, dependency_ids: [3], status: false },
  { id: 3, dependency_ids: [], status: false },
  { id: 4, dependency_ids: [3], status: false },
];

test('exclude the task and all its parents, keep valid dependencies', () => {
  assert.deepEqual(dependencyChoices(tasks, 3), []);
  assert.deepEqual(dependencyChoices(tasks, 2).map(t => t.id), [3, 4]);
  assert.deepEqual(dependencyChoices(tasks, undefined), tasks);
});

test('unfinished visible dependencies block completion even without a server flag', () => {
  const byId = new Map(tasks.map(t => [t.id, t]));
  assert.equal(isBlocked(tasks[0], byId, new Set()), true);
  assert.equal(isBlocked(tasks[2], byId, new Set()), false);
});

test('use the server verdict for hidden dependencies', () => {
  assert.equal(isBlocked(tasks[0], new Map(), new Set([1])), true);
  assert.equal(isBlocked(tasks[0], new Map(), new Set()), false);
  assert.equal(isBlocked(tasks[0], new Map(), undefined), true);
});
