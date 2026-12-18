// Загрузка данных и отрисовка разделов
const STATUS = { NEW: 'Новая', APPROVED: 'Одобрена', WAIT_LIMIT: 'Ждёт лимита', WAIT_STOCK: 'Ждёт технику', REJECTED: 'Отказ' };
const SCHEDULE = { ANNUITY: 'Аннуитетный', LINEAR: 'Линейный' };
const CATEGORY = { TRUCK: 'Грузовик', VAN: 'Фургон', BUS: 'Автобус', SPECIAL: 'Спецтехника' };

const rubles = new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB', maximumFractionDigits: 0 });
const exact = new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB', minimumFractionDigits: 2 });
const decimal = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 });
const money = kopecks => rubles.format(kopecks / 100);
const moneyExact = kopecks => exact.format(kopecks / 100);
const millions = kopecks => decimal.format(Math.round(kopecks / 1e6) / 100) + ' млн ₽';
const percent = bp => decimal.format(bp / 100) + ' %';
const day = iso => iso.slice(0, 10).split('-').reverse().join('.');

const $ = id => document.getElementById(id);

// Данные попадают в страницу только через textContent
function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else if (key === 'class') node.className = value;
    else if (key === 'text') node.textContent = value;
    else if (value !== false && value != null) node.setAttribute(key, value === true ? '' : value);
  }
  node.append(...children.filter(c => c != null));
  return node;
}

function svg(tag, attrs = {}, text) {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  if (text != null) node.textContent = text;
  return node;
}

async function api(path, body) {
  const options = body === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  };
  let response;
  try {
    response = await fetch('/api/' + path, options);
  } catch {
    throw new Error('Сервер недоступен. Проверьте, что приложение запущено.');
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = new Error(data?.detail ?? `Ошибка сервера ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return data;
}

const note = text => h('p', { class: 'note', text });
const failure = error => h('p', { class: 'error', role: 'alert', text: error.message });
const statusMark = s => h('span', { class: 'status', 'data-s': s, text: STATUS[s] });

function table(headers, rows) {
  // заголовок с «#» выравнивается по правому краю, как числа
  return h('div', { class: 'table-wrap' }, h('table', {},
    h('thead', {}, h('tr', {}, ...headers.map(t => h('th', { class: t.startsWith('#') ? 'num' : '', text: t.replace('#', '') })))),
    h('tbody', {}, ...rows)));
}
const cell = (content, numeric = false) =>
  h('td', { class: numeric ? 'num' : '' }, content instanceof Node ? content : String(content));

async function load(container, path, render) {
  if (!container.hasChildNodes()) container.replaceChildren(note('Загрузка…'));
  try {
    render(await api(path));
  } catch (error) {
    container.replaceChildren(failure(error));
  }
}

// Сводка

function renderSummary(s) {
  const stat = (value, label, alarm) =>
    h('div', { class: 'stat' }, h('b', { class: alarm ? 'error' : '', text: value }), h('span', { text: label }));
  $('stats').replaceChildren(
    stat(millions(s.financed), 'сумма финансирования'),
    stat(s.active_contracts, 'действующих договоров'),
    stat(s.in_work, 'заявок в работе'),
    stat(s.overdue_payments, 'просроченных платежей', s.overdue_payments > 0));

  const present = Object.keys(STATUS).filter(key => s.statuses[key] > 0);
  if (!present.length) {
    $('summary-body').replaceChildren(note('Заявок пока нет. Заполните базу: python -m app.seed'));
    return;
  }
  const bar = h('div', { class: 'stack', role: 'img', 'aria-label': 'Заявки по статусам' },
    ...present.map(key => {
      const part = h('i', { 'data-s': key, title: `${STATUS[key]}: ${s.statuses[key]}` });
      part.style.flexGrow = s.statuses[key];
      return part;
    }));
  const legend = h('ul', { class: 'legend' }, ...present.map(key =>
    h('li', {}, statusMark(key), h('b', { text: ' ' + s.statuses[key] }))));
  const run = s.last_run;
  $('summary-body').replaceChildren(
    h('h3', { class: 'gap', text: 'Заявки по статусам' }), bar, legend,
    note(run
      ? `Последнее распределение: ${day(run.created_at)}, движок ${run.engine === 'java' ? 'Java' : 'Python'}, `
        + `использовано ${money(run.fund_used)} из ${money(run.fund_limit)}, ставка ${percent(run.base_rate_bp)}.`
      : 'Распределение ещё не запускалось.'));
}

// Заявки

let filter = '';
const filterSelect = h('select', { id: 'status-filter', onchange: e => { filter = e.target.value; loadRequests(); } },
  h('option', { value: '', text: 'Все' }),
  ...Object.entries(STATUS).map(([value, text]) => h('option', { value, text })));
const requestsList = h('div', {});
$('requests-body').append(h('label', { class: 'filter' }, 'Статус', filterSelect), requestsList);

function renderRequests(list) {
  if (!list.length) {
    requestsList.replaceChildren(note('Заявок с таким статусом нет.'));
    return;
  }
  requestsList.replaceChildren(table(
    ['#№', 'Клиент', 'Техника', '#Цена', '#Аванс', '#Срок, мес.', 'График', '#Балл', 'Класс', 'Статус'],
    list.map(r => h('tr', {},
      cell(r.id, true), cell(r.client), cell(r.model), cell(money(r.price), true), cell(r.advance_pct + ' %', true),
      cell(r.term_months, true), cell(SCHEDULE[r.schedule_type]), cell(r.score ?? '—', true), cell(r.grade ?? '—'),
      cell(statusMark(r.status))))));
}
const loadRequests = () =>
  load(requestsList, 'requests' + (filter ? '?status=' + filter : ''), renderRequests);

// Новая заявка

const number = input => input.value === '' ? null : Number(input.value);
const field = (label, control) => h('label', {}, label, control);
const clientSelect = h('select', { name: 'client_id' });
const vehicleSelect = h('select', { name: 'vehicle_id' });
const advanceInput = h('input', { name: 'advance_pct', type: 'number', min: 10, max: 49, value: 20 });
const termInput = h('input', { name: 'term_months', type: 'number', min: 12, max: 60, value: 36 });
const typeSelect = h('select', { name: 'schedule_type' },
  ...Object.entries(SCHEDULE).map(([value, text]) => h('option', { value, text })));
const preview = h('div', { class: 'preview', 'aria-live': 'polite' });
const submit = h('button', { class: 'btn btn-primary', type: 'submit', text: 'Создать заявку' });

const form = h('form', { novalidate: true },
  h('h3', { text: 'Новая заявка на лизинг' }),
  h('div', { class: 'form' },
    field('Клиент', clientSelect), field('Техника', vehicleSelect), field('Аванс, % (10–49)', advanceInput),
    field('Срок, мес. (12–60)', termInput), field('График платежей', typeSelect)),
  preview,
  h('div', { class: 'actions' },
    h('button', { class: 'btn', type: 'button', text: 'Отмена', onclick: () => dialog.close() }), submit));
const dialog = h('dialog', { 'aria-label': 'Новая заявка' }, form);
document.body.append(dialog);

const formBody = () => ({
  client_id: Number(clientSelect.value), vehicle_id: Number(vehicleSelect.value),
  advance_pct: number(advanceInput), term_months: number(termInput), schedule_type: typeSelect.value,
});

let quoteSerial = 0;
async function updateQuote() {
  const serial = ++quoteSerial;
  let content;
  try {
    const q = await api('quote', formBody());
    const item = (label, value) => h('div', {}, h('span', { text: label }), h('b', { text: value }));
    content = [h('div', { class: 'quote' },
      item('Цена', money(q.price)), item('Аванс', money(q.advance)), item('Финансирование', money(q.financed)),
      item('Выкуп в конце', money(q.buyout)), item('Балл и класс', `${q.score}, ${q.grade}`),
      ...(q.grade === 'D' ? [item('Предварительное решение', 'Отказ')] : [
        item('Ставка', percent(q.rate_bp)), item('Первый платёж', moneyExact(q.payment)),
        item('Проценты за срок', money(q.total_interest))])),
      note('Расчёт по базовой ставке 18 %, в базу не записывается.')];
  } catch (error) {
    content = [failure(error)];
  }
  if (serial === quoteSerial) preview.replaceChildren(...content);
}
form.addEventListener('input', updateQuote);
form.addEventListener('submit', async e => {
  e.preventDefault();
  submit.disabled = true;
  try {
    await api('requests', formBody());
    dialog.close();
    await refresh();
    $('requests').scrollIntoView();
  } catch (error) {
    preview.replaceChildren(failure(error));
  } finally {
    submit.disabled = false;
  }
});

$('new-request').addEventListener('click', async () => {
  try {
    const [clients, vehicles] = await Promise.all([api('clients'), api('vehicles')]);
    clientSelect.replaceChildren(...clients.map(c => h('option', { value: c.id, text: c.name })));
    vehicleSelect.replaceChildren(...vehicles.map(v => h('option',
      { value: v.id, text: `${v.model} · ${CATEGORY[v.category]} · ${money(v.price)}` })));
    advanceInput.value = 20;
    termInput.value = 36;
    preview.replaceChildren(note('Считаем…'));
    dialog.showModal();
    updateQuote();
  } catch (error) {
    alert(error.message);
  }
});

// Распределение

const limitInput = h('input', { type: 'number', min: 1, step: 1000000 });
const rateInput = h('input', { type: 'number', min: 0.01, max: 100, step: 0.25 });
const engineSelect = h('select', {},
  h('option', { value: 'python', text: 'Python' }), h('option', { value: 'java', text: 'Java' }));
const run = h('button', { class: 'btn btn-primary', type: 'submit', text: 'Распределить' });
const allocationStatus = h('div', {});
const allocationResult = h('div', {});
const allocationForm = h('form', { class: 'form panel', novalidate: true },
  field('Лимит финансирования, ₽', limitInput), field('Базовая ставка, % годовых', rateInput),
  field('Движок', engineSelect), run);
$('allocation-body').append(allocationForm, allocationStatus, allocationResult);

function renderDecisions(result) {
  const share = result.fund_used / result.fund_limit;
  const fill = h('i', {});
  fill.style.width = share * 100 + '%';
  allocationResult.replaceChildren(
    h('h3', { class: 'gap', text: `Использовано ${money(result.fund_used)} из ${money(result.fund_limit)} (${decimal.format(share * 100)} %)` }),
    h('div', { class: 'meter', role: 'img', 'aria-label': 'Использованная часть лимита' }, fill),
    note(`Запуск № ${result.run_id}, движок ${result.engine === 'java' ? 'Java' : 'Python'}. Строки идут в порядке приоритета, отказы в конце.`),
    table(['#Заявка', 'Клиент', 'Техника', '#Балл', 'Класс', '#Ставка', '#Финансирование', '#Платёж', 'Решение'],
      result.decisions.map(d => h('tr', {},
        cell(d.id, true), cell(d.client), cell(d.model), cell(d.score, true), cell(d.grade),
        cell(d.rate_bp ? percent(d.rate_bp) : '—', true), cell(money(d.financed), true),
        cell(d.payment ? money(d.payment) : '—', true), cell(statusMark(d.status))))));
}

allocationForm.addEventListener('submit', async e => {
  e.preventDefault();
  run.disabled = true;
  allocationStatus.replaceChildren(note('Распределяем…'));
  const limit = number(limitInput), rate = number(rateInput);
  try {
    const result = await api('allocate', {
      fund_limit: limit === null ? null : Math.round(limit * 100),
      base_rate_bp: rate === null ? null : Math.round(rate * 100),
      engine: engineSelect.value,
    });
    renderDecisions(result);
    allocationStatus.replaceChildren();
    await refresh();
  } catch (error) {
    allocationStatus.replaceChildren(failure(error));
  } finally {
    run.disabled = false;
  }
});

// Договоры

let selected = null;
const contractsList = h('div', {});
const schedule = h('div', {});
$('contracts-body').append(contractsList, schedule);

function renderContracts(list) {
  if (!list.length) {
    contractsList.replaceChildren(note('Договоров пока нет: они появятся после распределения лимита.'));
    return;
  }
  contractsList.replaceChildren(table(
    ['Договор', 'Клиент', 'Техника', '#Финансирование', '#Ставка', '#Оплачено', 'Состояние', ''],
    list.map(c => h('tr', { class: c.id === selected ? 'selected' : '' },
      cell(c.number), cell(c.client), cell(c.model), cell(money(c.financed), true), cell(percent(c.rate_bp), true),
      cell(`${c.paid_count} из ${c.term_months}`, true),
      cell(c.overdue_count ? h('span', { class: 'error', text: `Просрочка: ${c.overdue_count}` })
        : c.paid_count === c.term_months ? 'Закрыт' : 'В графике'),
      cell(h('button', {
        class: 'btn btn-small', type: 'button', text: 'График', 'aria-label': 'График договора ' + c.number,
        onclick: async () => { selected = c.id; renderContracts(list); await loadSchedule(); },
      }))))));
}

function renderSchedule(c) {
  const problem = h('div', {});
  const pay = h('button', {
    class: 'btn btn-primary', type: 'button', text: 'Отметить оплату', disabled: c.paid_count === c.term_months,
    onclick: async () => {
      pay.disabled = true;
      try {
        await api(`contracts/${c.id}/pay`, {});
        await refresh();
      } catch (error) {
        problem.replaceChildren(failure(error));
        pay.disabled = false;
      }
    },
  });
  const rows = c.payments.map(p => h('tr', {},
    cell(p.period_no, true), cell(day(p.due_date)), cell(moneyExact(p.principal), true),
    cell(moneyExact(p.interest), true), cell(moneyExact(p.principal + p.interest), true),
    cell(p.paid_at ? 'Оплачен ' + day(p.paid_at)
      : p.overdue ? h('span', { class: 'error', text: 'Просрочен' }) : 'Ожидается')));
  rows.push(h('tr', { class: 'buyout' },
    cell(''), cell('Выкупной платёж'), cell(moneyExact(c.buyout), true), cell(''),
    cell(moneyExact(c.buyout), true), cell('После последнего месяца')));
  const wrap = table(['#Месяц', 'Срок оплаты', '#Тело долга', '#Проценты', '#Платёж', 'Состояние'], rows);
  wrap.classList.add('schedule');
  schedule.replaceChildren(
    h('div', { class: 'schedule-head' },
      h('h3', { text: `${c.number}: ${SCHEDULE[c.schedule_type].toLowerCase()} график, ${c.client}` }), pay),
    problem, wrap);
}
const loadSchedule = () => load(schedule, 'contracts/' + selected, renderSchedule);

// Сравнение

function chart(results) {
  const W = 760, H = 360, left = 80, right = 90, top = 20, bottom = 50;
  const values = results.flatMap(r => [r.python_ms, r.java_ms]);
  const low = Math.floor(Math.log10(Math.min(...values)));
  const high = Math.ceil(Math.log10(Math.max(...values)));
  const maxN = Math.max(...results.map(r => r.n));
  const x = n => left + (W - left - right) * n / maxN;
  const y = ms => top + (H - top - bottom) * (high - Math.log10(ms)) / (high - low || 1);
  const root = svg('svg', { viewBox: `0 0 ${W} ${H}`, class: 'chart', role: 'img',
    'aria-label': 'Время распределения в Python и Java, логарифмическая шкала' });
  for (let p = low; p <= high; p++) {
    const at = y(10 ** p);
    root.append(svg('line', { x1: left, x2: W - right, y1: at, y2: at, class: 'grid' }),
      svg('text', { x: left - 10, y: at + 4, 'text-anchor': 'end' }, decimal.format(10 ** p) + ' мс'));
  }
  for (let n = 0; n <= maxN; n += 10000) {
    root.append(svg('text', { x: x(n), y: H - bottom + 20, 'text-anchor': 'middle' }, n.toLocaleString('ru-RU')));
  }
  root.append(svg('text', { x: (left + W - right) / 2, y: H - 8, 'text-anchor': 'middle' }, 'Число заявок n'));
  for (const [key, name] of [['python_ms', 'Python'], ['java_ms', 'Java']]) {
    root.append(svg('polyline', { class: 'series ' + name.toLowerCase(),
      points: results.map(r => `${x(r.n)},${y(r[key])}`).join(' ') }));
    for (const r of results) {
      root.append(svg('rect', { class: 'point ' + name.toLowerCase(), x: x(r.n) - 3, y: y(r[key]) - 3, width: 6, height: 6 }));
    }
    const last = results[results.length - 1];
    root.append(svg('text', { class: 'name', x: x(last.n) + 12, y: y(last[key]) + 5 }, name));
  }
  return root;
}

async function loadCompare() {
  const box = $('compare-body');
  try {
    const data = await api('benchmark');
    box.replaceChildren(
      table(['#Заявок n', '#Python, мс', '#Java, мс', '#Ускорение', '#Вызов Java целиком, мс'],
        data.results.map(r => h('tr', {},
          cell(r.n.toLocaleString('ru-RU'), true), cell(decimal.format(r.python_ms), true),
          cell(decimal.format(r.java_ms), true), cell(decimal.format(r.python_ms / r.java_ms) + '×', true),
          cell(decimal.format(r.java_call_ms), true)))),
      note(`Медиана ${data.repeats} повторов, только функция allocate. Последний столбец включает запуск JVM и обмен данными. `
        + 'Ось времени на графике логарифмическая.'),
      h('div', { class: 'panel chart-box' }, chart(data.results)),
      note(`${data.machine.cpu}, ${data.machine.ram_gb} ГБ ОЗУ, ${data.machine.os}, Python ${data.machine.python}, Java ${data.machine.java}.`));
  } catch (error) {
    box.replaceChildren(error.status === 404 ? note(error.message) : failure(error));
  }
}

// После изменения данных обновляются все разделы

async function refresh() {
  await Promise.all([
    load($('summary-body'), 'summary', s => {
      renderSummary(s);
      if (!limitInput.dataset.ready) {
        limitInput.value = s.defaults.fund_limit / 100;
        rateInput.value = s.defaults.base_rate_bp / 100;
        limitInput.dataset.ready = '1';
      }
      if (!allocationResult.hasChildNodes()) {
        allocationResult.replaceChildren(note(s.in_work
          ? `Ждут распределения заявок: ${s.in_work}. Задайте лимит и нажмите «Распределить».`
          : 'Нет заявок для распределения.'));
      }
    }),
    loadRequests(),
    load(contractsList, 'contracts', renderContracts),
    selected ? loadSchedule() : null,
    loadCompare(),
  ]);
}

refresh();
