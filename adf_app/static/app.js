(function () {
  // menu HP
  var t = document.querySelector('.tombol-menu'), nav = document.querySelector('.nav');
  if (t && nav) t.addEventListener('click', function () {
    var b = nav.classList.toggle('buka'); t.setAttribute('aria-expanded', b ? 'true' : 'false');
  });
  // menu admin di HP
  var ta = document.querySelector('.tombol-menu-admin'), ma = document.getElementById('menu-admin');
  if (ta && ma) ta.addEventListener('click', function () {
    var b = ma.classList.toggle('buka'); ta.setAttribute('aria-expanded', b ? 'true' : 'false');
  });
  // konfirmasi sebelum menghapus
  document.querySelectorAll('form[data-konfirmasi]').forEach(function (f) {
    f.addEventListener('submit', function (e) { if (!confirm(f.dataset.konfirmasi)) e.preventDefault(); });
  });
  // pratinjau foto yang akan diunggah
  var inp = document.getElementById('foto-baru'), pr = document.getElementById('pratinjau');
  if (inp && pr) inp.addEventListener('change', function () {
    pr.innerHTML = '';
    Array.prototype.forEach.call(inp.files, function (f) {
      var li = document.createElement('div'); li.className = 'g';
      var im = document.createElement('img'); im.src = URL.createObjectURL(f); im.alt = '';
      var sp = document.createElement('span'); sp.textContent = f.name;
      li.appendChild(im); li.appendChild(sp); pr.appendChild(li);
    });
  });
  // format harga saat mengetik (45000 -> 45.000)
  var h = document.getElementById('harga');
  if (h) h.addEventListener('input', function () {
    var d = h.value.replace(/\D/g, ''); h.value = d.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  });
  // submit sekali saja
  document.querySelectorAll('form[data-sekali]').forEach(function (f) {
    f.addEventListener('submit', function () {
      var b = f.querySelector('button[type=submit]'); if (b) { b.disabled = true; b.textContent = 'Mengirim...'; }
    });
  });
  // slider: dipakai di beranda (geser otomatis) dan halaman detail (manual, tinggi mengikuti bentuk foto)
  function pasangSlider(sl) {
    var track = sl.querySelector('.slider-track'),
        jendela = sl.querySelector('.slider-jendela'),
        slides = sl.querySelectorAll('.slide'),
        dots = sl.querySelectorAll('.slider-dots button'),
        n = slides.length, i = 0, timer = null, JEDA = 4500,
        otomatis = sl.getAttribute('data-auto') !== '0',
        sesuaiTinggi = sl.classList.contains('slider-detail'),
        kurangGerak = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var tinggi = function () { if (sesuaiTinggi && jendela) jendela.style.height = slides[i].offsetHeight + 'px'; };
    var tampil = function (k) {
      i = (k + n) % n;
      track.style.transform = 'translateX(' + (-100 * i) + '%)';
      slides.forEach(function (s, x) {
        if (x === i) { s.removeAttribute('aria-hidden'); s.removeAttribute('tabindex'); }
        else { s.setAttribute('aria-hidden', 'true'); s.setAttribute('tabindex', '-1'); }
      });
      dots.forEach(function (d, x) { d.classList.toggle('aktif', x === i); d.setAttribute('aria-selected', x === i ? 'true' : 'false'); });
      tinggi();
    };
    var mulai = function () { if (n > 1 && otomatis && !kurangGerak) { clearInterval(timer); timer = setInterval(function () { tampil(i + 1); }, JEDA); } };
    var henti = function () { clearInterval(timer); };
    tinggi();
    window.addEventListener('resize', tinggi);
    if (n > 1) {
      dots.forEach(function (d, x) { d.addEventListener('click', function () { tampil(x); mulai(); }); });
      var kiri = sl.querySelector('.slider-panah.kiri'), kanan = sl.querySelector('.slider-panah.kanan');
      if (kiri) kiri.addEventListener('click', function () { tampil(i - 1); mulai(); });
      if (kanan) kanan.addEventListener('click', function () { tampil(i + 1); mulai(); });
      sl.addEventListener('keydown', function (e) {
        if (e.key === 'ArrowLeft') { tampil(i - 1); mulai(); } else if (e.key === 'ArrowRight') { tampil(i + 1); mulai(); }
      });
      sl.addEventListener('mouseenter', henti); sl.addEventListener('mouseleave', mulai);
      sl.addEventListener('focusin', henti); sl.addEventListener('focusout', mulai);
      document.addEventListener('visibilitychange', function () { document.hidden ? henti() : mulai(); });
      var x0 = null;
      sl.addEventListener('touchstart', function (e) { x0 = e.touches[0].clientX; henti(); }, { passive: true });
      sl.addEventListener('touchend', function (e) {
        if (x0 !== null) { var dx = e.changedTouches[0].clientX - x0; if (Math.abs(dx) > 40) tampil(i + (dx < 0 ? 1 : -1)); }
        x0 = null; mulai();
      }, { passive: true });
      mulai();
    }
  }
  document.querySelectorAll('.slider').forEach(pasangSlider);
  // dropdown kustom: pengganti <select> bawaan (tombol + daftar melayang, tutup saat klik di luar)
  var dropdowns = [], terbuka = null, ketik = '', ketikT = null;
  function tutupDD() {
    if (!terbuka) return;
    terbuka.menu.hidden = true; terbuka.btn.setAttribute('aria-expanded', 'false');
    terbuka.wrap.classList.remove('buka'); terbuka = null;
  }
  function posisiDD(d) {
    var r = d.btn.getBoundingClientRect(), sx = window.pageXOffset, sy = window.pageYOffset;
    d.menu.style.minWidth = r.width + 'px'; d.menu.style.left = (r.left + sx) + 'px';
    var tinggi = d.menu.offsetHeight, bawah = window.innerHeight - r.bottom, atas = r.top;
    var keAtas = tinggi + 12 > bawah && atas > bawah;
    d.menu.classList.toggle('ke-atas', keAtas);
    d.menu.style.top = (keAtas ? r.top + sy - tinggi - 6 : r.bottom + sy + 6) + 'px';
  }
  function setDD(d, idx, kirim) {
    var opt = d.sel.options[idx]; if (!opt) return;
    d.sel.selectedIndex = idx;
    d.label.textContent = opt.text;
    d.items.forEach(function (li, i) { li.setAttribute('aria-selected', i === idx ? 'true' : 'false'); li.classList.toggle('dipilih', i === idx); });
    if (kirim) d.sel.dispatchEvent(new Event('change', { bubbles: true }));
  }
  function fokusItem(d, idx) {
    idx = Math.max(0, Math.min(d.items.length - 1, idx)); d.aktif = idx;
    d.items.forEach(function (li, i) { li.classList.toggle('sorot', i === idx); });
    d.items[idx].scrollIntoView({ block: 'nearest' });
    d.btn.setAttribute('aria-activedescendant', d.items[idx].id);
  }
  function bukaDD(d) {
    if (terbuka && terbuka !== d) tutupDD();
    d.menu.hidden = false; d.btn.setAttribute('aria-expanded', 'true'); d.wrap.classList.add('buka'); terbuka = d;
    posisiDD(d); fokusItem(d, d.sel.selectedIndex < 0 ? 0 : d.sel.selectedIndex);
  }
  document.querySelectorAll('select').forEach(function (sel, n) {
    if (sel.multiple || sel.size > 1) return;
    var wrap = document.createElement('div'); wrap.className = 'dd';
    var btn = document.createElement('button'); btn.type = 'button'; btn.className = 'dd-btn';
    btn.setAttribute('aria-haspopup', 'listbox'); btn.setAttribute('aria-expanded', 'false');
    var label = document.createElement('span'); label.className = 'dd-label';
    var chev = document.createElement('span'); chev.className = 'dd-chev'; chev.setAttribute('aria-hidden', 'true');
    btn.appendChild(label); btn.appendChild(chev);
    var menu = document.createElement('ul'); menu.className = 'dd-menu'; menu.setAttribute('role', 'listbox'); menu.hidden = true;
    menu.id = 'dd-' + n;
    var d = { sel: sel, wrap: wrap, btn: btn, label: label, menu: menu, items: [], aktif: 0 };
    Array.prototype.forEach.call(sel.options, function (opt, i) {
      var li = document.createElement('li'); li.setAttribute('role', 'option'); li.id = 'dd-' + n + '-' + i;
      li.textContent = opt.text; if (opt.disabled) li.setAttribute('aria-disabled', 'true');
      li.addEventListener('mousemove', function () { fokusItem(d, i); });
      li.addEventListener('click', function () { if (opt.disabled) return; setDD(d, i, true); tutupDD(); btn.focus(); });
      menu.appendChild(li); d.items.push(li);
    });
    if (sel.getAttribute('aria-label')) btn.setAttribute('aria-label', sel.getAttribute('aria-label'));
    else if (sel.id) { var lb = document.querySelector('label[for="' + sel.id + '"]'); if (lb) { if (!lb.id) lb.id = 'lb-' + sel.id; btn.setAttribute('aria-labelledby', lb.id); } }
    sel.classList.add('dd-asli'); sel.tabIndex = -1; sel.setAttribute('aria-hidden', 'true');
    sel.parentNode.insertBefore(wrap, sel); wrap.appendChild(btn); wrap.appendChild(sel);
    document.body.appendChild(menu);                       // melayang (position: absolute) di atas halaman
    setDD(d, sel.selectedIndex < 0 ? 0 : sel.selectedIndex, false);
    sel.addEventListener('focus', function () { btn.focus(); });
    btn.addEventListener('click', function () { terbuka === d ? tutupDD() : bukaDD(d); });
    btn.addEventListener('keydown', function (e) {
      var k = e.key, buka = terbuka === d;
      if (k === 'ArrowDown' || k === 'ArrowUp') {
        e.preventDefault(); if (!buka) { bukaDD(d); return; }
        fokusItem(d, d.aktif + (k === 'ArrowDown' ? 1 : -1));
      } else if (k === 'Home' && buka) { e.preventDefault(); fokusItem(d, 0); }
      else if (k === 'End' && buka) { e.preventDefault(); fokusItem(d, d.items.length - 1); }
      else if ((k === 'Enter' || k === ' ') && buka) { e.preventDefault(); setDD(d, d.aktif, true); tutupDD(); }
      else if (k === 'Escape' && buka) { e.preventDefault(); tutupDD(); }
      else if (k === 'Tab' && buka) { tutupDD(); }
      else if (k.length === 1 && !e.ctrlKey && !e.metaKey && k !== ' ') {          // ketik huruf untuk melompat
        ketik += k.toLowerCase(); clearTimeout(ketikT); ketikT = setTimeout(function () { ketik = ''; }, 700);
        for (var i = 0; i < d.items.length; i++) if (d.items[i].textContent.toLowerCase().indexOf(ketik) === 0) {
          if (buka) fokusItem(d, i); else setDD(d, i, true); break;
        }
      }
    });
    dropdowns.push(d);
  });
  // klik / sentuh di luar dropdown = tutup
  document.addEventListener('pointerdown', function (e) {
    if (terbuka && !terbuka.menu.contains(e.target) && !terbuka.wrap.contains(e.target)) tutupDD();
  });
  window.addEventListener('resize', function () { if (terbuka) posisiDD(terbuka); });
  window.addEventListener('scroll', function (e) {
    if (terbuka && !terbuka.menu.contains(e.target)) { if (e.target === document || e.target === window) posisiDD(terbuka); else tutupDD(); }
  }, true);
})();
