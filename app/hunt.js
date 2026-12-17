/* Card Hunt: one list of every card to decide on (site cards + Fanatics Weekly #257 lots), shortlist and compare. */
(function(){
'use strict';
var A = window.APP, $ = A.$, $$ = A.$$, esc = A.esc, money = A.money;
var H = {items:[], byId:{}, ready:false, q:'', limit:40,
  src:'ALL', lane:'ALL', eraF:'ALL', venue:'ALL', typeF:'ALL', gradeF:'ALL', minScore:0, minAlt:0, hideSkipped:false, marks:'all', onlyPhoto:false, sort:'score',
  layout:'list', mode:'infinite', page:0, pct:80, spreadFlag:50,
  fx:{venue:[], band:[], grader:[], era:[], lang:[]}, chips:{w200:1}, fxOpen:{venue:1, band:1, grader:1, era:1, lang:1, marks:1}};
var URLP = new URLSearchParams(location.search);
try { var sv = JSON.parse(localStorage.getItem('ch-hunt') || '{}'); ['sort','pct','spreadFlag','hideSkipped','marks'].forEach(function(k){ if (sv[k] != null) H[k] = sv[k]; }); if (sv.lay2 && sv.layout) H.layout = sv.layout; if (sv.w200off) delete H.chips.w200; if (H.marks !== 'must') H.marks = 'all'; } catch(e) {}
if (URLP.get('layout')) H.layout = URLP.get('layout');
if (URLP.get('mode')) H.mode = URLP.get('mode');
if (/^(ALL|lot257|main|review|tag)$/.test(URLP.get('src') || '')) H.src = URLP.get('src');
function save(){ try { localStorage.setItem('ch-hunt', JSON.stringify({lay2:1, layout:H.layout, sort:H.sort, pct:H.pct, spreadFlag:H.spreadFlag, marks:H.marks, w200off:!H.chips.w200})); } catch(e) {} }

/* keep / skip: a per-phone list of ids, nothing else */
var KS = {};
try { KS = JSON.parse(localStorage.getItem('ch-keep') || '{}'); } catch(e) {}
function setKS(id, v){ if (KS[id] === v) delete KS[id]; else KS[id] = v; try { localStorage.setItem('ch-keep', JSON.stringify(KS)); } catch(e) {} }

function band(s){ if (s == null) return ''; return s >= 950 ? 'TAG 10 band' : s >= 900 ? 'TAG 9 band' : s >= 850 ? 'TAG 8.5 band' : s >= 800 ? 'TAG 8 band' : s >= 750 ? 'TAG 7.5 band' : s >= 700 ? 'TAG 7 band' : 'below TAG 7'; }
function gk(l){ return !l ? null : l.g ? 'g16' : l.ng ? 'ng' : 'harsh'; }
function sc(s){ return s == null ? '' : (s % 1 ? s.toFixed(1) : String(s)); }
function fmtDate(iso){ if (!iso) return ''; var d = new Date(iso + 'T12:00:00Z'); return d.toLocaleDateString('en-GB', {day:'numeric', month:'short', year:'numeric'}); }
function eraOf(title){ var m = /^(\d{4})/.exec(title || ''); if (!m) return ''; var y = +m[1]; return (y <= 2009 ? 'Vintage' : 'Modern') + ' · ' + y; }

/* ---------- build the list ---------- */
function build(D, lots, G){
  var items = [], byLot = {};
  (lots || []).forEach(function(l){ byLot[l.lot] = l; });
  var used = {};
  function fromSite(c, section){
    var lotNo = (/lot ([0-9A-Z]+)/.exec(c.lot || '') || [])[1];
    var l = lotNo ? byLot[lotNo] : null;
    if (l) used[lotNo] = 1;
    var alt = l ? l.alt : (/last sold \$([\d,]+)/i.exec(c.priceSub) ? +(/last sold \$([\d,]+)/i.exec(c.priceSub)[1].replace(/,/g, '')) : null);
    var altLine = c.priceSub || '';
    var o = {id:c.id, kind:'site', section:section, title:c.title, site:c.site, type:c.type, era:c.eraLabel || eraOf(c.title), grade:c.grade, lane:c.lane || '', seen:c.seen || null, eraK:c.era || '',
      score:l ? (l.g ? l.g.score : l.ng ? null : l.harsh) : (c.score || null), reads:l && !l.g && !l.ng ? l.reads : [], blind:l && !l.g && !l.ng ? l.blind : null, scoreKind:l ? gk(l) : 'tag', g:l ? l.g || null : null, ng:l ? l.ng || null : null, harsh:l ? l.harsh : null,
      alt:alt, altLine:altLine, altDate:l ? l.sale_date : null, nSales:l ? l.n_sales : null, altNote:l ? l.alt_note : '',
      bid:c.price || (l ? l.bid : null), bids:l ? l.bids : (/(\d+) bids?/.exec(c.priceHead) || [])[1], priceHead:c.priceHead,
      close:c.close, closeText:c.closeText, imgs:c.imgs, link:c.link, hist:c.hist, page:c.page,
      subs:l && l.g ? l.g.subs : c.subs, expected:c.expected, cmeas:l && l.g ? l.g.cmeas : c.cmeas, slab:c.slab, rvhead:c.rvhead, review:c.review, note:c.note, lookalike:c.lookalike, spots:c.spots || null,
      lot:lotNo || '', photoW:l ? l.photo_w : null, photoH:l ? l.photo_h : null, q:(c.q + ' ' + (lotNo || '')).toLowerCase()};
    var sg = !l && H.sg ? H.sg[c.id] : null;
    if (sg) { o.score = sg.score; o.scoreKind = 'g16'; o.g = sg; o.subs = sg.subs; o.cmeas = sg.cmeas; o.reads = []; o.blind = null; o.expected = ''; }
    return o;
  }
  D.cards.forEach(function(c){ items.push(fromSite(c, 'main')); });
  D.review.forEach(function(c){ items.push(fromSite(c, 'review')); });
  (lots || []).forEach(function(l){
    if (used[l.lot]) return;
    items.push({id:'lot-' + l.lot, kind:'lot', section:'lot257', title:l.card + ' PSA 8', site:'Fanatics', type:'auction', era:eraOf(l.card), grade:'PSA 8', lane:'', seen:null,
      score:l.g ? l.g.score : l.ng ? null : l.harsh, reads:l.g || l.ng ? [] : l.reads, blind:l.g || l.ng ? null : l.blind, scoreKind:gk(l), g:l.g || null, ng:l.ng || null, harsh:l.harsh, subs:l.g ? l.g.subs : null, cmeas:l.g ? l.g.cmeas : null, alt:l.alt, altDate:l.sale_date, nSales:l.n_sales, altNote:l.alt_note,
      bid:l.bid, bids:l.bids, close:new Date(H.closes), closeText:'Mon 21 Dec from 10:00 Bangkok time · lots close one by one', imgs:[],
      link:l.url ? {href:l.url, text:'Open on Fanatics'} : null, lot:l.lot, photoW:l.photo_w, photoH:l.photo_h, q:(l.card + ' ' + l.lot + ' fanatics psa 8').toLowerCase()});
  });
  ((G && G.lots) || []).forEach(function(g){
    items.push({id:g.id, kind:'tag', section:'tag', title:g.title, site:g.site, type:'auction', era:eraOf(g.title.replace(/^TAG ?[\d.]+ ?-? ?/i, '')), grade:'TAG ' + g.grade, tagGrade:+g.grade, lane:'', seen:G.asof ? new Date(G.asof) : null,
      score:null, reads:[], blind:null, scoreKind:'tag', alt:g.psa8, altBasis:'PSA 8', comps:g.comps || [], nSales:g.n, thin:g.n < 3, tagDoubt:g.doubt,
      bid:g.bid, bids:g.bids, bidAsOf:G.asof, close:new Date(g.end), imgs:[{src:g.thumb, full:g.image, alt:g.title}],
      link:{href:g.url, text:'Open on ' + g.site}, lot:'', q:(g.title + ' ' + g.q + ' tag gempire').toLowerCase()});
  });
  items.forEach(function(it){
    if (!it.eraK) it.eraK = /^vintage/i.test(it.era || '') ? 'vintage' : /^modern/i.test(it.era || '') ? 'modern' : '';
    it.eraK = String(it.eraK).toLowerCase(); it.typeK = /buy/i.test(it.type || '') ? 'buynow' : 'auction';
    if (it.kind !== 'tag' && it.scoreKind !== 'g16' && it.scoreKind !== 'ng') {
      it.oldKind = it.scoreKind; it.oldScore = it.score; it.score = null; it.scoreKind = 'ng'; it.reads = []; it.blind = null; it.expected = ''; it.pending = true;
      it.ngWhy = H.sng && H.sng[it.id] || '';
      it.ng = it.ngWhy ? 'Checked 17 Dec, not graded: ' + it.ngWhy : 'Waiting for the regrade with the 16 Dec 16-spot method. The earlier ' + (it.oldKind === 'harsh' ? 'photo read' : 'TAG-style photo score') + ' is not shown, because it used an older method.';
    }
    it.method = it.kind === 'tag' ? 'TAG slab grade · graded by TAG, not by us' : it.scoreKind === 'g16' ? 'Graded ' + (it.g && it.g.date || '16 Dec') + ' · 16-spot method' + (it.g && it.g.mode === 'wear' ? ' (wear only, no border)' : '') : 'Not graded yet';
    it.spread = it.reads && it.reads.length ? Math.max.apply(null, it.reads) - Math.min.apply(null, it.reads) : null;
    it.maxBid = it.alt ? it.alt * H.pct / 100 : null;
    it.doubt = !!it.tagDoubt || /^(variant doubt|not found)/.test(it.altNote || '') || /unconfirmed|doubtful/i.test(it.altLine || '');
    it.blindLower = !!(it.blind && it.blind.harsh != null && it.score != null && it.blind.harsh < it.score);
    it.small = !it.imgs.length ? false : (it.kind !== 'site' || !!it.lot);
    byId(it);
  });
  return items;
}
function byId(it){ H.byId[it.id] = it; }
function recalc(){ H.items.forEach(function(it){ it.maxBid = it.alt ? it.alt * H.pct / 100 : null; }); }

/* ---------- filter + sort ---------- */
var SORTS = [['score','Score, highest first'],['close','Ending soonest'],['value','Best value (Alt sold minus bid)'],['bidlo','Price, low to high'],['bidhi','Price, high to low'],['room','Most room under max bid'],['alt','Alt last sold, high first'],['newest','Newest found']];
var FX = {
  venue:{lab:'Venue', val:function(it){ return it.site || 'Other'; }},
  band:{lab:'TAG band', val:function(it){ var s = it.kind === 'tag' ? (it.tagGrade != null ? it.tagGrade * 100 : null) : bsc(it); if (s == null) return 'ng'; return s >= 950 ? '10' : s >= 900 ? '9' : s >= 850 ? '8.5' : s >= 800 ? '8' : 'lt8'; },
    order:['10','9','8.5','8','lt8','ng'], name:function(v){ return v === 'ng' ? 'Not graded yet' : v === 'lt8' ? 'Below TAG 8' : 'TAG ' + v; }},
  grader:{lab:'Grader', val:function(it){ var m = /^(PSA|CGC|TAG|BGS)/i.exec(it.grade || '') || /\b(PSA|CGC|TAG|BGS)\b/i.exec(it.title || ''); return m ? m[1].toUpperCase() : 'Other'; }, order:['PSA','CGC','TAG','BGS','Other']},
  era:{lab:'Era', val:function(it){ return it.eraK || 'unknown'; }, order:['vintage','modern','unknown'], name:function(v){ return v === 'unknown' ? 'Not known' : v.charAt(0).toUpperCase() + v.slice(1); }},
  lang:{lab:'Language', val:function(it){ return /japanese|\bjpn?\b/i.test(it.title || '') ? 'Japanese' : 'English'; }, order:['English','Japanese']}
};
var FXK = ['venue','band','grader','era','lang'];
function worth200(it){ return !(it.alt > 0 && it.alt < 200); }
var CHIPS = [['w200','Worth $200+ (Alt last sold)',worth200],
  ['t9','TAG 9+',function(it){ var b = FX.band.val(it); return b === '9' || b === '10'; }],
  ['soon','Ends within 24h',function(it){ var l = it.close ? +it.close - Date.now() : -1; return l > 0 && l < 864e5; }],
  ['jp','Japanese',function(it){ return FX.lang.val(it) === 'Japanese'; }],
  ['photo','Has photo',function(it){ return !!it.imgs.length; }],
  ['under','Bid under max',function(it){ return it.maxBid != null && it.bid != null && it.bid <= it.maxBid; }]];
function match(it){ return matchX(it, null); }
function matchX(it, skip){
  if (!inSrc(it, H.src)) return false;
  for (var gi = 0; gi < FXK.length; gi++) { var gk = FXK[gi]; if (gk !== skip && H.fx[gk].length && H.fx[gk].indexOf(FX[gk].val(it)) < 0) return false; }
  for (var ci = 0; ci < CHIPS.length; ci++) if (CHIPS[ci][0] !== skip && H.chips[CHIPS[ci][0]] && !CHIPS[ci][2](it)) return false;
  if (H.lane !== 'ALL' && (' ' + (it.lane || '') + ' ').indexOf(' ' + H.lane + ' ') < 0) return false;
  if (H.eraF !== 'ALL' && it.eraK !== H.eraF) return false;
  if (H.venue !== 'ALL' && it.site !== H.venue) return false;
  if (H.typeF !== 'ALL' && it.typeK !== H.typeF) return false;
  if (H.gradeF !== 'ALL' && it.grade !== H.gradeF) return false;
  if (H.minScore && !(it.score >= H.minScore)) return false;
  if (H.minAlt && !(it.alt >= H.minAlt)) return false;
  var mk = KS[it.id];
  if (skip !== 'marks' && H.marks === 'must' && mk !== 'keep') return false;
  if (H.onlyPhoto && !it.imgs.length) return false;
  if (H.q) { var ws = H.q.toLowerCase().split(/\s+/).filter(Boolean); for (var i = 0; i < ws.length; i++) if (it.q.indexOf(ws[i]) < 0) return false; }
  return true;
}
function inSrc(it, s){ return s === 'ALL' ? it.section !== 'tag' : s === 'lot257' ? !!it.lot : it.section === s; }
function gap(it){ return it.alt && it.bid != null ? it.alt - it.bid : -1e12; }
function room(it){ return it.maxBid != null && it.bid != null ? it.maxBid - it.bid : -1e12; }
function scoreVal(it){ return it.score != null ? it.score : it.tagGrade ? it.tagGrade * 100 : -1; }
function sorted(a){
  var big = 1e15, f = {
    score:function(x, y){ return scoreVal(y) - scoreVal(x); },
    room:function(x, y){ return room(y) - room(x); },
    close:function(x, y){ return (x.close ? +x.close : big) - (y.close ? +y.close : big) || ((y.score || 0) - (x.score || 0)); },
    alt:function(x, y){ return (y.alt || -1) - (x.alt || -1); },
    bidlo:function(x, y){ return (x.bid == null ? big : x.bid) - (y.bid == null ? big : y.bid); },
    bidhi:function(x, y){ return (y.bid == null ? -1 : y.bid) - (x.bid == null ? -1 : x.bid); },
    value:function(x, y){ return gap(y) - gap(x); },
    newest:function(x, y){ return (y.seen ? +y.seen : 0) - (x.seen ? +x.seen : 0); }
  }[H.sort];
  return a.slice().sort(f);
}

/* ---------- card face ---------- */
function flags(it){
  var f = [];
  if (it.kind === 'tag') {
    if (!it.alt) f.push(['No PSA 8 sale on Alt', 'r']); else { if (it.alt < 200) f.push(['Under $200 floor', 'w']); if (it.thin) f.push(['Thin: ' + it.nSales + ' sale' + (it.nSales === 1 ? '' : 's'), 'w']); if (it.doubt) f.push(['Alt match in doubt', 'w']); }
    return f;
  }
  
  if (it.blindLower) f.push(['Blind check lower', 'r']);
  if (it.spread != null && it.spread >= H.spreadFlag) f.push(['Reads ' + Math.round(it.spread) + ' apart', 'w']);
  if (!it.alt) f.push(['No Alt sale', 'r']);
  else if (it.doubt) f.push(['Alt match in doubt', 'w']);
  if (it.photoW && it.photoW < 1100 && it.imgs.length) f.push(['Small photo', 'w']);
  return f;
}
function photoHtml(it, cls){
  if (it.imgs[0]) return '<img src="' + esc(it.imgs[0].src) + '" alt="" loading="lazy" decoding="async">';
  return '<div class="nophoto"><b>Photo on Fanatics</b><span>Lot ' + esc(it.lot) + '</span></div>';
}
var STAR = '<svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z" stroke-width="2" stroke-linejoin="round"></path></svg>';
var BANDP = '<p>Band rule: a score at most 1.5 points above a band line (950, 900, 850, 800) takes the band below, so 901.3 shows as TAG 8.5.</p>';
function bsc(it){ var s = it.score; if (s == null || it.kind === 'tag') return s; for (var L = 950; L >= 800; L -= 50) if (s >= L && s <= L + 1.5) return L - 0.01; return s; }
function tagBand(s){ return s >= 950 ? '10' : s >= 900 ? '9' : s >= 850 ? '8.5' : s >= 800 ? '8' : null; }
function altQuery(it){
  var t = (it.kind === 'tag' ? it.title.replace(/^TAG ?[\d.]+\s*[-–:]?\s*/i, '') : it.title).replace(/\bNM-MT\b|\bPSA ?\d+(\.\d)?\b|\bpokemon\b/gi, ' ').replace(/[#]/g, ' ').replace(/\s+/g, ' ').trim();
  return 'https://alt.xyz/browse?query=' + encodeURIComponent(t + ' PSA 8') + '&soldListings=true&sortBy=newest_first';
}
function ebtns(it){
  var lk = it.link && it.link.href;
  var graded = it.kind !== 'tag' && it.score != null;
  var hnote = it.kind === 'tag' ? 'Graded by TAG (the slab grade)' : it.score == null ? 'Not graded yet' : '';
  return '<div class="ebtns">' +
    (lk ? '<a class="ebtn" href="' + esc(lk) + '" target="_blank" rel="noopener">Listing Link</a>' : '<span class="ebtn off" aria-disabled="true">Listing Link</span>') +
    '<a class="ebtn" href="' + esc(altQuery(it)) + '" target="_blank" rel="noopener">Alt Sold</a>' +
    '<button type="button" class="ebtn' + (graded ? '' : ' off') + '" data-how="' + esc(it.id) + '">How we graded</button>' +
    (hnote ? '<span class="ebnote">' + esc(hnote) + '</span>' : '') + '</div>';
}
function face(it){
  var l = A.left(it.close), ks = KS[it.id], on = ks === 'keep';
  var gr = it.grade || ((/\b(PSA|TAG|CGC|BGS) ?[\d.]+/i.exec(it.title) || [])[0]) || '';
  var band = it.score != null ? tagBand(bsc(it)) : null;
  var badge = it.kind === 'tag' ? esc(it.grade) : it.score != null ? sc(it.score) + (band ? ' · TAG ' + band : '') : it.scoreKind === 'ng' ? 'Not graded yet' : 'Not scored';
  var name = it.kind === 'tag' ? it.title.replace(/^TAG ?[\d.]+\s*[-–:]?\s*/i, '') : it.title.replace(/\s*\bNM-MT\b/i, '');
  var bidTxt = it.bid != null ? money(it.bid) : 'n/a', altTxt = it.alt ? money(it.alt) : 'none';
  var over = it.maxBid != null && it.bid != null && it.bid > it.maxBid;
  var maxTxt = it.maxBid != null ? '~' + money(it.maxBid) : 'none';
  var ends = endTxt(it.close);
  var fl = flags(it).map(function(x){ return '<span class="tag ' + x[1] + '">' + esc(x[0]) + '</span>'; }).join('');
  var kb = '<button type="button" class="kstar' + (on ? ' on' : '') + '" data-keep="' + esc(it.id) + '" aria-pressed="' + on + '" aria-label="Must bid" title="Must bid">' + STAR + '</button>';
  var lotA = it.link && it.link.href ? '<a href="' + esc(it.link.href) + '" target="_blank" rel="noopener">' + (it.lot ? 'Lot ' + esc(it.lot) : esc(it.site || '') + ' lot') + ' ↗</a>' : '';
  var links = '<span class="mlinks"><a href="' + esc(altQuery(it)) + '" target="_blank" rel="noopener">Alt sold ↗</a>' + lotA + '</span>';
  var asof = it.kind === 'tag' ? '16 Dec' : '14 Dec';
  if (H.layout === 'list') {
    var typ = it.typeK === 'buynow' ? 'Buy it now' : 'Auction';
    return '<article class="erow' + (on ? ' kept' : '') + '" data-open="' + esc(it.id) + '"><div class="eph">' + photoHtml(it) + (gr ? '<span class="mgr">' + esc(gr) + '</span>' : '') + '</div>' +
      '<div class="ebd"><div class="etop"><span class="enm">' + esc(name) + '</span>' + kb + '</div>' +
      '<div class="esub"><span class="mbadge' + (it.score >= 920 || it.tagGrade >= 9 ? ' g' : '') + '">' + badge + '</span>' + (it.score != null || it.kind === 'tag' ? '<span class="emeth">' + esc(it.method) + '</span>' : '') + '<span>' + esc([it.site, typ].filter(Boolean).join(' · ')) + '</span></div>' +
      '<div class="eprice"><b>' + bidTxt + '</b><span>current bid, ' + asof + '</span></div>' +
      '<div class="ealt">' + (it.kind === 'tag' ? 'Alt PSA 8 sold' : 'Alt sold') + ' <b>' + altTxt + '</b>' + (function(){ var s = lastSale(it); return s.txt ? ' <span class="edate' + (s.none ? ' none' : '') + '">' + esc(s.txt) + '</span>' : ''; })() + '</div>' +
      '<span class="msug' + (over ? ' over' : '') + '">Suggested max ' + maxTxt + '</span>' +
      (l ? '<div class="eleft' + (l.c === 'soon' ? ' soon' : '') + '">' + esc(l.t) + (ends ? ' · ' + esc(ends) : '') + '</div>' : '') +
      ebtns(it) + (fl ? '<div class="hfl">' + fl + '</div>' : '') + '</div></article>';
  }
  if (H.layout === 'oldlist') {
    return '<article class="lrow' + (on ? ' kept' : '') + '" data-open="' + esc(it.id) + '"><div class="mth">' + photoHtml(it) + (gr ? '<span class="mgr">' + esc(gr) + '</span>' : '') + '</div>' +
      '<div class="mmid"><span class="mnm">' + esc(name) + '</span>' +
      '<span class="mln"><span class="mbadge' + (it.score >= 920 || it.tagGrade >= 9 ? ' g' : '') + '">' + badge + '</span>' + (it.score != null || it.kind === 'tag' ? '<span class="emeth">' + esc(it.method) + '</span>' : '') + '<span class="msub">' + (l ? esc(l.t) : '') + (it.site ? ' · ' + esc(it.site) : '') + '</span></span>' +
      '<span class="malt">' + (it.kind === 'tag' ? 'Alt PSA 8 sold' : 'Alt sold') + ' <b>' + altTxt + '</b> · <span class="mmax' + (over ? ' loss' : '') + '">Max <b>' + maxTxt + '</b></span></span>' +
      (fl ? '<span class="hfl">' + fl + '</span>' : '') + links + '</div>' +
      '<div class="mright"><span class="mcap">CURRENT BID</span><b class="mbid">' + bidTxt + '</b><span class="masof">' + asof + '</span>' + kb + '</div></article>';
  }
  return '<article class="mc' + (on ? ' kept' : '') + '" data-open="' + esc(it.id) + '"><div class="mph">' + photoHtml(it) +
    (gr ? '<span class="mgr">' + esc(gr) + '</span>' : '') + kb + (l ? '<span class="mleft ' + l.c + '">' + esc(l.t) + '</span>' : '') + '</div>' +
    '<div class="mnm">' + esc(name) + '</div>' +
    '<div class="mln"><span class="mbadge' + (it.score >= 920 || it.tagGrade >= 9 ? ' g' : '') + '">' + badge + '</span><span class="msub">' + [it.site, ends].filter(Boolean).map(esc).join(' · ') + '</span></div>' + (it.score != null || it.kind === 'tag' ? '<div class="emeth">' + esc(it.method) + '</div>' : '') + '' +
    '<div class="mnums"><div><span class="mcap">CURRENT BID</span><b>' + bidTxt + '</b></div><div class="r"><span class="mcap">' + (it.kind === 'tag' ? 'ALT PSA 8 SOLD' : 'ALT SOLD') + '</span><b>' + altTxt + '</b></div></div>' +
    '<span class="msug' + (over ? ' over' : '') + '">Suggested max ' + maxTxt + '</span>' +
    (fl ? '<div class="hfl">' + fl + '</div>' : '') + links + '</article>';
}
var MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
function lastSale(it){
  if (!it.alt) return {txt:'', none:true};
  if (it.altDate) { var m = /^(\d{4})-(\d\d)-(\d\d)/.exec(it.altDate); if (m) return {txt:'sold ' + (+m[3]) + ' ' + MON[+m[2] - 1] + ' ' + m[1]}; }
  if (it.comps && it.comps.length) { var best = null; it.comps.forEach(function(c){ var t = Date.parse(c.d || ''); if (!isNaN(t) && (best == null || t > best)) best = t; }); if (best != null) { var dd = new Date(best); return {txt:'latest sale ' + dd.getDate() + ' ' + MON[dd.getMonth()] + ' ' + dd.getFullYear()}; } }
  var a = /last sold \$[\d,.]+\s*([^()·]*?)\s*\((\d{1,2} \w{3} \d{4})\)/i.exec(it.altLine || '');
  if (a) { var g = a[1].trim(), own = (it.grade || 'PSA 8').toUpperCase(); return {txt:'sold ' + a[2] + (g && g.toUpperCase() !== own ? ' · that sale was a ' + g : '')}; }
  return {txt:'no sale date on file', none:true};
}
function shortDate(s){ var m = /^(\d{4})-(\d\d)-(\d\d)/.exec(s || ''); return m ? 'sold ' + (+m[3]) + ' ' + ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][+m[2] - 1] : s; }
function endTxt(d){
  if (!d || isNaN(+d)) return '';
  try { return 'ends ' + new Intl.DateTimeFormat('en-GB', {timeZone:'Asia/Bangkok', weekday:'short', hour:'2-digit', minute:'2-digit', hour12:false}).format(d).replace(',', ''); } catch(e) { return ''; }
}

/* ---------- views ---------- */
function sortSel(){ return '<label class="sortsel"><span class="vh">Sort by</span><select id="hsort" aria-label="Sort by">' + SORTS.map(function(s){ return '<option value="' + s[0] + '"' + (H.sort === s[0] ? ' selected' : '') + '>' + esc(s[1]) + '</option>'; }).join('') + '</select></label>'; }
function controls(arr, all){
  var cnt = function(s){ return H.items.filter(function(it){ return inSrc(it, s); }).length; };
  var srcs = [['ALL','All PSA'],['lot257','Weekly #257'],['main','Main list'],['review','In review'],['tag','Gempire TAG']];
  if (!cnt('tag')) { srcs = srcs.filter(function(s){ return s[0] !== 'tag'; }); srcs[0] = ['ALL','All']; }
  var h = '<div class="hbar">' + srcs.map(function(s){ return '<button class="pill" type="button" data-hsrc="' + s[0] + '" aria-pressed="' + (H.src === s[0]) + '">' + s[1] + '<span class="c">' + cnt(s[0]) + '</span></button>'; }).join('') + '</div>';
  var base = H.items.filter(function(it){ return matchX(it, '__none__'); });
  h += '<div class="hchips" role="group" aria-label="Quick picks">' + CHIPS.map(function(c){ var n = H.items.filter(function(it){ return matchX(it, c[0]) && c[2](it); }).length; return '<button class="chip" type="button" data-chip="' + c[0] + '" aria-pressed="' + !!H.chips[c[0]] + '">' + c[1] + '<span class="c">' + n + '</span></button>'; }).join('') + '</div>';
  h += '<div class="sumline erl"><span class="sumtx"><b class="rn">' + arr.length + '</b> result' + (arr.length === 1 ? '' : 's') + (function(){ if (!H.chips.w200) return ''; var n = H.items.filter(function(it){ return matchX(it, 'w200') && !worth200(it); }).length; return n ? ' <span class="hid200">· ' + n + ' under $200 hidden</span>' : ''; })() + (activeCount() ? ' <button type="button" class="lnk" id="hclr2">Clear all filters</button>' : '') + '</span><span class="sright"><span class="sortlab">Sort:</span>' + sortSel() + '<span class="lay" role="group" aria-label="Layout">' +
    [['list','List'],['2','2 col'],['3','3 col']].map(function(o){ return '<button type="button" data-lay="' + o[0] + '" aria-pressed="' + (H.layout === o[0]) + '">' + o[1] + '</button>'; }).join('') + '</span></span></div>';
  return h;
}
function renderHunt(){
  if (!H.ready) { $('#main').innerHTML = '<div class="grid"><div class="skel"></div><div class="skel"></div></div>'; return; }
  var all = H.items.filter(function(it){ return inSrc(it, H.src); }).length, arr = sorted(H.items.filter(match));
  var kept = H.items.filter(function(it){ return KS[it.id] === 'keep'; }).length;
  var h = '';
  if (A.S.offline) h += '<div class="offline">You are offline. These are the cards from the last time the app loaded.</div>';
  h += '<div class="hwrap"><aside class="hside" aria-label="Filters"><div class="hsidehd">Filters</div>' + fxPanel() + '</aside><div class="hcol">';
  h += controls(arr, all);
  var shown, pager = '';
  if (H.mode === 'paging') {
    var per = 40, pages = Math.max(1, Math.ceil(arr.length / per)); H.page = Math.min(H.page, pages - 1);
    shown = arr.slice(H.page * per, H.page * per + per);
    pager = '<div class="pager"><button type="button" data-pg="-1"' + (H.page ? '' : ' disabled') + '>‹ Prev</button><span>Page ' + (H.page + 1) + ' of ' + pages + '</span><button type="button" data-pg="1"' + (H.page < pages - 1 ? '' : ' disabled') + '>Next ›</button></div>';
  } else if (H.mode === 'all') shown = arr;
  else shown = arr.slice(0, H.limit);
  h += arr.length ? '<div class="hgrid l' + H.layout + (H.layout === 'list' ? ' elist' : '') + '">' + shown.map(face).join('') + '</div>' : '<div class="empty">No cards match. <button class="pill" type="button" id="hclr">Clear filters</button></div>';
  if (H.mode === 'infinite' && arr.length > H.limit) h += '<div id="hsent" class="more" style="text-align:center;line-height:44px">Loading more…</div>';
  h += pager + '</div></div>';
  var sy = $('.hside') ? $('.hside').scrollTop : 0;
  $('#main').innerHTML = h;
  if ($('.hside')) $('.hside').scrollTop = sy;
  $('#fbtn').classList.add('hunt-side');
  $('#fcount').textContent = activeCount() ? 'Filters · ' + activeCount() : 'Filters';
  var s = $('#hsent');
  if (s && 'IntersectionObserver' in window) { var io = new IntersectionObserver(function(en){ if (en[0].isIntersecting) { io.disconnect(); H.limit += 40; var y = scrollY; renderHunt(); scrollTo(0, y); } }, {rootMargin:'800px'}); io.observe(s); }
  $('#b-hunt').textContent = all; $('#b-short').textContent = kept || '';
}
function activeCount(){ return FXK.reduce(function(n, k){ return n + H.fx[k].length; }, 0) + Object.keys(H.chips).filter(function(k){ return H.chips[k] && k !== 'w200'; }).length + (H.minScore ? 1 : 0) + (H.minAlt ? 1 : 0) + (H.onlyPhoto ? 1 : 0) + (H.marks === 'must' ? 1 : 0) + ['lane','eraF','venue','typeF','gradeF'].filter(function(k){ return H[k] !== 'ALL'; }).length; }
function renderShort(){
  $('#fbtn').classList.remove('hunt-side');
  var kept = H.items.filter(function(it){ return KS[it.id] === 'keep'; });
  var h = '<p class="asof">Your Must bid list stays saved on this phone. Bids as of 14 Dec; max bid = ' + H.pct + '% of Alt last sold.</p>';
  if (!kept.length) { $('#main').innerHTML = h + '<div class="empty">No Must bid cards yet. Tap ☆ on a card in Hunt.</div>'; return; }
  var tot = kept.reduce(function(s, it){ return s + (it.bid || 0); }, 0), totMax = kept.reduce(function(s, it){ return s + (it.maxBid || 0); }, 0);
  h += '<div class="mt"><div class="tile"><span class="l">Must bid</span><span class="n">' + kept.length + '</span><span class="x">Saved on this phone</span></div><div class="tile"><span class="l">Bids now / max total</span><span class="n">' + money(tot) + '</span><span class="x">Max bids add up to ' + money(totMax) + '</span></div></div>';
  h += '<div class="sumline"><span class="sumtx">' + kept.length + (kept.length === 1 ? ' card · ' : ' cards · ') + sortSel() + '</span></div>';
  h += '<div class="cmpwrap"><table class="cmp"><thead><tr><th>Card</th><th>Score</th><th>Spread</th><th>Bid</th><th>Max</th><th>Alt last</th><th>Closes</th><th></th></tr></thead><tbody>' + sorted(kept).map(function(it){
    var l = A.left(it.close);
    return '<tr data-open="' + esc(it.id) + '"><td class="c1"><div class="cimg">' + photoHtml(it) + '</div><span>' + esc(it.title) + '</span></td><td data-l="Score"><b>' + (it.score != null ? sc(it.score) : 'n/s') + '</b></td><td data-l="Spread">' + (it.spread != null ? Math.round(it.spread) : 'n/a') + '</td><td data-l="Bid">' + (it.bid != null ? money(it.bid) : 'n/a') + '</td><td data-l="Max bid" class="' + (it.maxBid != null && it.bid > it.maxBid ? 'loss' : 'gain') + '">' + (it.maxBid != null ? money(it.maxBid) : 'none') + '</td><td data-l="Alt last">' + (it.alt ? money(it.alt) : 'none') + '</td><td data-l="Closes">' + (l ? esc(l.t) : '') + '</td><td class="x"><button type="button" class="sbtn" data-keep="' + esc(it.id) + '" aria-label="Remove">✕</button></td></tr>';
  }).join('') + '</tbody></table></div>';
  $('#main').innerHTML = h;
}

function hasSpots(it){ return !!(it.spots && (it.spots.tiles.length || it.spots.clean || it.spots.grid.length)); }
function spotsHtml(it){
  if (!hasSpots(it)) {
    if (it.kind === 'lot' && it.scoreKind === 'g16') return '<p class="s16none">Spot-by-spot photos are not saved for this lot. The grade above comes from the 16-spot check.</p>';
    return '<p class="s16none">Not graded with the 16-spot check yet</p>';
  }
  var s = it.spots, n = s.tiles.length;
  var h = '<section class="s16" id="s16"><h3>' + (it.pending ? 'Earlier 16-spot photos' : '16-spot check') + '</h3>' + (it.pending ? '<p class="s16sub"><b>From the earlier check, not used for a score.</b> The card gets a score again after the 16 Dec regrade.</p>' : '') + '<p class="s16sub">' + (s.done != null ? s.done + ' of 16 corners and edges have a final check' : 'All 16 corners and edges') + ' \u00b7 ' + (n ? (function(){ var c = {}; s.tiles.forEach(function(t){ var k = (t.verdict || 'flagged').toLowerCase(); c[k] = (c[k] || 0) + 1; }); return Object.keys(c).map(function(k){ return c[k] + ' ' + k; }).join(' \u00b7 '); })() : 'all clean') + (n ? ' \u00b7 tap a photo for the full crop' : '') + '</p>';
  if (s.clean) h += '<p class="s16clean"><b>Clean:</b> ' + esc(s.clean) + '</p>';
  if (n) h += '<div class="s16t">' + s.tiles.map(function(t){
    var v = (t.verdict || '').toLowerCase(), vc = /minor/.test(v) ? 'minor' : /not|pend/.test(v) ? 'nc' : '';
    var body = (t.thumb ? '<img loading="lazy" src="' + esc(t.thumb) + '" alt="' + esc(t.spot) + ' crop">' : '') + '<div class="s16c"><b>' + esc(t.spot) + '</b><span class="s16v ' + vc + '">' + esc(t.verdict) + '</span><br>' + esc(t.why) + '</div>';
    return t.full ? '<a href="' + esc(t.full) + '" target="_blank" rel="noopener">' + body + '</a>' : '<div>' + body + '</div>';
  }).join('') + '</div>';
  if (s.grid.length) h += '<div class="s16g"><h4>All 16 corners and edges</h4>' + s.grid.map(function(g){
    return '<h4>' + esc(g.name) + '</h4><div class="gr">' + g.figs.map(function(f){ return '<figure class="' + esc(f.cls) + '">' + (f.src ? '<a href="' + esc(f.src) + '" target="_blank" rel="noopener"><img loading="lazy" src="' + esc(f.src) + '" alt="' + esc(f.cap) + '"></a>' : '<div class="nb">clean</div>') + '<figcaption>' + esc(f.cap.replace(/\s*\(no crop shown\)/, '')) + '</figcaption></figure>'; }).join('') + '</div>';
  }).join('') + '</div>';
  return h + '</section>';
}
document.addEventListener('click', function(e){ var t = e.target.closest && e.target.closest('[data-tall]'); if (t) { var on = t.dataset.tall === '1'; document.querySelectorAll('#dsheet details.tsec').forEach(function(d){ d.open = on; }); return; } });
document.addEventListener('click', function(e){ var b = e.target.closest && e.target.closest('[data-s16]'); if (!b) return; var s = document.querySelector('#dsheet details.how'); if (s) { s.open = true; s.scrollIntoView({block:'start', behavior:'smooth'}); } });
/* grading images from Card Hunt: centering with measuring lines, one crop per corner and edge with charged marks circled */
(function(){ var st = document.createElement('style'); st.textContent = '.gtopn{margin:6px 2px 0;font-size:12.5px;line-height:1.35;opacity:.75}'; document.head.appendChild(st); })();
function applyGimg(M){
  var cards = (M && M.cards) || {}; if (!Object.keys(cards).length) return;
  var up = function(u){ return u && !/^(https?:|data:|\/|\.\.\/)/.test(u) ? '../' + u : u; };
  H.items.forEach(function(it){
    var g = cards[it.id] || (it.lot ? cards[it.lot] || cards['lot-' + it.lot] : null); if (!g) return;
    var sp = {}; Object.keys(g.spots || {}).forEach(function(k){ var s = g.spots[k] || {}; sp[k] = {st:s.verdict || '', src:up(s.src), full:up(s.full || s.src), why:s.why || '', charged:!!s.charged, pts:s.pts}; });
    it.gimg = {cf:up(g.centering_front), cb:up(g.centering_back), flr:g.front_lr, ftb:g.front_tb, blr:g.back_lr, btb:g.back_tb, cpf:g.cpf, cpb:g.cpb, note:g.note || '', sf:up(g.surface_front), sb:up(g.surface_back), chg:g.charges || [], gscore:g.score, mode:g.mode, fwl:g.fwl, bwst:g.bwst, spots:sp};
    if (!it.imgs.length && g.top_front) { it.imgs = [{src:up(g.top_front), full:up(g.top_front), alt:it.title + ' front'}].concat(g.top_back ? [{src:up(g.top_back), full:up(g.top_back), alt:it.title + ' back'}] : []); it.gtop = true; }
  });
}
function spotMap(it){
  if (it.gimg && Object.keys(it.gimg.spots).length) return it.gimg.spots;
  var m = {}, s = it.spots; if (!s) return m;
  var key = function(side, pos){ return (/^b/i.test(side) ? 'B' : 'F') + '-' + pos; };
  (s.clean || '').split(/,\s*/).forEach(function(k){ k = k.trim(); if (/^[FB]-[TBLR]{1,2}$/.test(k)) m[k] = {st:'clean'}; });
  (s.grid || []).forEach(function(g){ g.figs.forEach(function(f){
    var r = /^(Front|Back) ([TBLR]{1,2})\s*·\s*(.*)$/.exec(f.cap || ''); if (!r) return;
    m[key(r[1], r[2])] = {st:r[3].replace(/\s*\(no crop shown\)/, ''), src:f.src, full:f.src};
  }); });
  (s.tiles || []).forEach(function(t){ if (/^[FB]-[TBLR]{1,2}$/.test(t.spot)) m[t.spot] = {st:t.verdict, src:t.thumb, full:t.full, why:t.why}; });
  return m;
}
function subsHtml(it){
  var S = {}, graded = it.scoreKind === 'g16';
  if (graded && it.subs) it.subs.split(' | ').forEach(function(p){ var r = /^(\S+) (.*)$/.exec(p); if (r) S[r[1]] = r[2]; });
  var sm = spotMap(it), hasM = Object.keys(sm).length > 0, earlier = !graded && hasM && !it.gimg;
  var num = function(t){ var r = /^([\d.]+)/.exec(t || ''); return r ? +r[1] : null; };
  var cf = /front ([\d.]+)/.exec(S.CNTR || ''), cb = /back ([\d.]+)/.exec(S.CNTR || '');
  var boxes = [['Centering front', cf ? +cf[1] : null, S.CNTR && !cf ? 'n/m' : ''], ['Centering back', cb ? +cb[1] : null, S.CNTR && !cb ? 'n/m' : ''], ['Corners', num(S.CRNR), ''], ['Edges', num(S.EDGE), ''], ['Surface', num(S.SURF), '']];
  var vals = boxes.map(function(x){ return x[1]; }).filter(function(v){ return v != null; }), low = vals.length ? Math.min.apply(null, vals) : null, hi = vals.length ? Math.max.apply(null, vals) : null;
  var cm = it.cmeas || '', f = /Front L\/R ([\d.]+)\/([\d.]+)\s*·\s*T\/B ([\d.]+)\/([\d.]+)/.exec(cm), bk = /Back L\/R ([\d.]+)\/([\d.]+)\s*·\s*T\/B ([\d.]+)\/([\d.]+)/.exec(cm);
  var worst = function(m){ return m ? Math.max(+m[1], +m[2], +m[3], +m[4]) : null; };
  var img = function(k){ return it.imgs && it.imgs[k] ? it.imgs[k] : null; };
  var fold = function(name, val){ return '<details class="tsec"><summary><span class="tn">' + name + '</span><span class="tv' + (graded ? '' : ' ngy') + '">' + esc(val) + '</span><i aria-hidden="true">▸</i></summary><div class="tbody">'; }, unfold = '</div></details>';
  var gv = function(k){ return graded ? (S[k] || 'not on file') : 'Not graded yet'; };
  var gi = it.gimg, fp = function(v){ v = +v || 0; return v ? '\u2212' + (Math.round(Math.abs(v) * 10) / 10) : '0'; };
  var psum = function(pos){ var t = 0, n = 0, w = 0; ['F', 'B'].forEach(function(sd){ pos.forEach(function(q){ var e = sm[sd + '-' + q]; if (e) { n++; t += +e.pts || 0; if (+e.pts) w++; } }); }); return {t:t, n:n, w:w}; };
  var srcLine = function(){ return 'Photos: ' + (it.lot ? 'Fanatics lot ' + esc(it.lot) + ' listing photos' : 'listing photos') + (it.photoW ? ', ' + it.photoW + '\u00d7' + it.photoH + ' px' : '') + '.'; };
  var cs = psum(['TL', 'TR', 'BL', 'BR']), es = psum(['T', 'B', 'L', 'R']), ss = gi ? gi.chg.reduce(function(a, c){ return a + (+c.pts || 0); }, 0) : 0;
  var mism = graded && gi && gi.gscore != null && it.score != null && Math.abs(gi.gscore - it.score) > 0.15;
  var mismP = mism ? '<p class="warn"><b>Scores disagree.</b> The photo check on this page adds up to <b>' + sc(gi.gscore) + '</b>, but the score shown is <b>' + sc(it.score) + '</b> from the ' + esc((it.g && it.g.date || '16 Dec').split(',')[0]) + ' grade. We are rechecking this card; treat its score as unconfirmed.</p>' : '';
  var h = '<div class="tpl">';
  // header
  h += '<div class="head">' + [0, 1].map(function(k){ var i = img(k); return i ? '<figure class="th"><a href="' + esc(i.full || i.src) + '" target="_blank" rel="noopener"><img loading="lazy" src="' + esc(i.src) + '" alt="' + (k ? 'back' : 'front') + '"></a><figcaption>' + (k ? 'back' : 'front') + '</figcaption></figure>' : ''; }).join('') + '<div class="nums">';
  h += graded ? '<div class="tot"><span class="big">' + sc(it.score) + '</span> / 1000 harsh total &nbsp;<span class="tband">' + esc(it.g && it.g.band || band(bsc(it))) + '</span></div>' : '<div class="tot"><span class="big ngy">Not graded yet</span></div>';
  h += '<div class="sgrid">' + boxes.map(function(x){ var isLow = graded && x[1] != null && x[1] === low && low < hi; return '<div class="sgb' + (isLow ? ' low' : '') + '"><span>' + x[0] + '</span><b>' + (graded ? (x[1] != null ? sc(x[1]) : x[2] || '—') : '—') + '</b></div>'; }).join('') + '</div>';
  if (graded && low != null && low < hi) h += '<div class="mute">Pulled down by: ' + boxes.filter(function(x){ return x[1] === low; }).map(function(x){ return x[0].toLowerCase() + ' (' + sc(low) + ')'; }).join(', ') + ' (shown in red)</div>';
  else if (graded) h += '<div class="mute">No subgrade is lower than the others.</div>';
  else h += '<div class="mute">' + (it.pending ? (it.ngWhy ? 'Not graded (17 Dec): ' + esc(it.ngWhy) : 'Waiting for the regrade with the 16 Dec method.' + (gi ? '' : ' Photos below are from the earlier check and are not scored.')) : 'Not graded: ' + esc(it.ng || '')) + '</div>';
  h += mismP;
  if (!graded && gi && gi.gscore != null) h += '<p class="info"><b>Photo check done 17 Dec: adds up to ' + sc(gi.gscore) + '.</b> Not used as this card\u2019s score yet: the regrade of Main list and In review cards is on hold.</p>';
  if (!img(0)) h += '<div class="mute">' + (it.kind === 'lot' || it.lot ? 'Card photos are on the Fanatics lot page.' : 'No card photos on file.') + '</div>';
  h += '</div></div>';
  // score table
  h += fold('Score', graded ? sc(it.score) + ' · ' + (it.g && it.g.band || band(bsc(it))) : 'Not graded yet');
  if (graded) {
    var fw = worst(f), bw = worst(bk);
    var rows = [['Centering front', f ? 'worst axis ' + sc(fw) + ' (' + sc(+(fw + 1).toFixed(1)) + ' with the +1 safety lean)' : 'not measured (no printed border)', boxes[0][1]],
      ['Centering back', bk ? 'worst axis ' + sc(bw) : 'not measured (no printed border)', boxes[1][1]],
      ['Corners', boxes[2][1] === 10 ? 'no corner wear charged' : 'corner wear charged', boxes[2][1]],
      ['Edges', boxes[3][1] === 10 ? 'no edge wear charged' : 'edge wear charged', boxes[3][1]],
      ['Surface', boxes[4][1] === 10 ? 'no surface marks charged' : 'surface marks charged', boxes[4][1]]];
    if (gi) { var wm0 = function(a, b){ var v = [a, b].join('/').split('/').map(Number).filter(function(x){ return x > 0; }); return v.length ? Math.max.apply(null, v) : null; }, wf = gi.fwl ? Math.round((gi.fwl - 1) * 10) / 10 : wm0(gi.flr, gi.ftb), wb = gi.bwst || wm0(gi.blr, gi.btb);
      rows[0][1] = gi.cf && wf ? 'worst side ' + wf + '% (' + (Math.round((wf + 1) * 10) / 10) + ' with the +1 safety lean)' : 'not measured (no printed border)'; rows[1][1] = gi.cb && wb ? 'worst side ' + wb + '%' : 'not measured (no printed border)';
      rows[2][1] = cs.w ? cs.w + ' of ' + cs.n + ' corners worn' : 'all ' + cs.n + ' corners checked, clean'; rows[3][1] = es.w ? es.w + ' of ' + es.n + ' edges worn' : 'all ' + es.n + ' edges checked, clean'; rows[4][1] = gi.chg.length ? gi.chg.length + ' surface mark' + (gi.chg.length > 1 ? 's' : '') + ' charged' : 'front and back checked, no marks charged'; [gi.cpf, gi.cpb, cs.t, es.t, ss].forEach(function(v, i){ rows[i][3] = v; }); if (!gi.cf && !gi.cb) { rows[0][3] = rows[1][3] = null; } }
    var ptot = gi ? rows.reduce(function(a, r){ return a + (+r[3] || 0); }, 0) : null;
    h += '<table class="tt"><tr><th>Part</th><th>What was found</th><th class="n">Subgrade</th><th class="n">Points</th></tr>' + rows.map(function(r){ return '<tr><td>' + r[0] + '</td><td>' + esc(r[1]) + '</td><td class="n">' + (r[2] != null ? sc(r[2]) : '—') + '</td><td class="n' + (gi ? (r[3] ? ' neg' : '') : ' mute') + '">' + (gi ? (r[3] != null ? fp(r[3]) : '—') : 'not saved') + '</td></tr>'; }).join('') +
      (gi ? '<tr><td>Before caps</td><td>1000 ' + fp(ptot) + '</td><td></td><td class="n">' + sc(Math.round((1000 + ptot) * 10) / 10) + '</td></tr>' : '') +
      '<tr><th>Harsh total</th><th colspan="2" class="mute">cap: 949 max with any ding' + (it.g && it.g.mode === 'wear' ? '; wear-only grades 949 max' : '') + '</th><th class="n">' + sc(it.score) + '</th></tr></table>';
    h += gi ? '<p class="mute">Points come from the photo check in the sections below. Centering points are rounded to 0.1.</p>' + mismP : '<p class="mute">Points per part are not saved for this card, only the subgrades and the total.</p>';
  } else h += '<p class="mute">No score yet. The score table appears after the card is graded with the 16 Dec method.</p>';
  h += unfold;
  // centering
  h += fold('Centering', gv('CNTR'));
  var cap = function(side, m){ return '<b>' + side + '</b> — ' + (m ? 'L/R ' + m[1] + '/' + m[2] + ' · T/B ' + m[3] + '/' + m[4] : 'not measured') + (earlier ? ' (earlier measurement)' : ''); };
  if (gi && (gi.cf || gi.cb)) h += '<div class="cen2">' + [[gi.cf, 'Front', f, gi.flr, gi.ftb, gi.cpf], [gi.cb, 'Back', bk, gi.blr, gi.btb, gi.cpb]].map(function(x){ return '<figure>' + (x[0] ? '<a href="' + esc(x[0]) + '" target="_blank" rel="noopener"><img loading="lazy" src="' + esc(x[0]) + '" alt="' + x[1].toLowerCase() + ' centering with measuring lines"></a>' : '<div class="nobox">no centering image</div>') + '<figcaption><b>' + x[1] + '</b> — ' + (x[3] || x[4] ? 'L/R ' + esc(x[3] || '?') + ' · T/B ' + esc(x[4] || '?') : x[2] ? 'L/R ' + x[2][1] + '/' + x[2][2] + ' · T/B ' + x[2][3] + '/' + x[2][4] : 'not measured') + (x[5] != null ? ' · <b class="pts' + (x[5] ? ' neg' : '') + '">' + fp(x[5]) + ' pts</b>' : '') + '</figcaption></figure>'; }).join('') + '</div><p class="mute">Green = card cut, yellow dashes = inner border line. Rule: front loses 12 points per % over 50/50 on its worst side (plus a 1% safety lean); back loses 4 points per % over 52/48. ' + srcLine() + '</p>';
  else if (gi && gi.note) h += '<p class="mute">' + (/wear-only/i.test(gi.note) ? '<b>Not measured.</b> This card has no printed border to measure from, so it is graded on wear only (corners, edges, surface) and capped at 949.' : '<b>Centering not measured:</b> ' + esc(gi.note)) + '</p>';
  else if (f || bk || img(0)) h += '<div class="cen2">' + [[0, 'Front', f], [1, 'Back', bk]].map(function(x){ var i = img(x[0]); return '<figure>' + (i ? '<img loading="lazy" src="' + esc(i.src) + '" alt="' + x[1].toLowerCase() + ' centering">' : '') + '<figcaption>' + cap(x[1], x[2]) + '</figcaption></figure>'; }).join('') + '</div><p class="mute">Measuring-line images are not ready for this card yet.</p>';
  else h += '<p class="mute">' + esc(cm || 'Not measured.') + '</p>';
  if (!f && !bk && cm && (f || bk || img(0))) h += '<p class="mute">' + esc(cm) + '</p>';
  if (gi && gi.cf && gi.fwl) { var wi = Math.max.apply(null, [gi.flr, gi.ftb].join('/').split('/').map(Number)), ws = Math.round((gi.fwl - 1) * 10) / 10; if (Math.abs(wi - ws) > 0.05) h += '<p class="mute"><b>Note:</b> the front image measures ' + wi + '% on its worst side; the score uses ' + ws + '%.</p>'; }
  if (gi && gi.note && (gi.cf || gi.cb)) h += '<p class="mute"><b>Note:</b> ' + esc(gi.note) + '</p>';
  h += unfold;
  // corners + edges
  var NAME = {T:'top', B:'bottom', L:'left', R:'right', TL:'TL', TR:'TR', BL:'BL', BR:'BR'};
  var spots = function(pos, edge){
    if (!hasM) return '<p class="mute">' + (graded ? 'Checked spot by spot, but no crop of each spot is saved for this card.' : 'Not graded with the 16-spot check yet.') + '</p>';
    var out = '';
    ['F', 'B'].forEach(function(sd){ pos.forEach(function(q){
      var e = sm[sd + '-' + q], st = e ? (gi && /^clean$/i.test(e.st) ? 'checked, clean' : e.st || '') : 'Not graded', cls = /worn|chip/i.test(st) ? 'ding' : /minor|fleck|wear/i.test(st) ? 'wear' : '';
      out += '<figure class="' + (edge ? 'strip' : '') + (e && (e.charged || cls === 'ding' || cls === 'wear') ? ' chg' : '') + '">' + (e && e.src ? '<a href="' + esc(e.full || e.src) + '" target="_blank" rel="noopener"><img loading="lazy" src="' + esc(e.src) + '" alt="' + sd + q + '"></a>' : '<div class="nobox">' + (e ? 'clean, no crop saved' : 'Not graded') + '</div>') +
        '<figcaption><b>' + (sd === 'F' ? 'front' : 'back') + ' ' + NAME[q] + '</b>: <span class="' + cls + '">' + esc(st) + '</span>' + (e && e.why && !(gi && /^clean$/i.test(e.st)) ? ' — ' + esc(e.why) : '') + (e && e.pts != null ? ' · <b class="pts' + (+e.pts ? ' neg' : '') + '">' + fp(e.pts) + ' pts</b>' : '') + '</figcaption></figure>';
    }); });
    var su = psum(pos);
    var base = edge ? 3 : 8, odd = []; ['F', 'B'].forEach(function(sd){ pos.forEach(function(q){ var e = sm[sd + '-' + q]; if (!e || !e.why) return; var r = /^(\d+)× fleck \(/.exec(e.why); if (r && /fleck/.test(e.why) && !/small|large/.test(e.why) && Math.abs(-e.pts / +r[1] - base) > 0.01) odd.push((sd === 'F' ? 'front ' : 'back ') + NAME[q] + ' ' + fp(-e.pts / +r[1]) + ' per fleck'); }); });
    var oddP = gi && odd.length ? '<p class="warn"><b>Points do not follow the rule here.</b> ' + odd.join(', ') + ', but the rule is ' + fp(base) + ' per fleck. This card is being rechecked.</p>' : '';
    return (earlier ? '<p class="mute">From the earlier check, not scored.</p>' : '') + (gi ? '<p class="mute"><b>' + su.n + ' of 8 checked' + (su.n < 8 ? ' (the rest: Not graded)' : '') + ' · points lost: <span class="pts' + (su.t ? ' neg' : '') + '">' + fp(su.t) + '</span></b>. Rule per spot: ' + (edge ? 'fleck −3, small chip −6, large chip −12' : 'fleck −8, small chip −15, large chip −30') + '. Red outline and red circle = points taken. ' + srcLine() + '</p>' : '') + oddP + '<div class="c4' + (edge ? ' e1' : '') + '">' + out + '</div>';
  };
  h += fold('Corners', gv('CRNR')) + spots(['TL', 'TR', 'BL', 'BR'], false) + unfold;
  h += fold('Edges', gv('EDGE')) + spots(['T', 'B', 'L', 'R'], true) + unfold;
  // surface
  h += fold('Surface', gv('SURF'));
  if (gi && (gi.sf || gi.sb)) {
    h += '<div class="cen2">' + [[gi.sf, 'Front', 'front'], [gi.sb, 'Back', 'back']].map(function(x){ var c = gi.chg.filter(function(z){ return z.face === x[2]; }), t = c.reduce(function(a, z){ return a + (+z.pts || 0); }, 0); return '<figure>' + (x[0] ? '<a href="' + esc(x[0]) + '" target="_blank" rel="noopener"><img loading="lazy" src="' + esc(x[0]) + '" alt="' + x[2] + ' surface"></a>' : '<div class="nobox">Not graded</div>') + '<figcaption><b>' + x[1] + ' surface</b> — ' + (x[0] ? (c.length ? c.length + ' mark' + (c.length > 1 ? 's' : '') + ' charged' : 'checked, clean') + ' · <b class="pts' + (t ? ' neg' : '') + '">' + fp(t) + ' pts</b>' : 'Not graded') + '</figcaption></figure>'; }).join('') + '</div>';
    h += gi.chg.length ? '<table class="tt"><tr><th>Face</th><th>What was found</th><th class="n">Points</th></tr>' + gi.chg.map(function(c){ return '<tr><td>' + esc(c.face) + '</td><td>' + esc(c.what) + '</td><td class="n neg">' + fp(c.pts) + '</td></tr>'; }).join('') + '<tr><th colspan="2">Surface total</th><th class="n neg">' + fp(ss) + '</th></tr></table>' : '<p>Front and back checked: no surface marks charged (0 pts).</p>';
    h += '<p class="mute">Rule: −10 per mark, −25 per clear flaw. Red circles = charged marks. ' + srcLine() + '</p>';
  } else if (graded) h += '<p>' + (boxes[4][1] === 10 ? 'No surface marks charged.' : 'Surface marks charged (subgrade ' + esc(S.SURF || '') + ').') + '</p>';
  else h += '<p class="mute">' + (it.pending ? 'Not scored: the earlier check did not score surface.' : 'Not graded yet.') + '</p>';
  if (!gi) h += '<p class="mute">Seen but not charged, confidence and range: not saved for this card.</p>';
  h += unfold;
  return h + '<p class="tall"><button type="button" data-tall="1">Open all</button> <button type="button" data-tall="0">Close all</button></p></div>';
}
/* ---------- detail (Frank's layout) ---------- */
function openItem(id, push){
  var it = H.byId[id]; if (!it) return;
  if (it.kind === 'tag') return openTag(it, push);
  var dl = $('#dsheet'), l = A.left(it.close);
  $('#dtt').textContent = it.title;
  var ph = it.imgs.length ? '<div class="dph">' + it.imgs.slice(0, 2).map(function(i, k){ return '<button type="button" data-zoom="' + k + '" aria-label="Zoom ' + (k ? 'back' : 'front') + '"><img src="' + esc(i.src) + '" alt="' + esc(i.alt) + '"></button>'; }).join('') + '</div>' + (it.gtop ? '<p class="gtopn">Card photos from the Fanatics listing, as used for How we graded. Red marks show what we charged.</p>' : '')
    : '<div class="dph none"><div class="nophoto big"><b>Photos are on the Fanatics lot page</b><span>The site has no copy of this lot’s photos yet.</span>' + (it.link ? '<a href="' + esc(it.link.href) + '" target="_blank" rel="noopener">Open lot ' + esc(it.lot) + ' ↗</a>' : '') + '</div></div>';
  var h = ph;
  if (it.review && it.review.length) h += '<div class="blk rvb"><p><b>' + esc(it.rvhead || 'Review') + '</b></p>' + it.review.map(function(r){ return '<p class="' + r.cls + '">' + (r.cls === 'ok' ? '☑ ' : '☐ ') + '<b>' + esc(r.head.replace(/^[☑☐]\s*/, '')) + '</b> ' + esc(r.rest) + '</p>'; }).join('') + '</div>';
  h += '<div class="d-tags"><span class="tag">' + esc(it.site) + '</span><span class="tag">' + (it.type === 'auction' ? 'Auction' : 'Buy Now') + '</span>' + (it.era ? '<span class="tag">' + esc(it.era) + '</span>' : '') + (it.lot ? '<span class="tag">Lot ' + esc(it.lot) + '</span>' : '') + '<span class="tag">' + (it.section === 'main' ? 'Main list' : it.section === 'review' ? 'In review' : 'Weekly #257') + '</span></div>';
  h += '<h2 class="d-h">' + esc(it.title) + '</h2>';
  h += '<div class="dscore"><span class="k">' + (it.scoreKind === 'harsh' ? 'Harsh score' : it.scoreKind === 'g16' ? 'Our grade' : it.scoreKind === 'ng' ? 'Our grade' : 'TAG score') + '</span> <b>' + (it.score != null ? sc(it.score) + ' · ' + band(bsc(it)) : it.scoreKind === 'ng' ? 'Not graded yet' : 'Not scored') + '</b></div>' + (it.score != null ? '<p class="dmeth">' + esc(it.method) + '</p>' + (it.g && it.g.note ? '<p class="dmeth">' + esc(it.g.note) + '</p>' : '') : '');
  if (it.reads && it.reads.length) h += '<p class="dline">3 reads ' + it.reads.map(sc).join(' / ') + ' · <b>' + Math.round(it.spread) + ' points apart</b>' + (it.blind ? ' · blind check ' + it.blind.reads.map(sc).join(' / ') + ' (lowest ' + sc(it.blind.harsh) + ')' + (it.blindLower ? ' <span class="tag r">Blind check lower</span>' : '') : '') + '</p>';
  var subs = it.scoreKind === 'g16' ? it.subs.split(' | ').map(function(p){ var m = /^(\S+) (.*)$/.exec(p); return '<b>' + esc(m[1]) + '</b> ' + esc(m[2]); }).join(' <span class="sep">|</span> ') : it.scoreKind === 'ng' ? esc(it.ng) : it.subs ? esc(it.subs) : it.blind ? '<b>CNTR</b> front ' + esc(it.blind.cntr_front.split('/')[1]) + ' · back ' + esc(it.blind.cntr_back.split('/')[1]) + ' <span class="sep">|</span> <b>CRNR</b> ' + esc(it.blind.corner.split('/')[1]) + ' worn <span class="sep">|</span> <b>EDGE</b> ' + esc(it.blind.edge.split('/')[1]) + ' worn <span class="sep">|</span> <b>SURF</b> ' + esc(it.blind.surface.split('/')[1]) + ' <span class="sep">|</span> <b>GUESS</b> not scored' : '<b>CNTR</b> not scored <span class="sep">|</span> <b>CRNR</b> not scored <span class="sep">|</span> <b>EDGE</b> not scored <span class="sep">|</span> <b>SURF</b> not scored <span class="sep">|</span> <b>GUESS</b> not scored';
  h += '<p class="dsubs">' + subs + '</p>';
  h += '<details class="how"><summary>How we graded <span>▸</span></summary><div>' + (it.scoreKind === 'g16' ? (it.g.mode === 'wear' ? '<p>Wear-only grade (16 Dec): all 8 corners and 8 edges checked front and back, plus surface, under the full-charge rule (17 Dec): fleck −8, small chip −15, large chip −30 per corner; edges: fleck −3, small chip −6, large chip −12; surface −10 or −25. This card has no printed border, so centering is not measured and the score is capped at 949 (TAG 9 max).</p>' + BANDP : '<p>Full grade (' + esc(it.g.date || '16 Dec') + '): all 8 corners and 8 edges checked front and back, surface checked, and centering measured on both faces, under the locked rule. Score = 1000 − 12 per point of front centering over 50 (front worst axis + 1.0) − 4 per point of back centering over 52 − wear points; capped at 949 if anything is charged. Full charges (17 Dec): corner fleck −8, edge fleck −3 (no longer halved); chips and surface marks as before.</p>' + BANDP) + (it.harsh != null ? '<p>Earlier photo screen (lowest of 3 reads): ' + sc(it.harsh) + '.</p>' : '') : it.scoreKind === 'ng' ? '<p>Not graded: ' + esc(it.ng) + '</p>' + (it.harsh != null ? '<p>Earlier photo screen (lowest of 3 reads): ' + sc(it.harsh) + '.</p>' : '') : it.scoreKind === 'harsh' ? '<p>The harsh score is the <b>lowest of 3 photo reads</b> of the whole card (Frank’s rule: always use the harsher read). It is not the 16-spot corner and edge check.</p>' + (it.blind ? '<p>Blind check (20 lots): 3 more reads without seeing the first score. Centering front ' + esc(it.blind.cntr_front) + ', back ' + esc(it.blind.cntr_back) + ' (first/blind); worn corners ' + esc(it.blind.corner) + '; worn edges ' + esc(it.blind.edge) + '; surface ' + esc(it.blind.surface) + '.</p>' : '') : '<p>TAG-style score from the site’s 16-spot check of all 8 corners and 8 edges, with centering measured (photo estimate, bias subtracted). Surface is not scored.</p>') + subsHtml(it) + '</div></details>';
  h += '<p class="dline"><button type="button" class="s16go" data-s16>See each subgrade' + (hasSpots(it) ? ' with photos' : '') + ' ↓</button></p>';
  if (it.expected) h += '<p class="dline"><b>Expected regrade:</b> ' + esc(it.expected) + '</p>';
  h += '<div class="blk cbox"><b>Centering</b> ' + (it.cmeas ? esc(it.cmeas) : it.blind ? 'Front L/R ' + esc(it.blind.cntr_front.split('/')[1]) + ' (larger side %) · Back L/R ' + esc(it.blind.cntr_back.split('/')[1]) + ' · T/B not measured' : 'Front L/R not measured · T/B not measured · Back L/R not measured · T/B not measured') + '</div>';
  h += '<p class="dline"><b>Slab now:</b> ' + esc(it.slab || it.grade) + '</p>';
  var altl = it.alt ? (it.bid != null ? A.ratio(it.bid / it.alt) + ' last sold ' : 'Last sold ') + money(it.alt) + ' PSA 8' + (it.altDate ? ' (' + fmtDate(it.altDate) + ')' : '') + ' · Alt' : 'No Alt sale on file';
  if (it.kind === 'site' && !it.lot && it.altLine) altl = it.altLine;
  h += '<div class="kv"><div class="tile"><span class="l">Current bid' + (it.kind === 'lot' || it.lot ? ' (14 Dec)' : '') + '</span><span class="n">' + (it.bid != null ? money(it.bid) : 'Not on file') + (it.bids != null ? ' <small>· ' + esc(it.bids) + ' bid' + (+it.bids === 1 ? '' : 's') + '</small>' : '') + '</span><span class="x">' + esc(altl) + (it.doubt && it.altNote ? ' · ' + esc(it.altNote) : '') + '</span></div>' +
    '<div class="tile"><span class="l">Closes</span><span class="n"' + (l && l.c === 'soon' ? ' style="color:var(--loss)"' : '') + '>' + (l ? esc(l.t) : 'See listing') + '</span><span class="x">' + esc(it.close && it.kind === 'site' && !it.lot ? A.fmtClose(it.close) + ' Bangkok' : it.closeText || '') + '</span></div></div>';
  h += '<div class="kv"><div class="tile"><span class="l">Max bid (' + H.pct + '% of last sold)</span><span class="n ' + (it.maxBid != null && it.bid > it.maxBid ? 'loss' : 'gain') + '">' + (it.maxBid != null ? money(it.maxBid) : 'None') + '</span><span class="x">' + (it.maxBid != null && it.bid != null ? (it.bid > it.maxBid ? 'Bid is already over' : money(it.maxBid - it.bid) + ' room left') : 'No Alt sale to base it on') + '</span></div><div class="tile"><span class="l">Alt sales on file</span><span class="n">' + (it.nSales != null ? it.nSales : 'Not counted') + '</span><span class="x">' + esc(it.altNote || '') + '</span></div></div>';
  if (it.note) h += '<div class="blk"><p style="font-size:13px">' + esc(it.note) + '</p></div>';
  if (it.hist) h += '<div class="blk hist" id="dhist"><h3>Sold history</h3>' + it.hist + '</div>';
  $('#dbody').innerHTML = h; $('#dbody').scrollTop = 0;
  var ks = KS[it.id];
  $('#dfoot').innerHTML = (it.link ? '<a class="go red" href="' + esc(it.link.href) + '" target="_blank" rel="noopener">' + esc(it.link.text || 'Open listing') + '</a>' : '') +
    (it.hist ? '<button class="sec2 outl" type="button" id="dhb">Sold history</button>' : '') +
    '<button class="sec2' + (ks === 'keep' ? ' on' : '') + '" type="button" data-keep="' + esc(it.id) + '" aria-pressed="' + (ks === 'keep') + '">★</button>';
  if (!dl.open) dl.showModal();
  H.open = id;
  if (push) history.pushState({sheet:'card', id:id}, '', '#' + A.S.tab + '/' + encodeURIComponent(id));
}
function openTag(it, push){
  var dl = $('#dsheet'), l = A.left(it.close), ks = KS[it.id];
  $('#dtt').textContent = it.title;
  var h = '<div class="dph one"><button type="button" data-zoom="0" aria-label="Zoom photo"><img src="' + esc(it.imgs[0].full || it.imgs[0].src) + '" alt="' + esc(it.title) + '"></button></div>';
  h += '<div class="d-tags"><span class="tag">' + esc(it.site) + '</span><span class="tag">Auction</span>' + (it.era ? '<span class="tag">' + esc(it.era) + '</span>' : '') + '<span class="tag">Gempire TAG</span></div>';
  h += '<h2 class="d-h">' + esc(it.title) + '</h2>';
  h += '<div class="dscore"><span class="k">Slab grade</span> <b>' + esc(it.grade) + '</b></div><p class="dline">Grade read from the listing title. No TAG cert or subgrades were read, and we have not graded this card ourselves.</p>';
  var fl = flags(it).map(function(x){ return '<span class="tag ' + x[1] + '">' + esc(x[0]) + '</span>'; }).join('');
  if (fl) h += '<div class="hfl" style="margin:8px 0">' + fl + '</div>';
  h += '<div class="kv"><div class="tile"><span class="l">Current bid (16 Dec)</span><span class="n">' + (it.bid != null ? money(it.bid) : 'Not on file') + (it.bids != null ? ' <small>· ' + esc(it.bids) + ' bid' + (+it.bids === 1 ? '' : 's') + '</small>' : '') + '</span><span class="x">From Gempire, 16 Dec 05:59 UTC</span></div>' +
    '<div class="tile"><span class="l">Closes</span><span class="n"' + (l && l.c === 'soon' ? ' style="color:var(--loss)"' : '') + '>' + (l ? esc(l.t) : 'See listing') + '</span><span class="x">' + esc(A.fmtClose(it.close)) + ' Bangkok</span></div></div>';
  h += '<div class="kv"><div class="tile sugg"><span class="l">Suggested max bid</span><span class="n ' + (it.maxBid != null && it.bid > it.maxBid ? 'loss' : 'gain') + '">' + (it.maxBid != null ? money(it.maxBid) : 'None') + '</span><span class="x">' + H.pct + '% of Alt PSA 8 sold, guide only, before shipping</span></div>' +
    '<div class="tile"><span class="l">Priced from PSA 8, not TAG</span><span class="n">' + (it.alt ? money(it.alt) : 'None') + '</span><span class="x">Middle of the last ' + (it.nSales || 0) + ' Alt PSA 8 sale' + (it.nSales === 1 ? '' : 's') + '</span></div></div>';
  if (it.tagDoubt) h += '<div class="blk"><p style="font-size:13px"><b>Alt match in doubt:</b> ' + esc(it.tagDoubt) + '</p></div>';
  h += '<div class="blk hist" id="dhist"><h3>Alt PSA 8 sales used</h3>' + (it.comps.length ? '<p style="font-size:13px;margin:0 0 6px">Alt card: <b>' + esc(it.comps[0].t) + '</b> · PSA 8</p><table class="ctab"><tbody>' + it.comps.map(function(c){ return '<tr><td>' + esc(c.d) + '</td><td><b>' + money(c.p) + '</b></td><td>' + esc(c.type) + '</td></tr>'; }).join('') + '</tbody></table>' : '<p>No PSA 8 sale of this card in Alt’s last 90 days.</p>') +
    '<p style="font-size:12px;color:var(--mut)">TAG has no sales on Alt, so every TAG grade is priced against PSA 8 (the harsh read). Sold history on Alt shows the last 90 days.</p></div>';
  $('#dbody').innerHTML = h; $('#dbody').scrollTop = 0;
  $('#dfoot').innerHTML = '<a class="go red" href="' + esc(it.link.href) + '" target="_blank" rel="noopener">' + esc(it.link.text) + '</a><button class="sec2 outl" type="button" id="dhb">PSA 8 sales</button>' +
    '<button class="sec2' + (ks === 'keep' ? ' on' : '') + '" type="button" data-keep="' + esc(it.id) + '" aria-pressed="' + (ks === 'keep') + '">★</button>';
  if (!dl.open) dl.showModal();
  H.open = it.id;
  if (push) history.pushState({sheet:'card', id:it.id}, '', '#' + A.S.tab + '/' + encodeURIComponent(it.id));
}
function zoom(it, k){
  var z = document.createElement('div'); z.className = 'zoom';
  z.innerHTML = '<div class="zs">' + it.imgs.slice(0, 2).map(function(i){ return '<div class="zp"><img src="' + esc(i.full) + '" alt="' + esc(i.alt) + '"></div>'; }).join('') + '</div><div class="zbar"><span>Double-tap to zoom · swipe for ' + (it.imgs.length > 1 ? 'front / back' : 'more') + '</span><button class="ibtn" type="button" aria-label="Close">✕</button></div>';
  $('#dsheet').appendChild(z);
  var zs = $('.zs', z); zs.scrollLeft = k * zs.clientWidth;
  z.addEventListener('click', function(e){ if (e.target.closest('.zbar button')) z.remove(); });
  var last = 0;
  z.addEventListener('pointerup', function(e){ var p = e.target.closest('.zp'); if (!p) return; var t = Date.now(); if (t - last < 320) { var img = $('img', p), on = p.classList.toggle('zin'); if (on) { var r = img.getBoundingClientRect(); p.scrollLeft = (e.clientX - r.left) * 1.5; p.scrollTop = (e.clientY - r.top) * 1.5; } } last = t; });
}

/* ---------- filters sheet ---------- */
function fxPanel(){
  var h = '';
  FXK.forEach(function(k){
    var F = FX[k], m = {};
    H.items.forEach(function(it){ if (matchX(it, k)) { var v = F.val(it); m[v] = (m[v] || 0) + 1; } });
    H.items.forEach(function(it){ if (inSrc(it, H.src)) { var v = F.val(it); if (!(v in m)) m[v] = 0; } });
    var vals = Object.keys(m); if (F.order) vals.sort(function(a, b){ var ia = F.order.indexOf(a), ib = F.order.indexOf(b); return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib); }); else vals.sort();
    H.fx[k].forEach(function(v){ if (vals.indexOf(v) < 0) { vals.push(v); m[v] = 0; } });
    if (!vals.length) return;
    h += '<details class="fxg" data-g="' + k + '"' + (H.fxOpen[k] ? ' open' : '') + '><summary>' + F.lab + (H.fx[k].length ? ' <span class="fxn">' + H.fx[k].length + '</span>' : '') + '</summary>' +
      vals.map(function(v){ var on = H.fx[k].indexOf(v) >= 0; return '<label class="fx' + (m[v] || on ? '' : ' dim') + '"><input type="checkbox" data-fx="' + k + '" value="' + esc(v) + '"' + (on ? ' checked' : '') + '><span>' + esc(F.name ? F.name(v) : v) + '</span><span class="n">' + m[v] + '</span></label>'; }).join('') + '</details>';
  });
  var nk = H.items.filter(function(it){ return KS[it.id] === 'keep' && matchX(it, 'marks'); }).length;
  h += '<details class="fxg" data-g="marks"' + (H.fxOpen.marks ? ' open' : '') + '><summary>Your marks</summary><label class="fx"><input type="checkbox" data-fxm="1"' + (H.marks === 'must' ? ' checked' : '') + '><span>Must bid only</span><span class="n">' + nk + '</span></label></details>';
  h += '<details class="fxg" data-g="more"' + (H.fxOpen.more ? ' open' : '') + '><summary>More filters</summary>' + moreFilters() + '</details>';
  return h;
}
function clearAll(){ H.lane = H.eraF = H.venue = H.typeF = H.gradeF = 'ALL'; H.minScore = 0; H.minAlt = 0; H.onlyPhoto = false; H.marks = 'all'; FXK.forEach(function(k){ H.fx[k] = []; }); H.chips = {w200:1}; H.limit = 40; H.page = 0; }
function refresh(focusSel){
  H.limit = 40; H.page = 0; save(); A.render();
  if ($('#fs').open) openFilters();
  if (focusSel) { var all = document.querySelectorAll(focusSel), el = null; for (var i = 0; i < all.length; i++) if (all[i].offsetParent) { el = all[i]; break; } if (el) el.focus({preventScroll:true}); }
}
document.addEventListener('click', function(e){
  var b = e.target.closest && e.target.closest('[data-how]'); if (!b) return;
  setTimeout(function(){ var hw = document.querySelector('#dsheet details.how'); if (hw) { hw.open = true; hw.scrollIntoView({block:'start'}); } }, 60);
});
document.addEventListener('toggle', function(e){ var g = e.target && e.target.getAttribute && e.target.getAttribute('data-g'); if (g) H.fxOpen[g] = e.target.open ? 1 : 0; }, true);
document.addEventListener('change', function(e){
  var t = e.target; if (!t) return;
  if (t.hasAttribute('data-fx')) { var k = t.getAttribute('data-fx'), v = t.value, a = H.fx[k], i = a.indexOf(v); if (t.checked && i < 0) a.push(v); if (!t.checked && i >= 0) a.splice(i, 1); refresh('[data-fx="' + k + '"][value="' + v.replace(/"/g, '\\"') + '"]'); }
  else if (t.hasAttribute('data-fxm')) { H.marks = t.checked ? 'must' : 'all'; refresh('[data-fxm]'); }
});
document.addEventListener('click', function(e){
  var c = e.target.closest && e.target.closest('[data-chip]');
  if (c) { var k = c.getAttribute('data-chip'); if (H.chips[k]) delete H.chips[k]; else H.chips[k] = 1; refresh('[data-chip="' + k + '"]'); return; }
  if (e.target.closest && e.target.closest('#hclr2')) { clearAll(); refresh(); }
});
document.addEventListener('change', function(e){ if (!e.target || e.target.id !== 'hsort') return; H.sort = e.target.value; H.limit = 40; H.page = 0; save(); A.render(); var n = document.getElementById('hsort'); if (n) n.focus(); });
function openFilters(){
  var fb = $('#fbody'), y = fb.parentNode.scrollTop;
  fb.innerHTML = fxPanel(); fb.parentNode.scrollTop = y;
  $('#fshow').textContent = 'Show ' + H.items.filter(match).length + ' results';
  var dl = $('#fs'); if (!dl.open) { dl.showModal(); history.pushState({sheet:'filters'}, '', location.hash); }
}
function moreFilters(){
  var g = function(lab, key, opts){ return '<div class="fg"><div class="lab">' + lab + '</div><div class="opts">' + opts.map(function(o){ return '<button class="pill" type="button" data-hk="' + key + '" data-hv="' + o[0] + '" aria-pressed="' + (String(H[key]) === String(o[0])) + '">' + o[1] + '</button>'; }).join('') + '</div></div>'; };
  var h = '';
  var pool = H.items.filter(function(it){ return inSrc(it, H.src); });
  var opts = function(key, list){ var out = [['ALL','All (' + pool.length + ')']]; list.forEach(function(o){ var n = pool.filter(o[2]).length; if (n || String(H[key]) === o[0]) out.push([o[0], o[1] + ' (' + n + ')']); }); return out; };
  var uniq = function(f){ var m = {}; pool.forEach(function(it){ var v = f(it); if (v) m[v] = 1; }); return Object.keys(m).sort(); };
  h += g('Lane', 'lane', opts('lane', [['lane-1','Lane 1',function(it){ return / ?lane-1\b/.test(it.lane); }],['lane-2','Lane 2',function(it){ return /lane-2\b/.test(it.lane); }],['rh-main','RH-MAIN',function(it){ return /rh-main/.test(it.lane); }],['psa9-pilot','PSA 9 pilot',function(it){ return /psa9-pilot/.test(it.lane); }]]));
  h += g('Type', 'typeF', opts('typeF', [['auction','Auction',function(it){ return it.typeK === 'auction'; }],['buynow','Buy it now',function(it){ return it.typeK === 'buynow'; }]]));
  h += g('Grade', 'gradeF', opts('gradeF', uniq(function(it){ return it.grade; }).sort(function(a, b){ return b.localeCompare(a, 'en', {numeric:true}); }).map(function(v){ return [v, v, function(it){ return it.grade === v; }]; })));
  h += g('Score at least', 'minScore', [[0,'Any'],[880,'880'],[900,'900'],[920,'920'],[940,'940']]);
  h += g('Alt last sold at least', 'minAlt', [[0,'Any'],[50,'$50'],[100,'$100'],[200,'$200'],[1000,'$1,000']]);
  h += g('Max bid = share of Alt last sold', 'pct', [[60,'60%'],[70,'70%'],[80,'80%'],[90,'90%']]);
  h += g('Flag reads that are apart by', 'spreadFlag', [[30,'30+'],[40,'40+'],[50,'50+'],[60,'60+']]);
  h += g('Photos', 'onlyPhoto', [[false,'All cards'],[true,'Only with photos']]);
  h += '<p class="asof">Cutoffs are yours to choose; nothing is filtered out until you pick one.</p>';
  return h;
}

/* ---------- events ---------- */
document.addEventListener('click', function(e){
  var t;
  if ((t = e.target.closest('[data-keep]'))) { e.stopPropagation(); setKS(t.getAttribute('data-keep'), 'keep'); A.render(); if ($('#dsheet').open && H.open) openItem(H.open, false); return; }
  if (A.S.tab !== 'hunt' && A.S.tab !== 'short' && !$('#dsheet').open) return;
  if ((t = e.target.closest('[data-zoom]'))) { zoom(H.byId[H.open], +t.getAttribute('data-zoom')); return; }
  if (e.target.closest('#dhb')) { var hh = $('#dhist'); if (hh) hh.scrollIntoView({behavior:'smooth'}); return; }
  if (e.target.closest('a')) return;
  if ((t = e.target.closest('[data-open]')) && !$('#dsheet').open) { openItem(t.getAttribute('data-open'), true); return; }
  if ((t = e.target.closest('[data-hsrc]'))) { H.src = t.getAttribute('data-hsrc'); H.limit = 40; H.page = 0; A.render(); return; }
  if ((t = e.target.closest('[data-lay]'))) { H.layout = t.getAttribute('data-lay'); save(); A.render(); return; }
  if ((t = e.target.closest('[data-pg]'))) { H.page += +t.getAttribute('data-pg'); A.render(); scrollTo(0, 0); return; }
  if (e.target.closest('#hclr')) { clearAll(); H.q = ''; $('#q').value = ''; A.render(); return; }
  if (e.target.closest('#freset') && (A.S.tab === 'hunt' || A.S.tab === 'short')) { e.stopImmediatePropagation(); e.preventDefault(); clearAll(); H.sort = 'score'; save(); A.render(); openFilters(); return; }
  if ((t = e.target.closest('[data-hk]'))) {
    var k = t.getAttribute('data-hk'), v = t.getAttribute('data-hv');
    H[k] = v === 'true' ? true : v === 'false' ? false : isNaN(+v) ? v : +v;
    if (k === 'pct') recalc();
    refresh('[data-hk="' + k + '"][data-hv="' + v + '"]');
  }
}, true);

window.HUNT = {
  load:function(D){
    var get = function(f){ return fetch(f, {cache:'no-cache'}).then(function(r){ return r.ok ? r.json() : {lots:[]}; }).catch(function(){ return {lots:[]}; }); };
    return Promise.all([get('hunt.json'), get('gempire.json'), get('gradeimg.json')]).then(function(r){
      var j = r[0]; H.closes = j.closes || '2026-12-21T10:00:00+07:00'; H.sg = j.site_grades || {}; H.sng = j.site_ng || {}; H.items = build(D, j.lots, r[1]); applyGimg(r[2]); H.ready = true;
    });
  },
  render:function(tab){ $('#quick').classList.add('hide'); if (tab === 'short') renderShort(); else renderHunt(); },
  search:function(q){ H.q = q; H.limit = 40; H.page = 0; },
  openItem:openItem, openFilters:openFilters, has:function(id){ return !!H.byId[id]; },
  count:function(){ return H.items.filter(match).length; },
  _H:H
};
})();
