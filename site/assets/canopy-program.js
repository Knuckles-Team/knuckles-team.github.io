/* Program table: search, a core or connectors filter, sortable columns, and a short list on phones.
   The page ships the whole table; this script only hides rows and reorders them. */
(function () {
  var wrap = document.querySelector('[data-program]');
  if (!wrap) return;
  var table = wrap.querySelector('table'), body = table.tBodies[0];
  var rows = Array.prototype.slice.call(body.rows), total = rows.length;
  var phone = window.matchMedia('(max-width: 640px)');
  var expanded = false;
  var tools = document.createElement('div');
  tools.className = 'canopy-tools';
  tools.innerHTML = '<input type="search" aria-label="Search repositories" placeholder="Search repositories">' +
    '<select aria-label="Kind"><option value="all">Core and connectors</option><option value="core">Core</option>' +
    '<option value="connector">Connectors</option></select><span class="canopy-count" aria-live="polite"></span>' +
    '<button type="button" hidden></button>';
  wrap.parentNode.insertBefore(tools, wrap);
  var q = tools.querySelector('input'), kind = tools.querySelector('select');
  var count = tools.querySelector('.canopy-count'), more = tools.querySelector('button');
  function apply() {
    var term = q.value.trim().toLowerCase(), k = kind.value;
    var narrowed = term !== '' || k !== 'all';
    var limited = phone.matches && !expanded && !narrowed;
    var shown = 0;
    rows.forEach(function (r) {
      var ok = (!term || r.dataset.name.indexOf(term) >= 0) && (k === 'all' || r.dataset.kind === k) &&
        (!limited || r.dataset.first === '1');
      r.hidden = !ok;
      if (ok) shown++;
    });
    count.textContent = shown + ' of ' + total + ' repositories';
    more.hidden = !phone.matches || narrowed;
    more.textContent = expanded ? 'Show fewer' : 'Show all ' + total;
  }
  more.addEventListener('click', function () { expanded = !expanded; apply(); });
  q.addEventListener('input', apply);
  kind.addEventListener('change', apply);
  if (phone.addEventListener) phone.addEventListener('change', apply);
  Array.prototype.forEach.call(table.tHead.rows[0].cells, function (th, i) {
    var b = document.createElement('button');
    b.type = 'button'; b.className = 'canopy-sort'; b.textContent = th.textContent;
    th.textContent = ''; th.appendChild(b);
    b.addEventListener('click', function () {
      var dir = th.getAttribute('aria-sort') === 'ascending' ? 'descending' : 'ascending';
      Array.prototype.forEach.call(table.tHead.rows[0].cells, function (c) { c.removeAttribute('aria-sort'); });
      th.setAttribute('aria-sort', dir);
      var sign = dir === 'ascending' ? 1 : -1;
      rows.sort(function (a, c) {
        var x = a.cells[i], y = c.cells[i];
        if (i === 0) return sign * x.textContent.localeCompare(y.textContent);
        return sign * (Number(x.dataset.v) - Number(y.dataset.v));
      });
      rows.forEach(function (r) { body.appendChild(r); });
    });
  });
  apply();
})();
