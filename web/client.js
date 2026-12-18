// Страница клиента: каталог, расчёт, заявка и её ход
import {
  $, CATEGORY, SCHEDULE, api, day, decimal, drawing, failure, field, h, money, moneyExact, note, number,
  percent, svg,
} from './common.js';

const BASE_TERMS = 'Платёж «от»: аванс 49 %, срок 60 месяцев, равные платежи, ставка 18 % годовых.';
const DEMO_INN = '0000000003';
let vehicles = [];
let quote = null;

const current = () => vehicles.find(v => v.id === Number(vehicleSelect.value));
const stockText = v => v.stock ? `В наличии: ${v.stock}` : 'Под заказ: заявка встанет в ожидание';

// Каталог

let category = '';
const sheet = h('div', { class: 'sheet' });
const filters = h('div', { class: 'filters', role: 'group', 'aria-label': 'Категория' });
$('catalog-body').append(filters, sheet);

function renderCatalog() {
  filters.replaceChildren(
    ...[['', 'Все'], ...Object.entries(CATEGORY)].map(([value, text]) => h('button', {
      class: 'btn btn-small', type: 'button', 'aria-pressed': String(value === category), text,
      onclick: () => { category = value; renderCatalog(); },
    })),
    note(BASE_TERMS));
  sheet.replaceChildren(...vehicles.filter(v => !category || v.category === category).map(v => h('article', {},
    drawing(v.model, v.category),
    h('h3', { text: v.model }),
    h('span', { class: 'kind', text: `${CATEGORY[v.category]} · ${money(v.price)}` }),
    h('span', { class: 'from', text: `от ${money(v.from_payment)} в месяц` }),
    h('span', { class: 'kind', text: stockText(v) }),
    h('button', {
      class: 'btn', type: 'button', text: 'Рассчитать', 'aria-label': 'Рассчитать ' + v.model,
      onclick: () => { vehicleSelect.value = v.id; update(); $('calc').scrollIntoView(); },
    }))));
}

// Калькулятор

const vehicleSelect = h('select', {});
const advanceInput = h('input', { type: 'range', min: 10, max: 49, value: 20 });
const termInput = h('input', { type: 'range', min: 12, max: 60, value: 36 });
const typeSelect = h('select', {},
  ...Object.entries(SCHEDULE).map(([value, text]) => h('option', { value, text })));
const advanceValue = h('output', {});
const termValue = h('output', {});
const art = h('div', { class: 'calc-art' });
const figures = h('div', { 'aria-live': 'polite' });
const bars = h('div', { class: 'bars' });
$('calc-body').append(
  h('div', { class: 'calc' },
    h('div', {}, field('Техника', vehicleSelect), art),
    h('div', {},
      h('label', {}, h('span', {}, 'Аванс: ', advanceValue), advanceInput),
      h('label', {}, h('span', {}, 'Срок: ', termValue), termInput),
      field('График платежей', typeSelect), figures)),
  bars);

const conditions = () => ({
  vehicle_id: Number(vehicleSelect.value), advance_pct: number(advanceInput),
  term_months: number(termInput), schedule_type: typeSelect.value,
});

function renderBars() {
  if (!quote) return;
  const rows = quote.schedule;
  const W = Math.max(280, bars.clientWidth), H = 240, left = 70, bottom = 24, top = 10;
  const max = Math.max(...rows.map(r => r.principal + r.interest));
  const step = (W - left) / rows.length;
  const y = v => top + (H - top - bottom) * (1 - v / max);
  const root = svg('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Платежи по месяцам: тело долга и проценты' });
  for (const part of [0, 0.5, 1]) {
    root.append(svg('line', { class: 'grid', x1: left, x2: W, y1: y(max * part), y2: y(max * part) }),
      svg('text', { x: left - 8, y: y(max * part) + 4, 'text-anchor': 'end' },
        decimal.format(Math.round(max * part / 1e5)) + (part ? ' тыс.' : '')));
  }
  rows.forEach((r, i) => {
    const x = left + i * step + step * 0.15, width = step * 0.7;
    const tip = `Месяц ${r.period_no}: тело ${moneyExact(r.principal)}, проценты ${moneyExact(r.interest)}`;
    for (const [name, from, to] of [['principal', 0, r.principal], ['interest', r.principal, r.principal + r.interest]]) {
      const rect = svg('rect', { class: name, x, y: y(to), width, height: y(from) - y(to) });
      rect.append(svg('title', {}, tip));
      root.append(rect);
    }
    if (r.period_no === 1 || r.period_no % 12 === 0) {
      root.append(svg('text', { x: x + width / 2, y: H - 6, 'text-anchor': 'middle' }, r.period_no));
    }
  });
  bars.replaceChildren(h('p', { class: 'note' }, 'Платежи по месяцам, ₽:',
    h('i', { class: 'key principal' }), 'тело долга', h('i', { class: 'key interest' }), 'проценты'), root);
}

let serial = 0;
async function update() {
  const v = current();
  advanceValue.textContent = `${advanceInput.value} %`;
  termValue.textContent = `${termInput.value} мес.`;
  art.replaceChildren(drawing(v.model, v.category), note(`${v.model}: ${money(v.price)}. ${stockText(v)}.`));
  renderTerms();
  const mine = ++serial;
  try {
    const q = await api('quote', conditions());
    if (mine !== serial) return;
    quote = q;
    const item = (label, value) => h('div', {}, h('dt', { text: label }), h('dd', { text: value }));
    figures.replaceChildren(
      h('p', { class: 'payment' },
        h('span', { text: typeSelect.value === 'LINEAR' ? 'Первый платёж' : 'Ежемесячный платёж' }),
        h('b', { text: money(q.payment) })),
      h('dl', {}, item('Аванс', money(q.advance)), item('Выкуп в конце', money(q.buyout)),
        item('Переплата за срок', money(q.total_interest))),
      note(`Ставка ${percent(q.rate_bp)} годовых предварительная: итоговую назначает компания при рассмотрении заявки.`));
    renderBars();
  } catch (error) {
    figures.replaceChildren(failure(error));
  }
}
for (const control of [vehicleSelect, advanceInput, termInput, typeSelect]) control.addEventListener('input', update);
addEventListener('resize', renderBars);

// Заявка

const innInput = () => h('input', { inputmode: 'numeric', maxlength: 12, autocomplete: 'off' });
const applyInn = innInput();
const nameInput = h('input', { maxlength: 200 });
const yearsInput = h('input', { type: 'number', min: 0, max: 200 });
const revenueInput = h('input', { type: 'number', min: 1 });
const found = h('div', { 'aria-live': 'polite' });
const submit = h('button', { class: 'btn btn-primary', type: 'submit', text: 'Проверить ИНН' });
const applyForm = h('form', { novalidate: true }, field('ИНН компании', applyInn), found, submit);
const terms = h('div', { class: 'terms' });
$('apply-body').append(h('div', { class: 'apply' }, applyForm, terms));

// client: null пока ИНН не проверен, {} если компании нет в базе
let client = null;

function renderTerms() {
  const v = current();
  terms.replaceChildren(
    h('h3', { text: 'Условия из расчёта' }), drawing(v.model, v.category),
    h('dl', {}, ...[['Техника', v.model], ['Аванс', `${advanceInput.value} %`], ['Срок', `${termInput.value} мес.`],
      ['График', SCHEDULE[typeSelect.value]]].map(([k, value]) => h('div', {}, h('dt', { text: k }), h('dd', { text: value })))),
    h('a', { href: '#calc', text: 'Изменить условия' }));
}

function resetApply() {
  client = null;
  found.replaceChildren();
  submit.textContent = 'Проверить ИНН';
}
applyInn.addEventListener('input', resetApply);

function checkedInn(input) {
  const inn = input.value.trim();
  if (!/^(\d{10}|\d{12})$/.test(inn)) throw new Error('ИНН состоит из 10 или 12 цифр.');
  return inn;
}

async function checkInn() {
  const inn = checkedInn(applyInn);
  try {
    client = (await api('client?inn=' + inn)).client;
    found.replaceChildren(h('p', { class: 'done', text: client.name }));
  } catch (error) {
    if (error.status !== 404) throw error;
    client = {};
    found.replaceChildren(
      note('Компании с таким ИНН у нас ещё нет. Заполните три поля.'),
      h('div', { class: 'form' }, field('Название', nameInput), field('Лет на рынке', yearsInput),
        field('Годовая выручка, ₽', revenueInput)));
  }
  submit.textContent = 'Отправить заявку';
}

async function send() {
  const inn = checkedInn(applyInn);
  if (!client.id) {
    const revenue = number(revenueInput);
    client = await api('clients', {
      inn, name: nameInput.value, years_active: number(yearsInput),
      annual_revenue: revenue === null ? null : Math.round(revenue * 100),
    });
  }
  const request = await api('requests', { client_id: client.id, ...conditions() });
  resetApply();
  found.replaceChildren(h('p', { class: 'done', role: 'status',
    text: `Заявка № ${request.id} отправлена. Её ход виден ниже, в разделе «Мои заявки».` }));
  mineInn.value = inn;
  await Promise.all([showMine(), loadVehicles()]);
}

applyForm.addEventListener('submit', async e => {
  e.preventDefault();
  submit.disabled = true;
  try {
    await (client ? send() : checkInn());
  } catch (error) {
    found.querySelector('.error')?.remove();
    found.append(failure(error));
  } finally {
    submit.disabled = false;
  }
});

// Мои заявки

const STATE = {
  NEW: 'На рассмотрении', WAIT_LIMIT: 'Одобрение ожидает финансирования', WAIT_STOCK: 'Ожидает поступления техники',
  REJECTED: 'Отказано', APPROVED: 'Одобрена',
};
const STEP = { NEW: 1, WAIT_LIMIT: 2, WAIT_STOCK: 2, REJECTED: 2, APPROVED: 3 };

const mineInn = innInput();
const mineList = h('div', { 'aria-live': 'polite' });
const mineForm = h('form', { class: 'lookup', novalidate: true },
  field('ИНН компании', mineInn), h('button', { class: 'btn', type: 'submit', text: 'Показать' }));
const how = h('ol', { class: 'how' }, ...[
  ['Подана', 'Заявка с условиями из калькулятора попадает сотруднику.'],
  ['Рассмотрена', 'Компания оценивает клиента и распределяет лимит финансирования.'],
  ['Договор', 'При одобрении появляется номер договора и график платежей.'],
].map(([title, text]) => h('li', {}, h('b', { text: title }), h('span', { text }))));
$('mine-body').append(mineForm, note(`Учебный ИНН для показа: ${DEMO_INN}. Пароль не нужен, это упрощение учебного проекта.`),
  mineList, how);
$('mine').append(h('div', { class: 'ground' }, h('img', { src: 'img/gazelle.svg', alt: 'Чертёж фургона ГАЗель', width: 640, height: 290 })));

function card(r) {
  const step = STEP[r.status];
  const track = h('ol', { class: 'track' }, ...['Подана', 'Рассмотрена', 'Договор'].map((text, i) => h('li', {
    class: i >= step ? '' : r.status === 'REJECTED' && i === 1 ? 'no' : 'on', text,
  })));
  const payment = r.next_payment;
  return h('article', {},
    drawing(r.model, r.category),
    h('div', {}, h('h3', { text: r.model }),
      note(`Заявка № ${r.id} от ${day(r.created_at)}: аванс ${r.advance_pct} %, ${r.term_months} мес., `
        + `${SCHEDULE[r.schedule_type].toLowerCase()} график.`)),
    h('div', {}, track,
      h('b', { class: r.status === 'REJECTED' ? 'error' : '', text: STATE[r.status] }),
      r.contract_number ? h('div', { text: `Договор ${r.contract_number}` }) : null,
      payment ? h('div', { class: payment.overdue ? 'error' : '',
        text: `${payment.overdue ? 'Просрочен платёж' : 'Ближайший платёж'} ${moneyExact(payment.amount)}, срок ${day(payment.due_date)}` }) : null));
}

async function showMine() {
  try {
    const data = await api('client?inn=' + checkedInn(mineInn));
    how.hidden = data.requests.length > 0;
    mineList.replaceChildren(h('h3', { class: 'gap', text: data.client.name }),
      data.requests.length ? h('div', { class: 'cards' }, ...data.requests.map(card)) : note('Заявок пока нет.'));
  } catch (error) {
    how.hidden = false;
    mineList.replaceChildren(failure(error));
  }
}
mineForm.addEventListener('submit', e => { e.preventDefault(); showMine(); });

// Запуск

async function loadVehicles() {
  vehicles = await api('vehicles');
  const chosen = vehicleSelect.value;
  vehicleSelect.replaceChildren(...vehicles.map(v => h('option', { value: v.id, text: `${v.model} · ${CATEGORY[v.category]}` })));
  vehicleSelect.value = chosen || vehicles.find(v => v.model === 'КАМАЗ 54901')?.id || vehicles[0]?.id;
  renderCatalog();
}

async function start() {
  sheet.replaceChildren(note('Загрузка…'));
  try {
    await loadVehicles();
    if (!vehicles.length) {
      sheet.replaceChildren(note('Техники пока нет. Заполните базу: python -m app.seed'));
      return;
    }
    await update();
  } catch (error) {
    sheet.replaceChildren(failure(error));
  }
}
start();
