// Глубиномер: заменяет полосу прокрутки. Лента едет вдвое медленнее страницы.
(() => {
  const SPEED = 0.5;        // пикселей ленты на пиксель прокрутки
  const PX_PER_M = 1;       // масштаб ленты
  const gauge = document.getElementById('gauge');
  const strip = document.getElementById('gauge-strip');
  const needle = document.getElementById('gauge-needle');
  const sections = [...document.querySelectorAll('main section')];
  const root = document.documentElement;
  let links = [], lastHeight = 0;

  const maxScroll = () => Math.max(0, root.scrollHeight - innerHeight);
  const topOf = s => Math.min(maxScroll(), Math.max(0, s.offsetTop - 56));

  function build() {
    lastHeight = root.scrollHeight;
    strip.replaceChildren();
    const depth = Math.round(maxScroll() * SPEED / PX_PER_M);
    for (let m = 0; m <= depth; m += 10) {
      const t = document.createElement('i');
      t.className = m % 100 ? 'tick' : 'tick major';
      t.style.top = m * PX_PER_M + 'px';
      if (m % 100 === 0) t.dataset.m = m;
      strip.append(t);
    }
    links = sections.map(s => {
      const a = document.createElement('a');
      a.href = '#' + s.id;
      a.textContent = s.dataset.label;
      a.style.top = topOf(s) * SPEED + 'px';
      strip.append(a);
      return a;
    });
    // числа шкалы под названиями разделов не выводятся, чтобы тексты не накладывались
    for (const tick of strip.querySelectorAll('[data-m]')) {
      const y = tick.dataset.m * PX_PER_M;
      if (sections.some(s => y > topOf(s) * SPEED - 2 && y < topOf(s) * SPEED + 36)) delete tick.dataset.m;
    }
    update();
  }

  function update() {
    strip.style.transform = `translateY(${-scrollY * SPEED}px)`;
    const label = document.createElement('span');
    label.textContent = Math.round(scrollY * SPEED / PX_PER_M) + ' м';
    needle.replaceChildren(label);
    let current = 0;
    sections.forEach((s, i) => { if (scrollY >= topOf(s) - innerHeight / 3) current = i; });
    links.forEach((a, i) => i === current ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current'));
  }

  // Ленту можно тянуть мышью; короткое нажатие остаётся кликом по ссылке.
  let drag = null;
  gauge.addEventListener('pointerdown', e => { drag = { y: e.clientY, from: scrollY, moved: false }; });
  addEventListener('pointermove', e => {
    if (!drag) return;
    const dy = e.clientY - drag.y;
    if (Math.abs(dy) > 4) drag.moved = true;
    if (drag.moved) scrollTo({ top: drag.from - dy / SPEED, behavior: 'instant' });
  });
  addEventListener('pointerup', () => { if (drag) setTimeout(() => { drag = null; }); });
  gauge.addEventListener('click', e => { if (drag?.moved) e.preventDefault(); });
  gauge.addEventListener('dragstart', e => e.preventDefault());

  addEventListener('scroll', update, { passive: true });
  addEventListener('resize', build);
  new ResizeObserver(() => { if (root.scrollHeight !== lastHeight) build(); }).observe(document.querySelector('main'));
  build();
})();
