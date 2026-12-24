'use strict';

const key = 'lesson-task-tracker.v1';
const select = selector => document.querySelector(selector);
const input = select('#title');
const filters = [...document.querySelectorAll('[data-filter]')];
const list = select('ul');
let tasks = [];
let filter = 'all';
let temporary = false;

function temporaryMode(reason) {
  temporary = true;
  select('#storage').className = 'temp';
  select('#storage').textContent = 'Без сохранения';
  select('#warning').textContent = reason + ' Изменения останутся только до закрытия или обновления страницы.';
  select('footer').textContent = 'Временный список';
}

function lengthOf(title) {
  return Array.from(title).length;
}

function validTask(item) {
  return item && typeof item.title === 'string' && item.title.trim() === item.title &&
    item.title.length > 0 && lengthOf(item.title) <= 200 && typeof item.done === 'boolean';
}

function load() {
  try {
    const data = localStorage.getItem(key);
    if (data !== null) {
      const saved = JSON.parse(data);
      if (!Array.isArray(saved) || !saved.every(validTask)) throw new Error();
      tasks = saved;
    }
    select('#storage').textContent = data === null ? 'Локальный список' : 'Сохранено';
  } catch {
    temporaryMode('Не удалось прочитать список. Исходные данные не изменены.');
  }
}

function save() {
  if (temporary) return;
  try {
    localStorage.setItem(key, JSON.stringify(tasks));
    select('#storage').textContent = 'Сохранено';
  } catch {
    temporaryMode('Браузер не смог сохранить список.');
  }
}

function render() {
  const done = tasks.filter(task => task.done).length;
  const counts = {all: tasks.length, active: tasks.length - done, done};
  select('#progress').textContent = tasks.length ? 'Готово ' + done + ' из ' + tasks.length : 'Пока нет задач';
  select('#bar').style.width = (tasks.length ? done / tasks.length * 100 : 0) + '%';
  for (const button of filters) {
    button.setAttribute('aria-pressed', String(button.dataset.filter === filter));
    button.querySelector('span').textContent = counts[button.dataset.filter];
  }
  list.replaceChildren();
  for (const task of tasks) {
    if (filter !== 'all' && task.done !== (filter === 'done')) continue;
    const li = document.createElement('li');
    const label = document.createElement('label');
    const check = document.createElement('input');
    const title = document.createElement('span');
    check.type = 'checkbox';
    check.checked = task.done;
    title.textContent = task.title;
    check.addEventListener('change', () => {
      const index = [...list.children].indexOf(li);
      task.done = check.checked;
      save();
      render();
      const next = list.children[index] || list.lastElementChild;
      (next?.querySelector('input') || select('[aria-pressed=true]')).focus();
    });
    label.append(check, title);
    li.append(label);
    list.append(li);
  }
  const empty = {all:'Добавьте первую задачу для подготовки к занятию.',
    active:'Активных задач нет.', done:'Пока нет готовых задач.'};
  select('#empty').textContent = counts[filter] ? '' : empty[filter];
}

function updateField() {
  select('#count').textContent = lengthOf(input.value.trim()) + ' / 200';
  input.removeAttribute('aria-invalid');
  select('#error').textContent = '';
}

input.addEventListener('input', updateField);
select('form').addEventListener('submit', event => {
  event.preventDefault();
  const title = input.value.trim();
  if (!title || lengthOf(title) > 200) {
    select('#error').textContent = !title ? 'Введите название задачи.' : 'Сократите название до 200 символов.';
    input.setAttribute('aria-invalid', 'true');
    input.focus();
    return;
  }
  tasks.push({title, done:false});
  if (filter === 'done') filter = 'all';
  save();
  render();
  input.value = '';
  updateField();
  input.focus();
});
for (const button of filters) {
  button.addEventListener('click', () => {
    filter = button.dataset.filter;
    render();
  });
}
load();
render();
