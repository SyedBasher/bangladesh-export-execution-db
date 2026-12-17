/* Roptani (BEOED) firm registry explorer.
   Reads the two JSON extracts regenerated alongside the public CSVs. Nothing here
   invents a value: a field that is absent in the data is rendered as an em dash rather
   than defaulted, because this table is presented as observed registry evidence. */

const state = { firms: [], links: [], search: '', district: '', sector: '' };
const $ = (s) => document.querySelector(s);

const EM_DASH = '—';

/* Messages in the page's language: research_page() in scripts/build_site.py puts them on the explorer card
   (owner, 17 Dec 2026: the Bangla page in Bangla). English is the fallback. */
const TEXT = Object.assign({
  js_unavailable_row: 'The public explorer could not load. The CSV downloads below carry the same data.',
  js_unavailable: 'Explorer unavailable',
  js_count: '{firms} firms · {links} observed links',
  js_none: 'No matching firms.',
  js_registration: 'EPB registration: {raw}'
}, JSON.parse((document.querySelector('.explorer-card') || {}).dataset?.text || '{}'));
const BN = '০১২৩৪৫৬৭৮৯';
const num = (n) => (TEXT.digits === 'bn' ? String(n).replace(/[0-9]/g, (d) => BN[d]) : String(n));
const fill = (s, vals) => s.replace(/\{(\w+)\}/g, (m, k) => (k in vals ? vals[k] : m));

/* The data files sit beside this script. Resolving them against the script's own address
   lets the same file serve research.html and bn/research.html. */
const ASSETS = new URL('.', document.currentScript.src);

function escapeHtml(s) {
  return String(s ?? '').replace(/[&<>'"]/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#039;', '"': '&quot;'
  }[c]));
}

async function loadData() {
  try {
    const [firms, links] = await Promise.all([
      fetch(new URL('firm_registry.json', ASSETS)).then((r) => r.json()),
      fetch(new URL('firm_product_links.json', ASSETS)).then((r) => r.json())
    ]);
    state.firms = firms;
    state.links = links;
    populateFilters();
    render();
  } catch (err) {
    $('#firmTable').innerHTML =
      `<tr><td colspan="5">${escapeHtml(TEXT.js_unavailable_row)}</td></tr>`;
    $('#resultCount').textContent = TEXT.js_unavailable;
    console.error(err);
  }
}

/* sector_group is the controlled column built in src/beod/firm_registry.py. The raw
   sector_tags are kept in the data and searched, but they are free text from EPB and
   make a filter list of near-duplicates, so the dropdown uses the canonical groups. */
function sectorGroupsOf(firm) {
  return String(firm.sector_group || '')
    .split(';')
    .map((s) => s.trim())
    .filter(Boolean);
}

function populateFilters() {
  const districts = [...new Set(state.firms.map((d) => d.district).filter(Boolean))].sort();
  const sectors = [...new Set(state.firms.flatMap(sectorGroupsOf))].sort();
  districts.forEach((v) =>
    $('#district').insertAdjacentHTML('beforeend', `<option value="${escapeHtml(v)}">${escapeHtml(v)}</option>`));
  sectors.forEach((v) =>
    $('#sector').insertAdjacentHTML('beforeend', `<option value="${escapeHtml(v)}">${escapeHtml(v)}</option>`));
}

function linksFor(id) {
  return state.links.filter((d) => String(d.epb_exporter_id) === String(id));
}

/* Registrations arrive at HS4 and occasionally at HS8. hs4 is the normalised key, so it
   is what the table shows; the code exactly as EPB published it stays in the tooltip. */
function hsCodesFor(id) {
  const seen = new Map();
  linksFor(id).forEach((x) => {
    const hs4 = String(x.hs4 ?? '').padStart(4, '0');
    if (!hs4 || hs4 === '0000') return;
    if (!seen.has(hs4)) seen.set(hs4, new Set());
    seen.get(hs4).add(String(x.observed_hs_code ?? hs4));
  });
  return [...seen.entries()]
    .sort((a, b) => a[0].localeCompare(b[0]))
    .map(([hs4, raw]) => ({ hs4, raw: [...raw].join(', ') }));
}

function matches(f) {
  const q = state.search.toLowerCase().trim();
  const codes = linksFor(f.epb_exporter_id);
  const hay = [
    f.company_name, f.sector_tags, f.sector_group, f.district, f.thana,
    ...codes.map((x) => x.observed_hs_code),
    ...codes.map((x) => x.hs4)
  ].join(' ').toLowerCase();

  // Exact group membership, not a substring test: "Bicycles & parts" should not also be
  // matched by a firm tagged only with a different group that happens to share a word.
  const sectorMatch = !state.sector || sectorGroupsOf(f).includes(state.sector);
  const districtMatch = !state.district || f.district === state.district;
  return (!q || hay.includes(q)) && districtMatch && sectorMatch;
}

function gradeCell(f) {
  const grade = f.confidence_grade;
  if (grade === undefined || grade === null || String(grade).trim() === '') {
    return `<span class="grade unknown">${EM_DASH}</span>`;
  }
  return `<span class="grade">${escapeHtml(grade)}</span>`;
}

function render() {
  const rows = state.firms
    .filter(matches)
    .sort((a, b) => String(a.company_name).localeCompare(String(b.company_name)));

  const linkCount = rows.reduce((n, f) => n + linksFor(f.epb_exporter_id).length, 0);
  $('#resultCount').textContent = fill(TEXT.js_count, { firms: num(rows.length), links: num(linkCount) });

  if (!rows.length) {
    $('#firmTable').innerHTML = `<tr><td colspan="5">${escapeHtml(TEXT.js_none)}</td></tr>`;
    return;
  }

  $('#firmTable').innerHTML = rows.map((f) => {
    const codes = hsCodesFor(f.epb_exporter_id);
    const shown = codes.slice(0, 9)
      .map((c) => `<span class="hs-pill" title="${escapeHtml(fill(TEXT.js_registration, { raw: c.raw }))}">${escapeHtml(c.hs4)}</span>`)
      .join('');
    const overflow = codes.length > 9 ? ` <span class="hs-pill">+${num(codes.length - 9)}</span>` : '';
    const place = [f.thana, f.district].filter(Boolean).map(escapeHtml).join(', ');
    return `<tr>
      <td class="company-cell"><strong>${escapeHtml(f.company_name)}</strong><small>${place || EM_DASH}</small></td>
      <td>${escapeHtml(f.sector_group || f.sector_tags || EM_DASH)}</td>
      <td>${escapeHtml(f.district || EM_DASH)}</td>
      <td>${shown ? shown + overflow : EM_DASH}</td>
      <td>${gradeCell(f)}</td>
    </tr>`;
  }).join('');
}

$('#search').addEventListener('input', (e) => { state.search = e.target.value; render(); });
$('#district').addEventListener('change', (e) => { state.district = e.target.value; render(); });
$('#sector').addEventListener('change', (e) => { state.sector = e.target.value; render(); });
$('#reset').addEventListener('click', () => {
  state.search = ''; state.district = ''; state.sector = '';
  $('#search').value = ''; $('#district').value = ''; $('#sector').value = '';
  render();
});

loadData();
