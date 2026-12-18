// Страница сотрудника
import {
  $, CATEGORY, SCHEDULE, STATUS, api, cell, day, decimal, drawing, failure, field, h, load, millions, money,
  moneyExact, note, number, percent, statusMark, table,
} from './common.js';

const modelCell = item => cell(h('span', { class: 'model' }, drawing(item.model, item.category), item.model));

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
  const total = s.categories.reduce((sum, c) => sum + c.financed, 0) || 1;
  const portfolio = s.categories.map(c => {
    const share = h('i', {});
    share.style.width = c.financed / total * 100 + '%';
    return h('li', {}, drawing(null, c.category), h('div', {},
      h('div', { class: 'row' }, h('b', { text: CATEGORY[c.category] }), h('span', { text: money(c.financed) })),
      h('div', { class: 'share' }, share),
      h('span', { class: 'note', text: `договоров: ${c.contracts}, доля ${Math.round(c.financed / total * 100)} %` })));
  });
  const upcoming = s.upcoming.map(p => h('tr', {},
    h('td', {}, h('span', { class: p.overdue ? 'error' : '', text: day(p.due_date) }),
      p.overdue ? h('small', { class: 'error', text: 'просрочен' }) : null),
    h('td', {}, h('span', { text: p.client }), h('small', { text: `${p.number}, ${p.model}` })),
    cell(money(p.amount), true)));
  $('summary-body').replaceChildren(
    h('div', { class: 'columns' },
      h('div', {}, h('h3', { text: 'Портфель по категориям' }), h('ul', { class: 'portfolio' }, ...portfolio)),
      h('div', {}, h('h3', { text: 'Ближайшие платежи' }), upcoming.length
        ? h('div', { class: 'table-wrap upcoming' }, h('table', {}, h('tbody', {}, ...upcoming)))
        : note('Неоплаченных платежей нет.'))),
    h('h3', { class: 'gap', text: 'Заявки по статусам' }), bar, legend,
    note(run
      ? `Последнее распределение: ${day(run.created_at)}, движок ${run.engine === 'java' ? 'Java' : 'Python'}, `
        + `использовано ${money(run.fund_used)} из ${money(run.fund_limit)}, ставка ${percent(run.base_rate_bp)}.`
      : 'Распределение ещё не запускалось.'));
}

// Разбор балла: раскрывается строкой под заявкой

const years = n => `${n} ${n % 10 === 1 && n % 100 !== 11 ? 'год'
  : [2, 3, 4].includes(n % 10) && ![12, 13, 14].includes(n % 100) ? 'года' : 'лет'}`;
const RULES = {
  advance: ['Аванс', v => v + ' %'],
  years: ['Возраст бизнеса', years],
  load: ['Нагрузка', v => `платежи за год: ${v || 'меньше 1'} % выручки`],
  liquidity: ['Ликвидность техники', v => CATEGORY[v]],
  overdue: ['Просрочки', v => v ? `было просрочек: ${v}` : 'просрочек нет'],
};

function breakdown(b) {
  const rules = b.parts.map(p => {
    const [name, show] = RULES[p.rule];
    const fill = h('i', {});
    fill.style.width = p.points / p.max * 100 + '%';
    return h('li', {}, h('b', { text: name }), h('span', { class: 'value', text: show(p.value) }),
      h('div', { class: 'share' }, fill), h('span', { class: 'points', text: `${p.points} из ${p.max}` }));
  });
  const rate = b.rate_bp === null ? 'Отказ'
    : `ставка ${percent(b.base_rate_bp)} + ${percent(b.markup_bp)} = ${percent(b.rate_bp)}`;
  return [h('ul', {}, ...rules), h('p', { class: 'total' },
    h('b', { text: `Сумма ${b.score} из 100` }),
    h('span', { text: `класс ${b.grade} (${b.grade === 'D' ? 'ниже' : 'от'} ${b.threshold})` }),
    h('span', { class: b.rate_bp === null ? 'error' : '', text: rate }))];
}

function scoreCell(id, score) {
  if (score === null) return cell('—', true);
  const button = h('button', {
    class: 'score', type: 'button', text: String(score), 'aria-expanded': 'false',
    'aria-label': `Балл ${score}, заявка ${id}: показать разбор`,
    onclick: async () => {
      const row = button.closest('tr');
      if (button.getAttribute('aria-expanded') === 'true') {
        button.setAttribute('aria-expanded', 'false');
        row.nextElementSibling.remove();
        return;
      }
      button.setAttribute('aria-expanded', 'true');
      // ширина по видимой части, чтобы на телефоне разбор не уезжал вместе с таблицей
      const box = h('div', { class: 'breakdown', 'aria-live': 'polite' });
      box.style.width = row.closest('.table-wrap').clientWidth + 'px';
      row.after(h('tr', { class: 'detail' }, h('td', { colspan: row.cells.length }, box)));
      box.append(note('Загрузка…'));
      try {
        box.replaceChildren(...breakdown(await api(`requests/${id}/score`)));
      } catch (error) {
        box.replaceChildren(failure(error));
      }
    },
  });
  return cell(button, true);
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
      cell(r.id, true), cell(r.client), modelCell(r), cell(money(r.price), true), cell(r.advance_pct + ' %', true),
      cell(r.term_months, true), cell(SCHEDULE[r.schedule_type]), scoreCell(r.id, r.score), cell(r.grade ?? '—'),
      cell(statusMark(r.status))))));
}
const loadRequests = () =>
  load(requestsList, 'requests' + (filter ? '?status=' + filter : ''), renderRequests);

// Новая заявка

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
      { value: v.id, text: `${v.model} · ${CATEGORY[v.category]}` })));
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
        cell(d.id, true), cell(d.client), cell(d.model), scoreCell(d.id, d.score), cell(d.grade),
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
      cell(c.number), cell(c.client), modelCell(c), cell(money(c.financed), true), cell(percent(c.rate_bp), true),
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
    h('div', { class: 'contract-card' }, drawing(c.model, c.category), h('dl', {},
      ...[['Техника', c.model], ['Финансирование', money(c.financed)], ['Ставка', percent(c.rate_bp)],
        ['Аванс', c.advance_pct + ' %'], ['Срок', c.term_months + ' мес.'], ['Класс клиента', c.grade],
        ['Выкуп', money(c.buyout)], ['Подписан', day(c.signed_at)]]
        .map(([k, v]) => h('div', {}, h('dt', { text: k }), h('dd', { text: v }))))),
    problem, wrap);
}
const loadSchedule = () => load(schedule, 'contracts/' + selected, renderSchedule);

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
  ]);
}

refresh();
