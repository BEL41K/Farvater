// Общее для обеих страниц: форматы, построение элементов, запросы
export const STATUS = { NEW: 'Новая', APPROVED: 'Одобрена', WAIT_LIMIT: 'Ждёт лимита', WAIT_STOCK: 'Ждёт технику', REJECTED: 'Отказ' };
export const SCHEDULE = { ANNUITY: 'Аннуитетный', LINEAR: 'Линейный' };
export const CATEGORY = { TRUCK: 'Грузовик', VAN: 'Фургон', BUS: 'Автобус', SPECIAL: 'Спецтехника' };

const rubles = new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB', maximumFractionDigits: 0 });
const exact = new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB', minimumFractionDigits: 2 });
export const decimal = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 });
export const money = kopecks => rubles.format(kopecks / 100);
export const moneyExact = kopecks => exact.format(kopecks / 100);
export const millions = kopecks => decimal.format(Math.round(kopecks / 1e6) / 100) + ' млн ₽';
export const percent = bp => decimal.format(bp / 100) + ' %';
export const day = iso => iso.slice(0, 10).split('-').reverse().join('.');

export const $ = id => document.getElementById(id);

// Данные попадают в страницу только через textContent
export function h(tag, props = {}, ...children) {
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

export function svg(tag, attrs = {}, text) {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  if (text != null) node.textContent = text;
  return node;
}

export async function api(path, body) {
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

export const note = text => h('p', { class: 'note', text });
export const failure = error => h('p', { class: 'error', role: 'alert', text: error.message });
export const statusMark = s => h('span', { class: 'status', 'data-s': s, text: STATUS[s] });

export function table(headers, rows) {
  // заголовок с «#» выравнивается по правому краю, как числа
  return h('div', { class: 'table-wrap' }, h('table', {},
    h('thead', {}, h('tr', {}, ...headers.map(t => h('th', { class: t.startsWith('#') ? 'num' : '', text: t.replace('#', '') })))),
    h('tbody', {}, ...rows)));
}
export const cell = (content, numeric = false) =>
  h('td', { class: numeric ? 'num' : '' }, content instanceof Node ? content : String(content));

export async function load(container, path, render) {
  if (!container.hasChildNodes()) container.replaceChildren(note('Загрузка…'));
  try {
    render(await api(path));
  } catch (error) {
    container.replaceChildren(failure(error));
  }
}

// Чертежи техники: по названию модели, запасной вариант по категории
const DRAWINGS = {
  'КАМАЗ 54901': 'kamaz', 'МАЗ 5440': 'maz', 'ГАЗель NEXT фургон': 'gazelle', 'Sollers Atlant': 'sollers',
  'ЛиАЗ 5292': 'liaz', 'ПАЗ Vector Next': 'paz', 'Автокран КС-55713': 'crane', 'Экскаватор-погрузчик МТЗ': 'backhoe',
};
const FALLBACK = { TRUCK: 'kamaz', VAN: 'gazelle', BUS: 'liaz', SPECIAL: 'crane' };
export const drawing = (model, category, className = '') => h('img', {
  src: `img/${DRAWINGS[model] ?? FALLBACK[category]}.svg`, class: 'drawing ' + className,
  alt: model ? `Чертёж: ${model}` : `Чертёж: ${CATEGORY[category].toLowerCase()}`, width: 640, height: 290,
});

export const field = (label, control) => h('label', {}, label, control);
export const number = input => input.value === '' ? null : Number(input.value);
