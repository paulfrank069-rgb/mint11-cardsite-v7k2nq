/* Card Hunt: one list of every card to decide on (site cards + Fanatics Weekly #257 lots), shortlist and compare. */
(function(){
'use strict';
var A = window.APP, $ = A.$, $$ = A.$$, esc = A.esc, money = A.money;
var H = {items:[], byId:{}, ready:false, q:'', limit:40,
  src:'ALL', lane:'ALL', eraF:'ALL', venue:'ALL', typeF:'ALL', gradeF:'ALL', minScore:0, minAlt:0, hideSkipped:false, marks:'all', onlyPhoto:false, sort:'score',
  layout:'list', mode:'infinite', page:0, pct:80, spreadFlag:50,
  fx:{venue:[], band:[], grader:[], era:[], lang:[]}, chips:{}, fxOpen:{venue:1, band:1, grader:1, era:1, lang:1, marks:1}};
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

function isCx(it){ return !!(it.g && (it.g.cx || it.g.mode === "codex1")); }
function cxBand(b){ b = String(b || '').replace(/^TAG\s*/, ''); return b === '<8' ? 'lt8' : /^(10|9\.5|9|8\.5|8)$/.test(b) ? b : null; }
function band(s){ if (s == null) return ''; return s >= 950 ? 'TAG 10 band' : s >= 900 ? 'TAG 9 band' : s >= 850 ? 'TAG 8.5 band' : s >= 800 ? 'TAG 8 band' : s >= 750 ? 'TAG 7.5 band' : s >= 700 ? 'TAG 7 band' : 'below TAG 7'; }
function gk(l){ return !l ? null : l.g ? 'g16' : l.ng ? 'ng' : 'harsh'; }
function sc(s){ return s == null ? '' : String(s); }
function fmtDate(iso){ if (!iso) return ''; var d = new Date(iso + 'T12:00:00Z'); return d.toLocaleDateString('en-GB', {day:'numeric', month:'short', year:'numeric'}); }
function eraOf(title){ var m = /^(\d{4})/.exec(title || ''); if (!m) return ''; var y = +m[1]; return (y <= 2009 ? 'Vintage' : 'Modern') + ' · ' + y; }

/* ---------- build the list ---------- */
var PSA_LEVELS = [10, 9, 8, 7];
function validAltSale(sale, grade){
  if (!sale || !Number.isFinite(sale.p) || sale.p <= 0 || !/^\d{4}-\d\d-\d\d$/.test(sale.d)) return null;
  if ((sale.grade != null && Number(sale.grade) !== grade) ||
      (sale.psa_grade != null && Number(sale.psa_grade) !== grade)) return null;
  var day = new Date(sale.d + 'T00:00:00Z');
  if (!Number.isFinite(+day) || day.toISOString().slice(0,10) !== sale.d || +day > Date.now() + 7 * 3600000) return null;
  return {p:sale.p, d:sale.d};
}
function sameAltDay(stamp, iso){
  if (stamp === iso) return true;
  var m = /^([A-Za-z]{3}) (\d{1,2}), (\d{4})$/.exec(stamp);
  return !!m && m[3] === iso.slice(0,4) && m[1] === MON[+iso.slice(5,7) - 1] && +m[2] === +iso.slice(8);
}
function saleAverageInfo(comps){
  var prices = (comps || []).map(function(c){ return c.p; });
  var excluded = {};
  var used = prices.length;
  if (prices.length === 3) {
    var med = prices.slice().sort(function(a, b){ return a - b; })[1];
    prices.forEach(function(p, i){
      if (p > 2 * med || p < 0.5 * med) excluded[i] = true;
    });
    var kept = prices.filter(function(p, i){ return !excluded[i]; });
    if (!kept.length) excluded = {};
    else used = kept.length;
  }
  var label = used >= 3 ? '3-sale avg' : used === 2 ? '2-sale avg' : used === 1 ? '1 sale' : '';
  if (Object.keys(excluded).length) label += ' · outlier excluded';
  var stale = false;
  if (comps && comps.length && /^\d{4}-\d\d-\d\d$/.test(comps[0].d || '')) {
    var latest = Date.parse(comps[0].d + 'T00:00:00Z');
    stale = Number.isFinite(latest) && (Date.now() - latest) > 90 * 86400000;
  }
  return {label: label, excluded: excluded, stale: stale, used: used};
}
function gempireItem(g, asof){
  var grade = Number(g.grade);
  if (![10, 9.5, 9, 8.5, 8].includes(grade)) return null;
  // The starred grade alone sets the maximum, including on half-grade lots.
  var psa = Math.floor(grade) - 1, prices = {};
  PSA_LEVELS.forEach(function(level){
    prices[level] = !g.doubt && g.psa_sales ? validAltSale(g.psa_sales[level], level) : null;
  });
  var basis = prices[psa], sales = Array.isArray(g.comps) ? g.comps : [];
  sales = sales.filter(function(c){
    return c && Number.isFinite(c.p) && c.p > 0 && /^\d{4}-\d\d-\d\d$/.test(c.d || '');
  }).slice(0, 3);
  // psa_sold is the average of the last verified basis sales, so it need not equal comps[0].p.
  if (!basis || Number(g.psa_grade) !== psa || g.psa_sold !== basis.p || !sales.length) {
    prices[psa] = basis = null;
    sales = [];
  }

  var seen = asof ? new Date(asof) : null;
  var site = g.site || 'Gempire';
  var preview = g.display_image || g.thumb || g.image;
  var full = g.display_image || g.image || g.thumb;
  return {
    id:g.id, kind:'tag', section:'tag', title:g.title, site:site, type:'auction',
    era:eraOf(g.title.replace(/^TAG ?[\d.]+ ?-? ?/i, '')), grade:'TAG ' + grade, tagGrade:grade,
    lane:'', seen:Number.isFinite(+seen) ? seen : null, score:null, reads:[], blind:null, scoreKind:'tag',
    alt:basis ? basis.p : null, altBasis:'PSA ' + psa, psaBasis:psa, psaSales:prices, comps:sales,
    nSales:sales.length, thin:sales.length < 3, tagDoubt:g.doubt, avgInfo:basis ? saleAverageInfo(sales) : null,
    bid:g.bid, bids:g.bids, bidAsOf:asof, close:new Date(g.end),
    imgs:preview ? [{src:preview, full:full, alt:g.title, crop:false}] : [],
    link:{href:g.url, text:'Open on ' + site}, lot:'',
    q:[g.title, g.q, site, 'TAG', grade, 'Gempire'].join(' ').toLowerCase()
  };
}
function build(D, lots, G){
  var items = [], byLot = {};
  (lots || []).forEach(function(l){ byLot[l.lot] = l; });
  var used = {};
  function fromSite(c, section){
    var lotNo = (/lot ([0-9A-Z]+)/.exec(c.lot || '') || [])[1];
    var l = lotNo ? byLot[lotNo] : null;
    if (l) used[lotNo] = 1;
    var sold = /last sold \$([\d,]+(?:\.\d{1,2})?)/i.exec(c.priceSub || '');
    var alt = l ? l.alt : (sold ? +sold[1].replace(/,/g, '') : null);
    var altLine = c.priceSub || '';
    var o = {id:c.id, kind:'site', section:section, title:c.title, site:c.site, type:c.type, era:c.eraLabel || eraOf(c.title), grade:c.grade, lane:c.lane || '', seen:c.seen || null, eraK:c.era || '',
      score:l ? (l.g ? l.g.score : l.ng ? null : l.harsh) : (c.score || null), reads:l && !l.g && !l.ng ? l.reads : [], blind:l && !l.g && !l.ng ? l.blind : null, scoreKind:l ? gk(l) : 'tag', g:l ? l.g || null : null, ng:l ? l.ng || null : null, harsh:l ? l.harsh : null,
      alt:alt, altLine:altLine, altDate:l ? l.sale_date : null, nSales:l ? l.n_sales : null, altNote:l ? l.alt_note : '',
      bid:c.price || (l ? l.bid : null), bids:l ? l.bids : (/(\d+) bids?/.exec(c.priceHead) || [])[1], priceHead:c.priceHead,
      close:c.close, closeText:c.closeText, imgs:c.imgs, link:c.link, hist:c.hist, page:c.page,
      subs:l && l.g ? l.g.subs : c.subs, expected:c.expected, cmeas:l && l.g ? l.g.cmeas : c.cmeas, slab:c.slab, rvhead:c.rvhead, review:c.review, note:c.note, lookalike:c.lookalike, spots:c.spots || null,
      lot:lotNo || '', photoW:l ? l.photo_w : null, photoH:l ? l.photo_h : null, q:(c.q + ' ' + (lotNo || '')).toLowerCase()};
    var sg = H.sg && H.sg[c.id];
    if (sg) { o.score = sg.score; o.scoreKind = 'g16'; o.g = sg; o.subs = sg.subs; o.cmeas = sg.cmeas; o.reads = []; o.blind = null; o.expected = ''; }
    o.upgrade_lane = c.upgrade_lane || (l && l.upgrade_lane);
    o.target_grade = c.target_grade || (l && l.target_grade);
    o.consensus = c.consensus || (l && l.consensus);
    return o;
  }
  D.cards.forEach(function(c){ items.push(fromSite(c, 'main')); });
  D.review.forEach(function(c){ items.push(fromSite(c, 'review')); });
  (lots || []).forEach(function(l){
    if (used[l.lot]) return;
    items.push({id:'lot-' + l.lot, kind:'lot', section:'lot257', upgrade_lane:l.upgrade_lane, target_grade:l.target_grade, consensus:l.consensus, title:l.card + ' PSA 8', site:'Fanatics', type:'auction', era:eraOf(l.card), grade:'PSA 8', lane:'', seen:null,
      score:l.g ? l.g.score : l.ng ? null : l.harsh, reads:l.g || l.ng ? [] : l.reads, blind:l.g || l.ng ? null : l.blind, scoreKind:gk(l), g:l.g || null, ng:l.ng || null, harsh:l.harsh, subs:l.g ? l.g.subs : null, cmeas:l.g ? l.g.cmeas : null, alt:l.alt, altDate:l.sale_date, nSales:l.n_sales, altNote:l.alt_note,
      bid:l.bid, bids:l.bids, close:new Date(H.closes), closeText:'Mon 21 Dec from 10:00 Bangkok time · lots close one by one', imgs:[],
      link:l.url ? {href:l.url, text:'Open on Fanatics'} : null, lot:l.lot, photoW:l.photo_w, photoH:l.photo_h, q:(l.card + ' ' + l.lot + ' fanatics psa 8').toLowerCase()});
  });
  H.byId = {};
  ((G && G.lots) || []).forEach(function(g){
    var tag = gempireItem(g, G.asof);
    if (tag && tag.close > Date.now()) items.push(tag);
  });
  items.forEach(function(it){
    if (!it.eraK) it.eraK = /^vintage/i.test(it.era || '') ? 'vintage' : /^modern/i.test(it.era || '') ? 'modern' : '';
    it.eraK = String(it.eraK).toLowerCase(); it.typeK = /buy/i.test(it.type || '') ? 'buynow' : 'auction';
    if (it.kind !== 'tag' && it.scoreKind !== 'g16' && it.scoreKind !== 'ng') {
      it.oldKind = it.scoreKind; it.oldScore = it.score; it.score = null; it.scoreKind = 'ng'; it.reads = []; it.blind = null; it.expected = ''; it.pending = true;
      it.ngWhy = H.sng && H.sng[it.id] || '';
      it.ng = it.ngWhy ? 'Checked 17 Dec, not graded: ' + it.ngWhy : 'Waiting for the regrade with the 16 Dec 16-spot method. The earlier ' + (it.oldKind === 'harsh' ? 'photo read' : 'TAG-style photo score') + ' is not shown, because it used an older method.';
    }
    it.method = it.kind === 'tag' ? 'Graded by TAG' : it.scoreKind === 'g16' ? 'Graded ' + (it.g && it.g.date || '16 Dec') + ' · 16-spot method' + (it.g && it.g.mode === 'wear' ? ' (wear only, no border)' : '') : 'Not graded yet';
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
  band:{lab:'TAG band', val:function(it){ if (it.provisional) return 'ns'; if (it.kind === 'tag') return String(it.tagGrade); if (isCx(it)) { if (it.score == null) return 'ns'; var cb = cxBand(it.g.band); if (cb) return cb; } var s = bsc(it); if (s == null) return 'ng'; return s >= 950 ? '10' : s >= 900 ? '9' : s >= 850 ? '8.5' : s >= 800 ? '8' : 'lt8'; },
    order:['10','9.5','9','8.5','8','lt8','ns','ng'], name:function(v){ return v === 'ns' ? 'Unscored' : v === 'ng' ? 'Not graded yet' : v === 'lt8' ? 'Below TAG 8' : 'TAG ' + v; }},
  grader:{lab:'Grader', val:function(it){ var m = /^(PSA|CGC|TAG|BGS)/i.exec(it.grade || '') || /\b(PSA|CGC|TAG|BGS)\b/i.exec(it.title || ''); return m ? m[1].toUpperCase() : 'Other'; }, order:['PSA','CGC','TAG','BGS','Other']},
  era:{lab:'Era', val:function(it){ return it.eraK || 'unknown'; }, order:['vintage','modern','unknown'], name:function(v){ return v === 'unknown' ? 'Not known' : v.charAt(0).toUpperCase() + v.slice(1); }},
  lang:{lab:'Language', val:function(it){ return /japanese|\bjpn?\b/i.test(it.title || '') ? 'Japanese' : 'English'; }, order:['English','Japanese']}
};
var FXK = ['venue','band','grader','era','lang'];
function worth200(it){ return !(it.alt > 0 && it.alt < 200); }
// Keep the PSA price floor separate so a fresh TAG tab starts with every auction.
function chipOn(key){ return key === 'w200' && H.src === 'tag' ? !!H.tagFloor : !!H.chips[key]; }
var CHIPS = [['w200','Worth $200+ (Alt last sold)',worth200],
  ['t9','TAG 9+',function(it){ return Number(FX.band.val(it)) >= 9; }],
  ['soon','Ends within 24h',function(it){ var l = it.close ? +it.close - Date.now() : -1; return l > 0 && l < 864e5; }],
  ['jp','Japanese',function(it){ return FX.lang.val(it) === 'Japanese'; }],
  ['photo','Has photo',function(it){ return !!it.imgs.length; }],
  ['under','Bid under max',function(it){ return it.maxBid != null && it.bid != null && it.bid <= it.maxBid; }]];
function match(it){ return matchX(it, null); }
function matchX(it, skip){
  if (!inSrc(it, H.src)) return false;
  for (var gi = 0; gi < FXK.length; gi++) { var gk = FXK[gi]; if (gk !== skip && H.fx[gk].length && H.fx[gk].indexOf(FX[gk].val(it)) < 0) return false; }
  for (var ci = 0; ci < CHIPS.length; ci++) if (CHIPS[ci][0] !== skip && chipOn(CHIPS[ci][0]) && !CHIPS[ci][2](it)) return false;
  if (H.lane !== 'ALL' && (' ' + (it.lane || '') + ' ').indexOf(' ' + H.lane + ' ') < 0) return false;
  if (H.eraF !== 'ALL' && it.eraK !== H.eraF) return false;
  if (H.venue !== 'ALL' && it.site !== H.venue) return false;
  if (H.typeF !== 'ALL' && it.typeK !== H.typeF) return false;
  if (H.gradeF !== 'ALL' && it.grade !== H.gradeF) return false;
  if (H.minScore && scoreVal(it) < H.minScore) return false;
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
function noSaleText(it, fallback){
  if (/No verified sale/i.test(it.altLine || '')) return 'No verified sale at this grade';
  return it.proof && it.proof.surface_v18 ? 'Alt sale not checked' : fallback;
}
function flags(it){
  var f = [];
  if (it.kind === 'tag') {
    if (it.alt) {

      if (it.alt < 200) f.push(['Under $200 floor', 'w']);
      if (it.thin) f.push(['Thin: ' + it.nSales + ' sale' + (it.nSales === 1 ? '' : 's'), 'w']);
      if (it.avgInfo && it.avgInfo.stale) f.push(['Stale comps', 'w']);
    }
    return f;
  }
  
  if (it.blindLower) f.push(['Blind check lower', 'r']);
  if (it.spread != null && it.spread >= H.spreadFlag) f.push(['Reads ' + Math.round(it.spread) + ' apart', 'w']);
  if (!it.alt) f.push([noSaleText(it, 'No Alt sale'), 'r']);
  else if (it.doubt) f.push(['Alt match in doubt', 'w']);
  if (it.photoW && it.photoW < 1100 && it.imgs.length) f.push(['Small photo', 'w']);
  return f;
}
function tagPhoto(img, large){
  return '<img class="tag-photo" src="' + esc(large ? img.full : img.src) + '" alt="' + (large ? esc(img.alt) : '') +
    '" referrerpolicy="no-referrer" decoding="async"' + (large ? '' : ' loading="lazy"') + '>';

}
function photoHtml(it, cls){
  if (it.kind === 'tag' && it.imgs[0]) return tagPhoto(it.imgs[0], false);
  if (it.imgs[0]) return '<img src="' + esc(it.imgs[0].src) + '" alt="" loading="lazy" decoding="async">';
  if (it.kind === 'tag') return '<div class="nophoto"><b>Photo on ' + esc(it.site) + '</b></div>';
  return '<div class="nophoto"><b>Photo on Fanatics</b><span>Lot ' + esc(it.lot) + '</span></div>';
}
var STAR = '<svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z" stroke-width="2" stroke-linejoin="round"></path></svg>';
function bsc(it){ var s = it.score; if (s == null || isCx(it) || it.kind === 'tag') return s; for (var L = 950; L >= 800; L -= 50) if (s >= L && s <= L + 1.5) return L - 0.01; return s; }
function tagBand(s){ return s >= 950 ? '10' : s >= 900 ? '9' : s >= 850 ? '8.5' : s >= 800 ? '8' : null; }
function altQuery(it){
  var t = (it.kind === 'tag' ? it.title.replace(/\bTAG\s*(?:10|9(?:\.5)?|8(?:\.5)?)\b/gi, ' ').replace(/^\s*[-–:]|[-–:]\s*$/g, '') : it.title).replace(/\bNM-MT\b|\bPSA ?\d+(\.\d)?\b|\bpokemon\b/gi, ' ').replace(/[#]/g, ' ').replace(/\s+/g, ' ').trim();
  return 'https://alt.xyz/browse?query=' + encodeURIComponent(t + ' ' + (it.altBasis || 'PSA 8')) + '&soldListings=true&sortBy=newest_first';
}
/* A missing photo or an explicit null score must not change the grading record. */
function gradeNum(v){
  if (typeof v === 'string' && !/^-?\d+(?:\.\d+)?$/.test(v.trim())) return null;
  return (typeof v === 'number' || typeof v === 'string') && Number.isFinite(+v) ? +v : null;
}
function proofValue(list, name){
  for (var i = 0; i < list.length; i++) {
    if (list[i] && Object.prototype.hasOwnProperty.call(list[i], name)) return list[i][name];
  }
}
function bindGrade(it, media){
  if (it.kind === 'tag') return;
  var sg = it.g || {}, p = media && media.proof || sg.proof || {};
  var sources = [p, sg, media, it];
  var score = proofValue(sources, 'conservative_score');
  var verdict = String(proofValue(sources, 'verdict') || '').toUpperCase();
  if (score !== undefined || isCx(it) || verdict === 'PASS' || verdict === 'HOLD') {
    if (score !== undefined) it.score = gradeNum(score);
    else it.score = gradeNum(it.score);
    if (it.score != null && (it.score < 0 || it.score > 1000)) it.score = null;
    it.g = Object.assign({}, sg, {score:it.score, verdict:verdict});
    it.scoreKind = 'g16';
    if (it.score == null) it.g.band = '';
    else if (score !== undefined && it.score !== gradeNum(sg.score)) {
      it.g.band = p.band || (tagBand(it.score) ? 'TAG ' + tagBand(it.score) : 'TAG <8');
    }
    it.method = (it.score == null ? 'Unscored' : 'Conservative score') + (sg.date ? ' · ' + sg.date : '');
  }
  it.provisional = false;
  var partial = gradeNum(p.provisional_score);
  if (verdict === 'HOLD' && it.score == null && p.score_label === 'provisional (partial view)' &&
      partial != null && partial >= 0 && partial <= 1000) {
    it.provisional = true;
    it.score = partial;
    it.g = Object.assign({}, it.g, {score:partial, band:''});
    it.method = 'provisional (partial view)' + (sg.date ? ' · ' + sg.date : '');
  }
  it.proof = p;
  it.upgrade_lane = proofValue(sources, 'upgrade_lane');
  it.target_grade = proofValue(sources, 'target_grade');
  it.consensus = proofValue(sources, 'consensus');
}
function hasProof(it){
  return it.kind !== 'tag' && (it.scoreKind === 'g16' || !!it.gimg || hasSpots(it));
}
function gradeLabel(it){
  if (it.kind === 'tag') return it.grade;
  if (it.provisional) return it.score.toFixed(1) + ' · provisional (partial view) · HOLD';
  var g = it.g || {}, label = it.score == null ? (hasProof(it) ? 'Unscored' : 'Not graded yet') : String(it.score);
  var band = cxBand(g.band) || tagBand(bsc(it));
  if (it.score != null && band) label += ' · TAG ' + (band === 'lt8' ? '<8' : band);
  if (/^(PASS|HOLD)$/i.test(g.verdict)) label += ' · ' + g.verdict;
  return label;
}
function gradeAction(it){
  return hasProof(it) ? '<button type="button" class="ebtn proof-go" data-how="' + esc(it.id) + '">How we graded</button>' : '';
}
var compactTile = (function(){
  function e(v){ return String(v == null ? '' : v).replace(/[&<>"']/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
  function n(v){
    if (typeof v === 'number' && Number.isFinite(v) && v >= 0) return v;
    if (typeof v === 'string' && /^\d+(\.\d+)?$/.test(v.trim())) return +v;
    return null;
  }
  function short(v, max){
    if (typeof v !== 'string' && typeof v !== 'number') return '';
    v = String(v).trim();
    return v.length <= (max || 65) && !/[\r\n]/.test(v) ? v : '';
  }
  function surface(v){
    var f = n(v.front_circles), b = n(v.back_circles);
    var notes = Array.isArray(v.notes) ? v.notes.filter(function(x){ return typeof x === 'string'; }) : [];
    notes.forEach(function(t){
      var m = /^\s*(Front|Back)\s*[·:]\s*[^·\n]*·\s*(\d+)\s+(?:(?:numbered|red)\s+)*circles?\b/i.exec(t);
      if (m) {
        if (/^front$/i.test(m[1]) && f == null) f = +m[2];
        if (/^back$/i.test(m[1]) && b == null) b = +m[2];
      }
    });
    var all = notes.concat(typeof v.caution === 'string' ? [v.caution] : []);
    all.forEach(function(t){
      var re = /\bv18\s+flags\b[^.!?\n]*/ig, m;
      while ((m = re.exec(t))) {
        var s = m[0];
        var fm = /(?:^|[^\d.])(\d+)\s+(?:(?:numbered|red)\s+)*circles?\s+(?:on\s+)?(?:the\s+)?front\b/i.exec(s);
        var bm = /(?:^|[^\d.])(\d+)\s+(?:(?:(?:numbered|red)\s+)*circles?\s+)?(?:on\s+)?(?:the\s+)?back\b/i.exec(s);
        if (f == null && fm) f = +fm[1];
        if (b == null && bm) b = +bm[1];
        if (/\bv18\s+flags\s+neither\s+side\b[^.\n]*\b(?:0|no)\s+circles?\b/i.test(s)) {
          if (f == null) f = 0;
          if (b == null) b = 0;
        }
      }
    });
    var st = String(v.status || '').toUpperCase().replace(/[_-]+/g,' ');
    var ve = String(v.verdict || '').toUpperCase().replace(/[_-]+/g,' ');
    var key = /^(FLAG|FLAGGED)$/.test(ve) || /^(FLAG|FLAGGED)$/.test(st) ? 'FLAG' : (st || ve);
    var labels = {FLAG:'Flag', UNCERTAIN:'Uncertain', CAUTION:'Caution', CLEAN:'Clean', 'NO FLAG':'No flag'};
    var label = labels[key] || 'Checked';
    var cls = key === 'FLAG' ? 'cts-flag' : key === 'UNCERTAIN' || key === 'CAUTION' ? 'cts-caution' : key === 'CLEAN' || key === 'NO FLAG' ? 'cts-clean' : '';
    var counts = f != null || b != null ? ' (' + (f == null ? '?' : f) + 'F / ' + (b == null ? '?' : b) + 'B)' : '';
    return '<span class="' + cls + '"><b>' + e(label) + '</b>' + e(counts) + '</span>';
  }
  function render(it){
    var g = it.g || {}, p = it.proof || {};
    var sg = g.proof || {};
    var v = p.surface_v18 || sg.surface_v18;
    var cc = p.cc_corner_edge || sg.cc_corner_edge;
    var lane = short(it.upgrade_lane || p.upgrade_lane || sg.upgrade_lane);
    var targets = {'8_to_8.5plus':'TAG 8.5+', '8.5_to_9plus':'TAG 9+', '9_to_9.5plus':'TAG 9.5+ / CGC 10'};
    var target = short(it.target_grade || p.target_grade || sg.target_grade).replace(/ Gem Mint$/, '') || targets[lane] || lane.replace(/_/g,' ');
    var verdict = String(g.verdict || p.verdict || sg.verdict || '').toUpperCase();
    if (!target && !v && !cc && !/^(PASS|HOLD)$/.test(verdict)) return '';
    var grade = short(it.grade, 20);
    if (!grade) {
      var gm = /\b(PSA|CGC|BGS|TAG)\s*[\d.]+/i.exec(it.title || '');
      grade = gm ? gm[0] : '';
    }
    var dest = target;
    var cutoff = n(p.cutoff != null ? p.cutoff : sg.cutoff);
    if (dest && cutoff != null) dest += ' (>' + cutoff + ')';
    if (dest && grade) dest = grade + ' → ' + dest;
    var c = it.consensus || p.consensus || sg.consensus, votes = '';
    if (c && Array.isArray(c.ballots) && c.ballots.length) {
      votes = c.ballots.filter(function(x){ return x && x.verdict === 'PASS'; }).length + '/' + c.ballots.length + ' PASS';
    } else if (c && typeof c === 'object' && /^(PASS|HOLD|DROP)$/i.test(String(c.verdict || ''))) {
      votes = String(c.verdict).toUpperCase();
    } else if (typeof c === 'string') votes = short(c, 25);
    var laneHtml = e(dest || grade || 'Not recorded');
    if (verdict === 'HOLD') {
      var reasons = {PREMIUM_WEAR:'Premium wear', PREMIUM_MARGIN:'Premium margin', 'PREMIUM_MARGIN+PREMIUM_WEAR':'Premium margin & wear', 'PREMIUM_WEAR+PREMIUM_MARGIN':'Premium margin & wear', UNCHECKABLE:'Limited visibility'};
      var rc = String(p.reason_code || sg.reason_code || '').toUpperCase();
      var reason = reasons[rc] || (/^[A-Z_ +]{1,30}$/.test(rc) ? rc.toLowerCase().replace(/_/g,' ').replace(/^\w/,function(x){return x.toUpperCase();}) : '');
      laneHtml += '<span class="cts-hold">HOLD' + (reason ? ' · ' + e(reason) : '') + '</span>';
    } else if (votes || verdict) {
      laneHtml += ' <span class="cts-votes">· ' + e(votes || short(verdict,20)) + '</span>';
    }
    var corners = 'Not recorded';
    if (cc) {
      var d = n(cc.definite_count), u = n(cc.uncertain_count);
      if (Array.isArray(cc.marks)) {
        if (d == null) d = cc.marks.filter(function(m){ return m.kind === 'definite' || (!m.kind && m.style === 'solid'); }).length;
        if (u == null) u = cc.marks.filter(function(m){ return m.kind === 'uncertain' || (!m.kind && m.style === 'dashed'); }).length;
      }
      if (d != null || u != null) corners = '<span class="cts-nw">' + (d == null ? '?' : d) + ' definite</span> · <span class="cts-nw">' + (u == null ? '?' : u) + ' uncertain</span>';
    }
    var rows = [['Lane',laneHtml],['Surface (v18)',v ? surface(v) : 'Not checked'],['Corners/Edges',corners]];
    return '<div class="cts"><table class="cts-table" aria-label="Grading summary; Claude Code checks are advisory"><tbody>' +
      rows.map(function(r){ return '<tr><th scope="row">' + r[0] + '</th><td>' + r[1] + '</td></tr>'; }).join('') + '</tbody></table></div>';
  }
  var css =
    '.cts{box-sizing:border-box;display:block;width:100%;max-width:620px;min-width:0;flex:0 0 100%;align-self:stretch;margin:3px 0;container-type:inline-size;white-space:normal;text-align:left}' +
    '.cts .cts-table{box-sizing:border-box;display:table;width:100%;min-width:0;max-width:100%;table-layout:auto;border-collapse:separate;border-spacing:0;margin:0;border:1px solid #d8d5ef;border-radius:8px;overflow:hidden;background:#fff;color:#26215c;font-size:12.5px;line-height:1.3;font-variant-numeric:tabular-nums}' +
    '.cts .cts-table th,.cts .cts-table td{box-sizing:border-box;padding:4px 7px;margin:0;border:0;border-bottom:1px solid #e8e6f5;vertical-align:middle;text-align:left;white-space:normal;overflow-wrap:break-word}' +
    '.cts .cts-table tr:last-child th,.cts .cts-table tr:last-child td{border-bottom:0}' +
    '.cts .cts-table th{width:1%;background:#f5f4fc;color:#5f5a86;font-size:11.5px;font-weight:600}' +
    '.cts .cts-table td{font-weight:500}.cts b{font-weight:700}' +
    '.cts .cts-flag{color:#a52a38}.cts .cts-caution,.cts .cts-hold{color:#855600}.cts .cts-clean{color:#1f7a4d}' +
    '.cts .cts-hold{display:block;font-weight:700;margin-top:1px}.cts .cts-votes,.cts .cts-nw{white-space:nowrap}' +
    '@container(min-width:241px){.cts .cts-table th{white-space:nowrap}.cts .cts-table th,.cts .cts-table td{padding:4px 6px}}' +
    '@container(max-width:240px){.cts .cts-table{font-size:11.5px}.cts .cts-table th{width:66px;min-width:60px;font-size:10.5px}.cts .cts-table th,.cts .cts-table td{padding:3px 5px}}' +
    '@container(max-width:140px){.cts .cts-table,.cts .cts-table tbody{display:block}.cts .cts-table tr{display:block;padding:3px 4px;border-bottom:1px solid #e8e6f5}.cts .cts-table tr:last-child{border-bottom:0}.cts .cts-table th,.cts .cts-table td{display:block;width:auto;padding:1px 0;border:0;background:none}.cts .cts-votes{white-space:normal}}' +
    '[hidden].cts-source{display:none!important}';
  return {render:render,css:css};
})();

function tileGradeSummary(it){
  if (it.kind === 'tag') return gradeExtras(it);
  return compactTile.render(it);
}
(function(){
  var st=document.createElement('style');
  st.id='compact-tile-style';
  st.textContent=compactTile.css;
  document.head.appendChild(st);
})();
function gradeExtras(it){
  var lane = it.upgrade_lane, c = it.consensus;
  var labels = {'8_to_8.5plus':'8 → 8.5+', '8.5_to_9plus':'8.5 → 9+', '9_to_9.5plus':'9 → 9.5+ / CGC 10'};
  var out = [];
  var check = it.proof && it.proof.surface_v18;
  if (check && it.proof.reason_code === 'PREMIUM_WEAR') labels['9_to_9.5plus'] = '9 → CGC 10 Gem Mint';
  if (typeof lane === 'string' && lane.trim()) out.push('Upgrade ' + (labels[lane] || lane.replace(/_/g, ' ')));
  if (typeof it.target_grade === 'string' && it.target_grade.trim()) out.push('Target ' + it.target_grade + (it.proof && it.proof.cutoff ? ' (>' + it.proof.cutoff + ')' : ''));
  if (c && Array.isArray(c.ballots) && c.ballots.length) {
    var pass = c.ballots.filter(function(v){ return v.verdict === 'PASS'; }).length;
    out.push(check && it.proof.reason_code === 'PREMIUM_WEAR' ? 'HOLD · Premium wear' : pass + '/' + c.ballots.length + ' PASS');
    c = null;
  }
  if (c && typeof c === 'object') c = c.verdict || c.status || c.summary || c.decision;
  if ((typeof c === 'string' && c.trim()) || typeof c === 'number') out.push('Consensus ' + c);
  if (check && check.caution) out.push(check.caution);
  return out.length ? '<div class="proof-extra">' + out.map(esc).join(' · ') + '</div>' : '';
}
function ebtns(it){
  var lk = it.link && it.link.href;
  return '<div class="ebtns">' +
    (lk ? '<a class="ebtn" href="' + esc(lk) + '" target="_blank" rel="noopener">Listing Link</a>' : '') +
    '<a class="ebtn" href="' + esc(altQuery(it)) + '" target="_blank" rel="noopener">Alt Sold</a>' +
    gradeAction(it) + (it.kind === 'tag' ? '<span class="ebnote">TAG listing grade</span>' : '') + '</div>';
}
function bidDate(it){
  if (it.kind !== 'tag') return it.g && it.g.date || '22 Dec';
  return it.seen ? it.seen.toLocaleDateString('en-GB', {timeZone:'Asia/Bangkok', day:'numeric', month:'short'}) : 'date unavailable';
}
function amount(it, value){
  if ((it.kind !== 'tag' && it.kind !== 'site') || Number.isInteger(value)) return money(value);
  return value.toLocaleString('en-US', {style:'currency', currency:'USD'});
}
function psaSalesHtml(it){
  var entries = PSA_LEVELS.map(function(level){
    var sale = it.psaSales[level], basis = level === it.psaBasis;
    var label = 'PSA ' + level + (basis ? ' <span class="psa-star" aria-label="Suggested max basis">★</span>' : '');
    if (basis && sale && it.avgInfo && it.avgInfo.label) label += ' <span class="psa-avg">' + esc(it.avgInfo.label) + '</span>';
    var value = '<span class="psa-missing">No Alt sale</span>';
    if (sale) {
      var date = sale.d.split('-'), stamp = +date[2] + ' ' + MON[+date[1] - 1] + ' ' + date[0];
      value = '<b class="psa-amount">' + amount(it, sale.p) + '</b><time datetime="' + sale.d + '">' + stamp + '</time>';
    }
    return '<div class="psa-row' + (basis ? ' psa-basis' : '') + '" data-psa="' + level + '">' +
      '<span class="psa-level">' + label + '</span>' + value + '</div>';
  });
  return '<div class="psa-sales"><div class="psa-head">Alt sold</div>' + entries.join('') + '</div>';
}
function face(it){
  var l = A.left(it.close), ks = KS[it.id], on = ks === 'keep';
  var gr = it.grade || ((/\b(PSA|TAG|CGC|BGS) ?[\d.]+/i.exec(it.title) || [])[0]) || '';
  var badge = esc(gradeLabel(it));
  var name = it.kind === 'tag' ? it.title.replace(/^TAG ?[\d.]+\s*[-–:]?\s*/i, '') : it.title.replace(/\s*\bNM-MT\b/i, '');
  var bidTxt = it.bid != null ? amount(it, it.bid) : 'n/a', altTxt = it.alt ? amount(it, it.alt) : it.kind === 'tag' ? 'none' : '—';
  var soldLabel = 'Alt sold', panel = it.kind === 'tag' ? psaSalesHtml(it) : '';
  var over = it.maxBid != null && it.bid != null && it.bid > it.maxBid;
  var maxTxt = it.maxBid != null ? '~' + amount(it, it.maxBid) : it.kind === 'tag' ? 'none' : '—';
  var ends = endTxt(it.close);
  var fl = flags(it).map(function(x){ return '<span class="tag ' + x[1] + '">' + esc(x[0]) + '</span>'; }).join('');
  var kb = '<button type="button" class="kstar' + (on ? ' on' : '') + '" data-keep="' + esc(it.id) + '" aria-pressed="' + on + '" aria-label="Must bid" title="Must bid">' + STAR + '</button>';
  var lotA = it.link && it.link.href ? '<a href="' + esc(it.link.href) + '" target="_blank" rel="noopener">' + (it.lot ? 'Lot ' + esc(it.lot) : esc(it.site || '') + ' lot') + ' ↗</a>' : '';
  var links = '<span class="mlinks"><a href="' + esc(altQuery(it)) + '" target="_blank" rel="noopener">Alt sold ↗</a>' + lotA + '</span>';
  var asof = bidDate(it);
  if (H.layout === 'list') {
    var typ = it.typeK === 'buynow' ? 'Buy it now' : 'Auction';
    return '<article class="erow' + (on ? ' kept' : '') + '" data-open="' + esc(it.id) + '"><div class="eph">' + photoHtml(it) + (gr ? '<span class="mgr">' + esc(gr) + '</span>' : '') + '</div>' +
      '<div class="ebd"><div class="etop"><span class="enm">' + esc(name) + '</span>' + kb + '</div>' +
      '<div class="esub"><span class="mbadge' + (it.provisional ? ' partial-score' : '') + (hasProof(it) ? ' proof-badge' : '') + (!it.provisional && (it.score >= 920 || it.tagGrade >= 9) ? ' g' : '') + '">' + badge + '</span>' + (it.score != null || isCx(it) || it.kind === 'tag' ? '<span class="emeth">' + esc(it.method) + '</span>' : '') + tileGradeSummary(it) + '<span>' + esc([it.site, typ].filter(Boolean).join(' · ')) + '</span></div>' +
      '<div class="eprice"><b>' + bidTxt + '</b><span>' + (it.typeK === 'buynow' ? 'asking price, ' : 'current bid, ') + asof + '</span></div>' +
      (panel || '<div class="ealt">' + soldLabel + ' <b>' + altTxt + '</b>' + (function(){ var s = lastSale(it); return s.txt ? ' <span class="edate' + (s.none ? ' none' : '') + '">' + esc(s.txt) + '</span>' : ''; })() + '</div>') +
      '<span class="msug' + (over ? ' over' : '') + '">Suggested max ' + maxTxt + '</span>' +
      (l ? '<div class="eleft' + (l.c === 'soon' ? ' soon' : '') + '">' + esc(l.t) + (ends ? ' · ' + esc(ends) : '') + '</div>' : '') +
      ebtns(it) + (fl ? '<div class="hfl">' + fl + '</div>' : '') + '</div></article>';
  }
  if (H.layout === 'oldlist') {
    return '<article class="lrow' + (on ? ' kept' : '') + '" data-open="' + esc(it.id) + '"><div class="mth">' + photoHtml(it) + (gr ? '<span class="mgr">' + esc(gr) + '</span>' : '') + '</div>' +
      '<div class="mmid"><span class="mnm">' + esc(name) + '</span>' +
      '<span class="mln"><span class="mbadge' + (it.provisional ? ' partial-score' : '') + (hasProof(it) ? ' proof-badge' : '') + (!it.provisional && (it.score >= 920 || it.tagGrade >= 9) ? ' g' : '') + '">' + badge + '</span>' + (it.score != null || isCx(it) || it.kind === 'tag' ? '<span class="emeth">' + esc(it.method) + '</span>' : '') + '<span class="msub">' + (l ? esc(l.t) : '') + (it.site ? ' · ' + esc(it.site) : '') + '</span></span>' +
      (panel ? panel + '<span class="mmax' + (over ? ' loss' : '') + '">Max <b>' + maxTxt + '</b></span>' :
        '<span class="malt">' + soldLabel + ' <b>' + altTxt + '</b> · <span class="mmax' + (over ? ' loss' : '') + '">Max <b>' + maxTxt + '</b></span></span>') +
      (fl ? '<span class="hfl">' + fl + '</span>' : '') + links + '</div>' +
      '<div class="mright"><span class="mcap">' + (it.typeK === 'buynow' ? 'ASKING PRICE' : 'CURRENT BID') + '</span><b class="mbid">' + bidTxt + '</b><span class="masof">' + asof + '</span>' + kb + '</div></article>';
  }
  return '<article class="mc' + (on ? ' kept' : '') + '" data-open="' + esc(it.id) + '"><div class="mph">' + photoHtml(it) +
    (gr ? '<span class="mgr">' + esc(gr) + '</span>' : '') + kb + (l ? '<span class="mleft ' + l.c + '">' + esc(l.t) + '</span>' : '') + '</div>' +
    '<div class="mnm">' + esc(name) + '</div>' +
    '<div class="mln"><span class="mbadge' + (it.provisional ? ' partial-score' : '') + (hasProof(it) ? ' proof-badge' : '') + (!it.provisional && (it.score >= 920 || it.tagGrade >= 9) ? ' g' : '') + '">' + badge + '</span><span class="msub">' + [it.site, ends].filter(Boolean).map(esc).join(' · ') + '</span></div>' + (it.score != null || isCx(it) || it.kind === 'tag' ? '<div class="emeth">' + esc(it.method) + '</div>' : '') + tileGradeSummary(it) +
    '<div class="mnums"><div><span class="mcap">' + (it.typeK === 'buynow' ? 'ASKING PRICE' : 'CURRENT BID') + '</span><b>' + bidTxt + '</b></div>' +
      (panel ? '' : '<div class="r"><span class="mcap">' + soldLabel.toUpperCase() + '</span><b>' + altTxt + '</b></div>') + '</div>' + panel +
    '<span class="msug' + (panel ? ' tag-suggestion' : '') + (over ? ' over' : '') + '">Suggested max ' + maxTxt + '</span>' +
    (fl ? '<div class="hfl">' + fl + '</div>' : '') + links + gradeAction(it) + '</article>';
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
  if (!cnt('lot257')) srcs = srcs.filter(function(s){ return s[0] !== 'lot257'; });
  if (!cnt('tag')) { srcs = srcs.filter(function(s){ return s[0] !== 'tag'; }); srcs[0] = ['ALL','All']; }
  var h = '<div class="hbar">' + srcs.map(function(s){ return '<button class="pill" type="button" data-hsrc="' + s[0] + '" aria-pressed="' + (H.src === s[0]) + '">' + s[1] + '<span class="c">' + cnt(s[0]) + '</span></button>'; }).join('') + '</div>';
  var base = H.items.filter(function(it){ return matchX(it, '__none__'); });
  h += '<div class="hchips" role="group" aria-label="Quick picks">' + CHIPS.map(function(c){ var n = H.items.filter(function(it){ return matchX(it, c[0]) && c[2](it); }).length; return '<button class="chip" type="button" data-chip="' + c[0] + '" aria-pressed="' + chipOn(c[0]) + '">' + c[1] + '<span class="c">' + n + '</span></button>'; }).join('') + '</div>';
  h += '<div class="sumline erl"><span class="sumtx"><b class="rn">' + arr.length + '</b> result' + (arr.length === 1 ? '' : 's') + (function(){ if (!chipOn('w200')) return ''; var n = H.items.filter(function(it){ return matchX(it, 'w200') && !worth200(it); }).length; return n ? ' <span class="hid200">· ' + n + ' under $200 hidden</span>' : ''; })() + (activeCount() ? ' <button type="button" class="lnk" id="hclr2">Clear all filters</button>' : '') + '</span><span class="sright"><span class="sortlab">Sort:</span>' + sortSel() + '<span class="lay" role="group" aria-label="Layout">' +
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
  var tag = kept.find(function(it){ return it.kind === 'tag'; });
  var dates = tag ? 'Gempire ' + bidDate(tag) : '22 Dec';
  if (tag && kept.some(function(it){ return it.kind !== 'tag'; })) dates += ', other bids 22 Dec';
  var h = '<p class="asof">Your Must bid list stays saved on this phone. Bids as of ' + dates + '; max bid = ' + H.pct + '% of Alt last sold.</p>';
  if (!kept.length) { $('#main').innerHTML = h + '<div class="empty">No Must bid cards yet. Tap ☆ on a card in Hunt.</div>'; return; }
  var tot = kept.reduce(function(s, it){ return s + (it.bid || 0); }, 0), totMax = kept.reduce(function(s, it){ return s + (it.maxBid || 0); }, 0);
  var priced = kept.filter(function(it){ return it.maxBid != null; }).length;
  var total = priced || !tag ? 'Max bids add up to ' + amount(tag || kept[0], totMax) : 'No matched sales for a maximum';
  if (tag && priced && priced < kept.length) total += ' (' + priced + ' of ' + kept.length + ' priced)';
  h += '<div class="mt"><div class="tile"><span class="l">Must bid</span><span class="n">' + kept.length + '</span><span class="x">Saved on this phone</span></div><div class="tile"><span class="l">Bids now / max total</span><span class="n">' + amount(tag || kept[0], tot) + '</span><span class="x">' + total + '</span></div></div>';
  h += '<div class="sumline"><span class="sumtx">' + kept.length + (kept.length === 1 ? ' card · ' : ' cards · ') + sortSel() + '</span></div>';
  h += '<div class="cmpwrap"><table class="cmp"><thead><tr><th>Card</th><th>Score</th><th>Spread</th><th>Bid</th><th>Max</th><th>Alt last</th><th>Closes</th><th></th></tr></thead><tbody>' + sorted(kept).map(function(it){
    var l = A.left(it.close);
    return '<tr data-open="' + esc(it.id) + '"><td class="c1"><div class="cimg">' + photoHtml(it) + '</div><span>' + esc(it.title) + '</span></td><td data-l="Score"><b>' + (it.kind === 'tag' ? esc(it.grade) : it.provisional ? esc(it.score.toFixed(1) + ' · provisional (partial view)') : it.score != null ? sc(it.score) : hasProof(it) ? 'Unscored' : 'n/s') + '</b></td><td data-l="Spread">' + (it.spread != null ? Math.round(it.spread) : 'n/a') + '</td><td data-l="Bid">' + (it.bid != null ? amount(it, it.bid) : 'n/a') + '</td><td data-l="Max bid" class="' + (it.maxBid != null && it.bid > it.maxBid ? 'loss' : 'gain') + '">' + (it.maxBid != null ? amount(it, it.maxBid) : it.kind === 'tag' ? 'none' : '—') + '</td>' + (it.kind === 'tag' ? '<td class="psa-cell">' + psaSalesHtml(it) : '<td data-l="Alt last">' + (it.alt ? amount(it, it.alt) : 'none')) + '</td><td data-l="Closes">' + (l ? esc(l.t) : '') + '</td><td class="x"><button type="button" class="sbtn" data-keep="' + esc(it.id) + '" aria-label="Remove">✕</button></td></tr>';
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
(function(){
  var st = document.createElement('style');
  st.textContent =
    '.cmp .cimg img.tag-photo,.tag-photo{object-fit:contain}' +
    '.psa-sales{width:100%;max-width:360px;min-width:0;container-type:inline-size;color:var(--ink2);font-size:12.5px;line-height:1.35;font-variant-numeric:tabular-nums}' +
    '.psa-head{font-weight:650;margin-bottom:2px;color:var(--ink2)}' +
    '.psa-row{display:grid;grid-template-columns:auto 1fr 6em;align-items:baseline;gap:0 4px;padding:3px 5px;border-radius:5px;white-space:nowrap}' +
    '.psa-row time,.psa-amount,.psa-missing{text-align:right}.psa-amount{min-width:0;white-space:normal;overflow-wrap:anywhere}' +
    '.psa-row time{font-size:.93em}.psa-amount{color:var(--ink)}.psa-missing{grid-column:2/-1}' +
    '.psa-basis{background:var(--soft);color:var(--pri-ink);font-weight:650}.psa-basis .psa-amount,.psa-star{color:var(--pri)}.psa-avg{display:block;font-size:.86em;font-weight:650;white-space:normal;line-height:1.2}' +
    '.cmp td.psa-cell{min-width:222px}.hgrid.l3 .msug.tag-suggestion{display:block}' +
    '@media(max-width:700px){.cmp td.psa-cell{min-width:0;grid-column:1/-1}}' +
    '@media(min-width:1000px){.ebd .psa-sales{font-size:14px}}' +
    '@container(max-width:224px){.psa-row{font-size:12px;gap:0 3px;padding:3px}}' +
    '@container(max-width:197px){.psa-row{grid-template-columns:auto 1fr}.psa-row time{grid-column:1/-1}}' +
    '@container(max-width:145px){.psa-row{font-size:10.5px;gap:0 2px;padding:3px 2px}.psa-level{letter-spacing:-.2px}}';

  document.head.appendChild(st);
})();
function applyGimg(M){
  var cards = (M && M.cards) || {};
  var up = function(u){ return u && !/^(https?:|data:|\/|\.\.\/)/.test(u) ? '../' + u : u; };
  H.items.forEach(function(it){
    if (it.kind === 'tag') return;
    var g = cards[it.id] || (it.lot ? cards[it.lot] || cards['lot-' + it.lot] : null); bindGrade(it, g); if (!g) return;
    var sp = {}; Object.keys(g.spots || {}).forEach(function(k){ var s = g.spots[k] || {}; sp[k] = {st:s.verdict || '', src:up(s.src), full:up(s.full || s.src), why:s.why || '', charged:!!s.charged, pts:s.pts}; });
    it.gimg = {cf:up(g.centering_front), cb:up(g.centering_back), flr:g.front_lr, ftb:g.front_tb, blr:g.back_lr, btb:g.back_tb, cpf:g.cpf, cpb:g.cpb, ded:g.deductions || {}, note:g.note || '', sf:up(g.surface_front), sb:up(g.surface_back), chg:g.charges || [], gscore:g.score, mode:g.mode, fwl:g.fwl, bwst:g.bwst, spots:sp};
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
(function(){
  var style = document.createElement('style');
  style.textContent = [
    '@media(max-width:480px){.hgrid .erow .ealt{white-space:normal}.hgrid .erow .edate{display:inline-block;max-width:100%;white-space:normal}}',
    '.hgrid .mbadge.proof-badge{max-width:100%;white-space:normal;overflow-wrap:anywhere;line-height:1.45}',
    '.hgrid .mc .proof-go{min-height:40px;border:1px solid var(--pri);color:var(--pri-ink);background:var(--bg);border-radius:9px;font-weight:600;line-height:1.3;padding:7px 4px;max-width:100%;white-space:normal;font-size:12px}',
    '.hgrid .proof-extra,#dsheet .proof-extra{color:var(--ink2);font-size:12px;line-height:1.45;overflow-wrap:anywhere}',
    '#dsheet .grade-paper{font-size:14px;line-height:1.5;overflow-wrap:anywhere;color:var(--ink);font-variant-numeric:tabular-nums}',
    '#dsheet .grade-paper h3{font-size:16px;font-weight:700;color:var(--ink);margin:20px 0 6px;padding-top:13px;border-top:1px solid var(--line)}',
    '#dsheet .grade-paper p,#dsheet .grade-decision p{margin:6px 0;line-height:1.5}',
    '#dsheet .grade-decision{font-size:14px;overflow-wrap:anywhere;margin:10px 0;padding:8px 12px;border-left:3px solid var(--pri);background:var(--soft);border-radius:0 10px 10px 0}',
    '#dsheet .grade-paper dl{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px 10px;margin:10px 0 0}',
    '#dsheet .grade-paper dd{margin:0;text-align:right;font-weight:650}',
    '#dsheet .grade-paper .proof-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px 10px;margin:12px 0}',
    '#dsheet .grade-paper figure{display:block;margin:0;min-width:0}',
    '#dsheet .grade-paper figcaption{font-size:13px;line-height:1.45;text-align:left;margin:6px 0 0}',
    '#dsheet .grade-paper figcaption b,#dsheet .grade-paper figcaption span{display:block}',
    '#dsheet .grade-paper .proof-picture{display:flex;align-items:center;justify-content:center;width:100%;aspect-ratio:1;border-radius:9px;overflow:hidden;background:var(--bg2);text-align:center;color:var(--ink2);font-size:13px}',
    '#dsheet .grade-paper .proof-wide .proof-picture{aspect-ratio:4/5}',
    '#dsheet .grade-paper img{display:block;width:100%;height:100%;object-fit:contain}',
    '#dsheet .grade-paper .cc-check .proof-picture{aspect-ratio:auto}#dsheet .grade-paper .cc-check img{height:auto}',
    '#dsheet .grade-paper .proof-small{color:var(--ink2);font-size:12.5px}',
    '#dsheet .grade-paper .proof-points{font-weight:650;color:var(--pri-ink)}',
    '#dsheet .grade-paper .proof-zones{margin-top:8px;line-height:1.7}',
    '#dsheet .proof-failed{display:grid;place-items:center;background:var(--bg2);border-radius:9px;padding:12px;color:var(--ink2);font-size:13px}',
    '@media(max-width:350px){#dsheet .grade-paper .proof-wide{grid-template-columns:1fr}}',
    '@media(min-width:750px){#dsheet .grade-paper .proof-grid:not(.proof-wide){grid-template-columns:repeat(auto-fit,minmax(120px,1fr))}}'
  ].join('');
  document.head.appendChild(style);
})();
document.addEventListener('error', function(e){
  var img = e.target;
  if (!img || !img.matches || !img.matches('#dsheet .grade-paper img, #dsheet .dph button[data-zoom] img:not(.tag-photo)')) return;
  var control = img.closest('a,button');
  if (!control) return;
  var msg = document.createElement('span');
  msg.className = control.classList.contains('proof-picture') ? 'proof-picture' : 'proof-failed';
  msg.textContent = 'Image unavailable';
  control.replaceWith(msg);
}, true);
function gradeDecision(it){
  var p = it.proof || {}, g = it.g || {};
  var reason = g.verdict === 'PASS' ? p.pass_reason : g.verdict === 'HOLD' ? p.hold_reason : '';
  var lines = [reason, p.review_note].filter(function(t, i, a){ return typeof t === 'string' && t.trim() && a.indexOf(t) === i; });
  if (!lines.length && g.note && !/conservative|cross-check|capped|score cap/i.test(g.note)) lines.push(g.note);
  if (!lines.length && p.verdict === 'PASS') lines.push('Legacy PASS · The original review includes part findings but no separate decision or second-pass notes.');
  if (!lines.length) return '';
  return '<div class="grade-decision">' + lines.map(function(t, i){
    return '<p>' + (i === 0 && reason ? '<b>Why ' + esc(g.verdict) + '</b> · ' : '') + esc(t) + '</p>';
  }).join('') + '</div>';
}
function subsHtml(it){
  var p = it.proof || {}, gi = it.gimg || {}, g = it.g || {};
  var sm = spotMap(it), inspect = p.inspection || {}, charges = gi.chg || [];
  var deductions = p.deductions || gi.ded || g.deductions || {}, graded = it.score != null;
  var sides = [['F','Front'],['B','Back']], corners = ['TL','TR','BL','BR'], edges = ['T','B','L','R'];
  var names = {TL:'top left',TR:'top right',BL:'bottom left',BR:'bottom right',T:'top',B:'bottom',L:'left',R:'right'};
  var sub = {};
  String(it.subs || '').split(' | ').forEach(function(s){
    var parts = /^(CNTR|CRNR|EDGE|SURF)\s+(.+)$/.exec(s);
    if (parts) sub[parts[1]] = parts[2];
  });
  function line(t, cls){
    return typeof t === 'string' && t.trim() ? '<p' + (cls ? ' class="' + cls + '"' : '') + '>' + esc(t) + '</p>' : '';
  }
  function pts(n){
    n = gradeNum(n);
    return n == null ? 'Not recorded' : (n ? '−' + Math.abs(n) : '0') + ' pts';
  }
  function points(key, fallback){
    var v = deductions[key];
    if (v == null && (key === 'front_center' || key === 'back_center')) v = deductions[key + 'ing'];
    return !graded ? null : gradeNum(v == null ? fallback : v);
  }
  function spotTotal(pos){
    var sum = 0;
    for (var side of sides) for (var q of pos) {
      var spot = sm[side[0] + '-' + q];
      if (!spot || gradeNum(spot.pts) == null) return null;
      sum += Math.abs(Number(spot.pts));
    }
    return sum;
  }
  function picture(src, label, caption){
    var media = src && /^(?:\.\.\/|\.\/|\/(?!\/)|https:\/\/)/i.test(src)
      ? '<a class="proof-picture" href="' + esc(src) + '" target="_blank" rel="noopener" aria-label="Open ' + esc(label) + '"><img src="' + esc(src) + '" alt="' + esc(label) + '" decoding="async"></a>'
      : '<span class="proof-picture">Image unavailable</span>';
    return '<figure>' + media + '<figcaption><b>' + esc(label) + '</b>' + caption + '</figcaption></figure>';
  }
  function ratio(face, axis){
    var raw = gi[face === 'F' ? (axis === 'lr' ? 'flr' : 'ftb') : (axis === 'lr' ? 'blr' : 'btb')];
    var center = p[face === 'F' ? 'front_centering' : 'back_centering'] || {};
    var pair = axis === 'lr' ? [center.left_pct,center.right_pct] : [center.top_pct,center.bottom_pct];
    if (typeof raw === 'string' && raw.trim()) return raw;
    return pair.every(function(v){ return gradeNum(v) != null; }) ? pair.join('/') : 'not measured';
  }
  function spotGrid(pos, kind){
    var html = '<div class="proof-grid">';
    sides.forEach(function(side){
      pos.forEach(function(q){
        var key = side[0] + '-' + q, sp = sm[key] || {};
        var flag = (inspect[kind] || {})[side[0] + q];
        var reading = {'0':'No visible signal','1':'Minor wear signal','2':'Clear wear or stronger signal','?':'Uncheckable'};
        var verdict = sp.st || reading[flag] || 'No verdict recorded';
        var extra = sp.why && sp.why !== verdict ? '<span class="proof-small">' + esc(sp.why) + '</span>' : '';
        var cap = '<span>' + esc(verdict) + '</span>' + extra + '<span class="proof-points">' + pts(sp.pts) + '</span>';
        html += picture(sp.full || sp.src, side[1] + ' ' + names[q] + (kind === 'edges' ? ' edge' : ' corner'), cap);
      });
    });
    return html + '</div>';
  }
  var surfaceTotal = gi.sf || gi.sb || charges.length ? charges.reduce(function(t,c){return t + Math.abs(gradeNum(c.pts) || 0);},0) : null;
  var costs = [
    ['Front centering',points('front_center',gi.cpf)],['Back centering',points('back_center',gi.cpb)],
    ['Corners',points('corners',spotTotal(corners))],['Edges',points('edges',spotTotal(edges))],
    ['Surface',points('surface',surfaceTotal)]
  ];
  if (gradeNum(deductions.uncertainty) != null) costs.push(['Visibility reserve',points('uncertainty')]);
  var panel = it.consensus && it.consensus.policy;
  var panelScored = graded && (p.locked_representative || (panel && panel.mode === 'frozen_panel'));
  if (!panelScored && gradeNum(deductions.cap_adjustment)) costs.push(['Score cap adjustment',points('cap_adjustment')]);
  if (gradeNum(deductions.rounding_adjustment)) costs.push(['Rounding adjustment',points('rounding_adjustment'),true]);
  var h = '<div class="grade-paper"><h3>' + (it.provisional ? 'Codex 1 visible-only score' : isCx(it) ? 'Conservative score' : 'Recorded score') + ' · ' + esc(gradeLabel(it)) + '</h3>';
  h += gradeExtras(it);
  if (it.provisional) h += line('Provisional (partial view): the visible-only score from the representative Codex 1 review. Some areas could not be checked, so there is no full score and the card remains on HOLD.', 'proof-small');
  else if (panelScored) h += line('The lowest uncapped score from three graders sets the panel score. The deductions below describe the representative review.', 'proof-small');
  if (typeof g.how === 'string') h += line(g.how,'proof-small');
  if (it.provisional) h += '';
  else if (graded) h += '<dl>' + costs.map(function(row){
    var display = row[2] ? (row[1] > 0 ? '−' : '+') + Math.abs(row[1]) + ' pts' : pts(row[1]);
    return '<dt>' + row[0] + '</dt><dd>' + display + '</dd>';
  }).join('') + '</dl>';
  else h += '<p>Unscored. The inspection notes are available below.</p>';
  var c = it.consensus;
  if (c && Array.isArray(c.ballots) && c.ballots.length) {
    h += '<h3>Grader consensus · ' + esc(c.verdict || '') + '</h3><dl>';
    c.ballots.forEach(function(b){
      var vote = graded ? gradeNum(panelScored && b.uncapped_score !== undefined ? b.uncapped_score : b.score) : null;
      h += '<dt class="grader-ballot">Grader ' + esc(String(b.reader)) + '</dt><dd>' + esc(String(b.verdict)) + ' · ' + esc(it.provisional ? (gradeNum(b.visible_score) == null ? 'Unscored' : gradeNum(b.visible_score).toFixed(1) + ' · provisional (partial view)') : vote == null ? 'Unscored' : String(vote)) + '</dd>';
    });
    h += '</dl>';
    if (c.rule === 'UNANIMOUS_PASS_DROP_VETO') h += line('A pass requires all three votes. Any DROP rules out the card.','proof-small');
  }
  h += '<h3>Centering</h3>' + line(p.centering_notes || sub.CNTR || it.cmeas || gi.note);
  h += '<div class="proof-grid proof-wide">' + sides.map(function(side,i){
    var face = side[0], caption = '<span>L/R ' + esc(ratio(face,'lr')) + '</span><span>T/B ' + esc(ratio(face,'tb')) + '</span>';
    return picture(i === 0 ? gi.cf : gi.cb,side[1] + ' centering',caption + '<span class="proof-points">' + pts(costs[i][1]) + '</span>');
  }).join('') + '</div>';
  h += '<h3>Corners · 8 checks</h3>' + line(p.corner_findings || sub.CRNR) + spotGrid(corners,'corners');
  h += '<h3>Edges · 8 checks</h3>' + line(p.edge_findings || sub.EDGE) + spotGrid(edges,'edges');
  h += '<h3>Surface</h3>' + line(p.surface_findings || sub.SURF);
  h += '<div class="proof-grid proof-wide">' + sides.map(function(side,i){
    var face = side[1].toLowerCase();
    var findings = charges.filter(function(c){ return String(c.face || '').toLowerCase() === face; });
    var cap = findings.map(function(c){
      return '<span>' + esc(c.what || c.rule || 'Surface mark') + ' · ' + pts(c.pts) + '</span>';
    }).join('');
    if (!findings.length && (i === 0 ? gi.sf : gi.sb)) cap += '<span>No separate charge recorded</span>';
    var zones = [], surface = inspect.surface || {};
    for (var n = 1; n <= 9; n++) {
      var v = surface[side[0] + 'Z' + n];
      if (v == null) continue;
      zones.push('Z' + n + ' ' + ({'0':'clear','1':'minor signal','2':'strong signal','?':'unclear'}[v] || v));
    }
    if (zones.length) cap += '<span class="proof-small proof-zones">' + esc(zones.join(' · ')) + '</span>';
    return picture(i === 0 ? gi.sf : gi.sb,side[1] + ' surface',cap);
  }).join('') + '</div>';
  if (p.codex_overlays) {
    h += '<h3>Codex 1 corner/edge overlay</h3>';
    h += '<div class="proof-grid proof-wide">' + picture('../' + p.codex_overlays.front, 'Codex 1 front overlay', '') + picture('../' + p.codex_overlays.back, 'Codex 1 back overlay', '') + '</div>';
  }
  var v18 = p.surface_v18;
  if (v18) {
    h += '<h3>Claude Code v18 surface check</h3>';
    h += '<div class="proof-grid proof-wide v18">' + ['front','back'].map(function(side){
      return picture(v18[side] ? '../' + v18[side] : '', side === 'front' ? 'Front · v18' : 'Back · v18', '');
    }).join('') + '</div>';
    if (Array.isArray(v18.notes)) v18.notes.forEach(function(text){ h += line(text); });
  }
  if (p.surface_v18 && p.surface_v18.visual_back_mark) { h += '<h3>Claude Code visual surface check (advisory)</h3><div class="proof-grid proof-wide">' + picture('../' + p.surface_v18.visual_back_mark, 'Claude Code back surface mark', '') + '</div>'; }
  var cc = p.cc_corner_edge || (g.proof && g.proof.cc_corner_edge);
  if (cc && /^images\/howimg\/[a-f0-9]{8}\/cc_corner_edge\.webp$/.test(cc.overlay)) {
    h += '<section class="cc-check"><h3>CC Corner/Edge Check</h3>';
    h += picture('../' + cc.overlay, 'Corner and edge details', ' &middot; Open full image');
    if (Array.isArray(cc.notes)) cc.notes.forEach(function(text){ h += line(text); });
    h += '</section>';
  }
  if (Array.isArray(p.partial_sites) && p.partial_sites.length) h += line('Limited visibility · ' + p.partial_sites.join(', '));
  var notes = p.deep_second_pass_notes;
  if (typeof notes === 'string') notes = [notes];
  if (Array.isArray(notes) && notes.length) h += '<h3>8× review notes</h3>' + notes.map(function(t){return line(t);}).join('');
  return h + '</div>';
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
  h += '<div class="dscore"><span class="k">' + (it.provisional ? 'Codex 1 visible-only score' : isCx(it) ? 'Conservative score' : 'Our grade') + '</span> <b>' + esc(gradeLabel(it)) + '</b></div>';
  h += gradeExtras(it);
  if (hasProof(it)) {
    h += '<details class="how"><summary>How we graded <span>▸</span></summary><div>' + gradeDecision(it) + subsHtml(it) + '</div></details>';
  } else if (it.ng) h += '<p class="dsubs">' + esc(it.ng) + '</p>';
  if (it.expected) h += '<p class="dline"><b>Expected regrade:</b> ' + esc(it.expected) + '</p>';
  if (!hasProof(it) && it.cmeas) h += '<div class="blk cbox"><b>Centering</b> ' + esc(it.cmeas) + '</div>';
  if (it.grade) h += '<p class="dline"><b>Current grade</b> ' + esc(it.grade) + '</p>';
  var altl = it.alt ? (it.bid != null ? A.ratio(it.bid / it.alt) + ' last sold ' : 'Last sold ') + money(it.alt) + ' PSA 8' + (it.altDate ? ' (' + fmtDate(it.altDate) + ')' : '') + ' · Alt' : 'No Alt sale on file';
  if (it.kind === 'site' && !it.lot && it.altLine) altl = it.altLine;
  h += '<div class="kv"><div class="tile"><span class="l">' + (it.typeK === 'buynow' ? 'Asking price' : 'Current bid') + (it.kind === 'lot' || it.lot ? ' (14 Dec)' : '') + '</span><span class="n">' + (it.bid != null ? money(it.bid) : 'Not on file') + (it.bids != null ? ' <small>· ' + esc(it.bids) + ' bid' + (+it.bids === 1 ? '' : 's') + '</small>' : '') + '</span><span class="x">' + esc(altl) + (it.doubt && it.altNote ? ' · ' + esc(it.altNote) : '') + '</span></div>' +
    '<div class="tile"><span class="l">Closes</span><span class="n"' + (l && l.c === 'soon' ? ' style="color:var(--loss)"' : '') + '>' + (l ? esc(l.t) : 'See listing') + '</span><span class="x">' + esc(it.close && it.kind === 'site' && !it.lot ? A.fmtClose(it.close) + ' Bangkok' : it.closeText || '') + '</span></div></div>';
  h += '<div class="kv"><div class="tile"><span class="l">Max bid (' + H.pct + '% of last sold)</span><span class="n ' + (it.maxBid != null && it.bid > it.maxBid ? 'loss' : 'gain') + '">' + (it.maxBid != null ? amount(it, it.maxBid) : '—') + '</span><span class="x">' + (it.maxBid != null && it.bid != null ? (it.bid > it.maxBid ? 'Bid is already over' : money(it.maxBid - it.bid) + ' room left') : noSaleText(it, 'No Alt sale to base it on')) + '</span></div><div class="tile"><span class="l">Alt sales on file</span><span class="n">' + (it.nSales != null ? it.nSales : 'Not counted') + '</span><span class="x">' + esc(it.altNote || '') + '</span></div></div>';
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
  var h = it.imgs.length
    ? '<div class="dph one"><button type="button" data-zoom="0" aria-label="Zoom photo">' + tagPhoto(it.imgs[0], true) + '</button></div>'
    : '<div class="dph none">' + photoHtml(it) + '</div>';
  h += '<div class="d-tags"><span class="tag">' + esc(it.site) + '</span><span class="tag">Auction</span>' + (it.era ? '<span class="tag">' + esc(it.era) + '</span>' : '') + '<span class="tag">Gempire TAG</span></div>';
  h += '<h2 class="d-h">' + esc(it.title) + '</h2>';
  h += '<div class="dscore"><span class="k">Listing grade</span> <b>' + esc(it.grade) + '</b></div><p class="dline">Gempire lists this card as ' + esc(it.grade) + '. Suggested bids use ' + it.altBasis + ' sales.</p>';
  var fl = flags(it).map(function(x){ return '<span class="tag ' + x[1] + '">' + esc(x[0]) + '</span>'; }).join('');
  if (fl) h += '<div class="hfl" style="margin:8px 0">' + fl + '</div>';
  var snapshot = it.seen ? 'Gempire · ' + A.fmtClose(it.seen) + ' ICT' : 'Gempire';
  h += '<div class="kv"><div class="tile"><span class="l">Current bid</span><span class="n">' + (it.bid != null ? amount(it, it.bid) : 'Not on file') + (it.bids != null ? ' <small>· ' + esc(it.bids) + ' bid' + (+it.bids === 1 ? '' : 's') + '</small>' : '') + '</span><span class="x">' + esc(snapshot) + '</span></div>' +
    '<div class="tile"><span class="l">Closes</span><span class="n"' + (l && l.c === 'soon' ? ' style="color:var(--loss)"' : '') + '>' + (l ? esc(l.t) : 'See listing') + '</span><span class="x">' + esc(A.fmtClose(it.close)) + ' Bangkok</span></div></div>';
  var basis = it.altBasis;
  var avgLabel = it.avgInfo && it.avgInfo.label ? it.avgInfo.label : 'verified Alt sale';
  var note = it.alt ? H.pct + '% of the ' + avgLabel.replace(' · outlier excluded', '') + (it.avgInfo && it.avgInfo.label.indexOf('outlier') >= 0 ? ' (outlier excluded)' : '') + ' of verified Alt ' + basis + ' sales, before shipping' : 'No verified ' + basis + ' sale on Alt';
  if (it.alt && it.avgInfo && it.avgInfo.stale) note += ' · latest sale is over 90 days old';
  h += psaSalesHtml(it) + '<div class="kv"><div class="tile sugg" style="grid-column:1/-1"><span class="l">Suggested max bid</span><span class="n ' + (it.maxBid != null && it.bid > it.maxBid ? 'loss' : 'gain') + '">' + (it.maxBid != null ? amount(it, it.maxBid) : 'None') + '</span><span class="x">' + note + '</span></div></div>';

  h += '<div class="blk hist" id="dhist"><h3>Alt ' + basis + ' sales</h3>' + (it.comps.length ? '<p style="font-size:13px;margin:0 0 6px">Alt card: <b>' + esc(it.comps[0].t) + '</b> · ' + basis + '</p><table class="ctab"><tbody>' + it.comps.map(function(c, i){ var out = it.avgInfo && it.avgInfo.excluded && it.avgInfo.excluded[i]; return '<tr><td>' + esc(c.d) + '</td><td><b>' + amount(it, c.p) + '</b></td><td>' + esc(c.type) + (out ? ' · outlier excluded' : '') + '</td></tr>'; }).join('') + '</tbody></table>' : '<p>No verified Alt ' + basis + ' sale on file for this card.</p>') +
    '<p style="font-size:12px;color:var(--mut)">Use the PSA grade one below the TAG grade. Round half grades down.</p></div>';
  $('#dbody').innerHTML = h; $('#dbody').scrollTop = 0;
  $('#dfoot').innerHTML = '<a class="go red" href="' + esc(it.link.href) + '" target="_blank" rel="noopener">' + esc(it.link.text) + '</a><button class="sec2 outl" type="button" id="dhb">' + basis + ' sales</button>' +
    '<button class="sec2' + (ks === 'keep' ? ' on' : '') + '" type="button" data-keep="' + esc(it.id) + '" aria-pressed="' + (ks === 'keep') + '">★</button>';
  if (!dl.open) dl.showModal();
  H.open = it.id;
  if (push) history.pushState({sheet:'card', id:it.id}, '', '#' + A.S.tab + '/' + encodeURIComponent(it.id));
}
function zoom(it, k){
  var z = document.createElement('div'); z.className = 'zoom';
  z.innerHTML = '<div class="zs">' + it.imgs.slice(0, 2).map(function(i){
    return '<div class="zp">' + (it.kind === 'tag' ? tagPhoto(i, true) : '<img src="' + esc(i.full) + '" alt="' + esc(i.alt) + '">') + '</div>';
  }).join('') + '</div><div class="zbar"><span>Double-tap to zoom · swipe for ' + (it.imgs.length > 1 ? 'front / back' : 'more') + '</span><button class="ibtn" type="button" aria-label="Close">✕</button></div>';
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
function clearAll(){ H.lane = H.eraF = H.venue = H.typeF = H.gradeF = 'ALL'; H.minScore = 0; H.minAlt = 0; H.onlyPhoto = false; H.marks = 'all'; FXK.forEach(function(k){ H.fx[k] = []; }); H.chips = {}; H.tagFloor = false; H.limit = 40; H.page = 0; }
function refresh(focusSel){
  H.limit = 40; H.page = 0; save(); A.render();
  if ($('#fs').open) openFilters();
  if (focusSel) { var all = document.querySelectorAll(focusSel), el = null; for (var i = 0; i < all.length; i++) if (all[i].offsetParent) { el = all[i]; break; } if (el) el.focus({preventScroll:true}); }
}
document.addEventListener('toggle', function(e){ var g = e.target && e.target.getAttribute && e.target.getAttribute('data-g'); if (g) H.fxOpen[g] = e.target.open ? 1 : 0; }, true);
document.addEventListener('change', function(e){
  var t = e.target; if (!t) return;
  if (t.hasAttribute('data-fx')) { var k = t.getAttribute('data-fx'), v = t.value, a = H.fx[k], i = a.indexOf(v); if (t.checked && i < 0) a.push(v); if (!t.checked && i >= 0) a.splice(i, 1); refresh('[data-fx="' + k + '"][value="' + v.replace(/"/g, '\\"') + '"]'); }
  else if (t.hasAttribute('data-fxm')) { H.marks = t.checked ? 'must' : 'all'; refresh('[data-fxm]'); }
});
document.addEventListener('click', function(e){
  var c = e.target.closest && e.target.closest('[data-chip]');
  if (c) {
    var k = c.getAttribute('data-chip');
    if (k === 'w200' && H.src === 'tag') H.tagFloor = !H.tagFloor;
    else if (H.chips[k]) delete H.chips[k];
    else H.chips[k] = 1;
    refresh('[data-chip="' + k + '"]');
    return;
  }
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
  if ((t = e.target.closest('[data-how]'))) {
    var item = H.byId[t.getAttribute('data-how')];
    if (item && hasProof(item)) {
      openItem(item.id, true);
      var details = $('#dsheet details.how');
      if (details) {
        details.open = true;
        details.querySelector('summary').focus({preventScroll:true});
        details.scrollIntoView({block:'start'});
      }
    }
    return;
  }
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
      if (H.src === 'lot257' && !H.items.some(function(it){ return !!it.lot; })) H.src = 'ALL';
    });
  },
  render:function(tab){
    // The app renders every minute. Drop closed auctions from the feed and saved-list view.
    var now = Date.now();
    // Frank 21 Dec 2026: if a card expires, remove it. Any card/lot with a valid close time that has passed is hidden.
    H.items = H.items.filter(function(it){
      if (!(it.close && +it.close <= now)) return true;
      delete H.byId[it.id];
      return false;
    });
    $('#quick').classList.add('hide');
    if (tab === 'short') renderShort(); else renderHunt();
  },
  search:function(q){ H.q = q; H.limit = 40; H.page = 0; },
  openItem:openItem, openFilters:openFilters, has:function(id){ return !!H.byId[id]; },
  count:function(){ return H.items.filter(match).length; },
  _H:H
};
// On a cold cache the list pages can finish before this external script.
// The shell then has parsed cards but couldn't call HUNT.load yet.
if (A.S.data && !H.ready) {
  var notice = $('#toast');
  if (notice && notice.textContent === 'Could not refresh') notice.classList.remove('on');
  window.HUNT.load(A.S.data).then(function(){ A.render(); })
    .catch(function(){ A.toast('Could not refresh'); });
}
})();
