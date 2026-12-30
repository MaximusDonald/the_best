"use strict";
/* Analyse d'un joueur. Aucun serveur : les chiffres de chaque match sont prêts, la page additionne ceux de la période choisie. */
{
const { $, ech, fr, signe, pct, e, plat, POSTES, VOLETS, CLUB, COMP, courbe, bulle, json } = window.Outils;
const VIDE = "–", MINI = 450;
const PAYS = {"Albania":"Albanie", "Algeria":"Algérie", "Argentina":"Argentine", "Australia":"Australie", "Austria":"Autriche", "Belgium":"Belgique", "Benin":"Bénin", "Bolivia":"Bolivie", "Bosnia-Herzegovina":"Bosnie-Herzégovine", "Brazil":"Brésil", "Cabo Verde":"Cap-Vert", "Cameroon":"Cameroun", "Chile":"Chili", "Colombia":"Colombie", "Comoros":"Comores", "Congo DR":"RD Congo", "Croatia":"Croatie", "Czechia":"Tchéquie", "Denmark":"Danemark", "Ecuador":"Équateur", "Egypt":"Égypte", "England":"Angleterre", "Equatorial Guinea":"Guinée équatoriale", "Ethiopia":"Éthiopie", "Finland":"Finlande", "Gambia":"Gambie", "Georgia":"Géorgie", "Germany":"Allemagne", "Guinea":"Guinée", "Guinea-Bissau":"Guinée-Bissau", "Haiti":"Haïti", "Hungary":"Hongrie", "IR Iran":"Iran", "Iceland":"Islande", "Iraq":"Irak", "Italy":"Italie", "Jamaica":"Jamaïque", "Japan":"Japon", "Jordan":"Jordanie", "Korea Republic":"Corée du Sud", "Mauritania":"Mauritanie", "Mexico":"Mexique", "Morocco":"Maroc", "Namibia":"Namibie", "Netherlands":"Pays-Bas", "New Zealand":"Nouvelle-Zélande", "Nigeria":"Nigéria", "North Macedonia":"Macédoine du Nord", "Norway":"Norvège", "Peru":"Pérou", "Poland":"Pologne", "Romania":"Roumanie", "Russia":"Russie", "Saudi Arabia":"Arabie saoudite", "Scotland":"Écosse", "Senegal":"Sénégal", "Serbia":"Serbie", "Slovakia":"Slovaquie", "Slovenia":"Slovénie", "South Africa":"Afrique du Sud", "Spain":"Espagne", "Sudan":"Soudan", "Sweden":"Suède", "Switzerland":"Suisse", "Tanzania":"Tanzanie", "Tunisia":"Tunisie", "Türkiye":"Turquie", "Uganda":"Ouganda", "United States":"États-Unis", "Uzbekistan":"Ouzbékistan", "Wales":"Pays de Galles", "Zambia":"Zambie"};
const TOUR = { 1: "tour préliminaire", 2: "8e de finale", 3: "quart de finale", 4: "demi-finale", 5: "finale" };
const PLURIEL = { "Avant-centre": "avants-centres", "Ailier": "ailiers", "Milieu offensif": "milieux offensifs", "Milieu": "milieux", "Défenseur central": "défenseurs centraux", "Latéral": "latéraux" };
const FAMILLES = {
  "Devant le but": { buts: ["Buts hors penalty", 2, "par match"], xg: ["Buts attendus", 2, "par match"] },
  "Création": { decisives: ["Passes décisives", 2, "par match"], xa: ["Passes décisives attendues", 2, "par match"], passes_cles: ["Passes vers un tir", 1, "par match"], grosses_occasions: ["Grosses occasions créées", 2, "par match"] },
  "Faire avancer le jeu": { dernier_tiers: ["Ballons amenés dans les 30 derniers mètres", 1, "par match"], surface: ["Ballons amenés dans la surface", 1, "par match"], vers_avant: ["Passes réussies dans le camp adverse", 1, "par match"] },
  "Sûreté": { precision: ["Passes réussies", 0, "%"], conservation: ["Ballons gardés", 1, "%"] },
  "Défense": { recuperations: ["Récupérations", 1, "par match"], interceptions: ["Interceptions", 1, "par match"], tacles: ["Tacles gagnés", 1, "par match"], aeriens: ["Duels aériens gagnés", 0, "%"] } };
const FORT = { "Devant le but": "devant le but", "Création": "à la création", "Faire avancer le jeu": "pour faire avancer le jeu", "Sûreté": "pour garder le ballon", "Défense": "dans le travail défensif" };
let I = null, promIndex = null, parId = new Map(), parNom = new Map(), etat = { ids: [], per: null }, J = [], demande = 0, triMatchs = "date", montres = 10;
const paquets = new Map();

/* ---------- données ---------- */
function paquet(id, n) {
  let h = 2166136261;
  for (const c of new TextEncoder().encode(id)) h = Math.imul(h ^ c, 16777619) >>> 0;
  return h % n;
}
function charge(genre, id) {
  const cle = `${genre}/${paquet(id, genre === "p" ? 256 : 32)}`;
  if (!paquets.has(cle)) paquets.set(cle, json(`donnees/joueurs/${cle}.json`).catch(x => { paquets.delete(cle); throw x; }));
  return paquets.get(cle);
}
const jour = n => `20${String(n).padStart(6, "0").replace(/(..)(..)(..)/, "$1-$2-$3")}`;
const club = n => CLUB[n] || PAYS[n] || n || VIDE;
const sel = m => ["SE", "CM"].includes(I.competitions[m.comp][1]);
function score(m) {                                          // la source donne le score à la 90e minute
  if (m.bp == null) return "";
  if (m.bp === m.bc && m.tour) return `${m.bp}-${m.bc} après 90 minutes`;
  return `${m.bp > m.bc ? "Victoire" : m.bp < m.bc ? "Défaite" : "Nul"} ${m.bp}-${m.bc}`;
}
async function joueur(id) {
  const x = parId.get(id), S = {};
  const L = await Promise.all([x.debut <= I.derniere_finie && charge("p", id), x.fin > I.derniere_finie && charge("c", id)].filter(Boolean));
  for (const p of L) for (const [s, f] of Object.entries(p.joueurs[id] || {})) {
    S[s] = { ...f, a: f.a, matchs: f.m.map(m => ({ s: +s, date: jour(m[0]), comp: m[1], adv: p.equipes[m[2]], chez: m[3], bp: m[4], bc: m[5], min: m[6], buts: m[7], pen: m[8], passes: m[9], xg: m[10] == null ? null : m[10] / 100, xa: m[11] == null ? null : m[11] / 100, apport: (m[12] ?? 0) / 100, equipe: p.equipes[m[13]], tour: m[14] })) };
  }
  return { ...x, S };
}
function index() {
  if (I) return Promise.resolve();
  if (!promIndex) promIndex = json("donnees/joueurs/index.json").then(d => {
    d.joueurs = d.joueurs.map(([id, nom, c, poste, debut, fin, min]) => ({ id, nom, club: c, poste: poste === "nan" ? null : poste, debut, fin, min, q: " " + plat(nom) }));
    parId = new Map(d.joueurs.map(j => [j.id, j]));
    parNom = new Map();
    for (const j of d.joueurs) { const k = plat(j.nom); if (!parNom.has(k)) parNom.set(k, []); parNom.get(k).push(j); }
    I = d;
  }).catch(x => { promIndex = null; throw x; });
  return promIndex;
}
function trouveId(nom, clubNom, saison) {
  if (!I || !nom) return null;
  const L = parNom.get(plat(nom));
  if (!L?.length) return null;
  if (L.length === 1) return L[0].id;
  const S = saison == null ? L : L.filter(j => j.debut <= saison && saison <= j.fin);
  if (S.length === 1) return S[0].id;
  const pool = S.length ? S : L, c = clubNom ? plat(club(clubNom)) : "";
  if (c) { const C = pool.filter(j => plat(club(j.club)) === c); if (C.length === 1) return C[0].id; }
  return null;
}

/* ---------- période ---------- */
const libelle = p => p === "c" ? "depuis août 2007" : p[0] === "a" ? "en " + p.slice(1) : `en ${p}/${+p - 1999}`;
function dans(j, p) {
  const saisons = Object.keys(j.S).map(Number).sort((a, b) => a - b), an = p[0] === "a" ? +p.slice(1) : null;
  const S = p === "c" ? saisons : an ? saisons.filter(s => s === an || s === an - 1) : saisons.filter(s => s === +p);
  const m = S.flatMap(s => j.S[s].matchs).filter(x => !an || +x.date.slice(0, 4) === an);
  const a = S.flatMap(s => j.S[s].a.filter(x => !an || s + x[1] === an));
  return { m, a, saisons: S };
}
function bilan(m, a) {
  const T = { matchs: m.length, min: 0, buts: 0, pen: 0, passes: 0, xg: 0, xa: 0, minT: 0, butsT: 0, passesT: 0, apport: 0 };
  for (const x of m) {
    T.min += x.min; T.buts += x.buts; T.pen += x.pen; T.passes += x.passes; T.apport += x.apport;
    if (x.xg != null) { T.xg += x.xg; T.xa += x.xa; T.minT += x.min; T.butsT += x.buts - x.pen; T.passesT += x.passes; }
  }
  const A = Object.fromEntries(["min", ...I.mesures].map((k, i) => [k, a.reduce((t, x) => t + x[i + 2], 0)]));
  const n = T.min / 90, na = A.min / 90, nt = T.minT / 90, d = (x, y) => y > 0 ? x / y : null;
  T.q = { apport: d(T.apport, n), buts: d(T.buts - T.pen, n), xg: d(T.xg, nt), decisives: d(T.passes, n), xa: d(T.xa, nt), precision: d(100 * A.passes_reussies, A.passes), aeriens: d(100 * A.aeriens_gagnes, A.aeriens_gagnes + A.aeriens_perdus),
    conservation: A.touches ? 100 - 100 * (A.controles_rates + A.pertes) / A.touches : null };
  for (const k of ["passes_cles", "grosses_occasions", "dernier_tiers", "surface", "vers_avant", "tacles", "interceptions", "recuperations"]) T.q[k] = d(A[k], na);
  T.duels = A.aeriens_gagnes + A.aeriens_perdus;
  return T;
}
function centile(q, v) {                                     // place dans la répartition du poste
  if (!q || v == null) return null;
  const n = q.length - 1;
  if (v <= q[0]) return 1;
  if (v >= q[n]) return 99;
  let i = 0;
  while (q[i + 1] <= v) i++;
  return Math.min(99, Math.max(1, Math.round((i + (v - q[i]) / (q[i + 1] - q[i])) / n * 100)));
}
function analyse(j, p) {
  const d = dans(j, p), T = bilan(d.m, d.a), G = {};
  for (const s of d.saisons) if (j.S[s].g) G[j.S[s].g] = (G[j.S[s].g] || 0) + j.S[s].matchs.reduce((t, x) => t + x.min, 0);
  const g = Object.entries(G).sort((a, b) => b[1] - a[1])[0]?.[0], R = I.reperes[g], C = {};
  if (R && T.min >= MINI) for (const f of Object.values(FAMILLES)) for (const k in f) C[k] = k === "aeriens" && T.duels < 20 ? null : centile(R[k], T.q[k]);
  const F = Object.fromEntries(Object.entries(FAMILLES).map(([f, ks]) => { const v = Object.keys(ks).map(k => C[k]).filter(x => x != null); return [f, v.length ? v.reduce((a, b) => a + b) / v.length : null]; }));
  return { j, p, ...d, T, g, C, F, r: d.saisons.length === 1 && p !== "c" && p[0] !== "a" ? j.S[d.saisons[0]] : null };
}

/* ---------- texte ---------- */
const liste = L => L.length < 2 ? L.join("") : L.slice(0, -1).join(", ") + " et " + L.at(-1);
const nb = (n, m) => `${n.toLocaleString("fr-FR")} ${m}${n > 1 ? "s" : ""}`;
function synthese(x) {
  const { T, F, C, g, j } = x, P = [];
  P.push(`${j.nom} a joué ${nb(T.matchs, "match")} ${libelle(x.p)}, pour ${nb(T.buts, "but")} et ${T.passes.toLocaleString("fr-FR")} passe${T.passes > 1 ? "s" : ""} décisive${T.passes > 1 ? "s" : ""}.`);
  if (T.min < MINI) { P.push(`C'est trop peu de temps de jeu (${T.min} minutes) pour juger ses qualités.`); return P; }
  const V = Object.entries(F).filter(f => f[1] != null).sort((a, b) => b[1] - a[1]), bon = V.filter(f => f[1] >= 75), bas = V.filter(f => f[1] <= 30);
  if (bon.length) P.push(`Comparé aux ${PLURIEL[g]}, il est parmi les meilleurs ${liste(bon.slice(0, 3).map(f => FORT[f[0]]))}.`);
  else if (V.length) P.push(`Comparé aux ${PLURIEL[g]}, son point le plus fort est « ${V[0][0].toLowerCase()} » (${Math.round(V[0][1])} sur 100).`);
  if (bas.length) P.push(`Il est en retrait ${liste(bas.slice(-2).map(f => FORT[f[0]]))}.`);
  const ec = T.butsT - T.xg;
  if (T.xg >= 4 && Math.abs(ec) >= Math.max(2, 1.2 * Math.sqrt(T.xg))) P.push(ec > 0 ? `Il marque plus que ses occasions ne le laissent prévoir : ${T.butsT} buts hors penalty pour ${fr(T.xg)} attendus.` : `Il marque moins que ses occasions ne le laissent prévoir : ${T.butsT} buts hors penalty pour ${fr(T.xg)} attendus.`);
  const comps = parComp(x).filter(c => c.T.min >= MINI);
  if (comps.length > 1) { const t = [...comps].sort((a, b) => b.T.q.apport - a.T.q.apport); if (t[0].T.q.apport - t.at(-1).T.q.apport > .15) P.push(`Son apport est le plus fort en ${nomComp(t[0].comp)}, le plus faible en ${nomComp(t.at(-1).comp)}.`); }
  return P;
}
const nomComp = c => ({ "FIFA World Cup": "Coupe du monde", "UEFA Euro": "Euro", "Copa America": "Copa América", "African Cup of Nations": "Coupe d'Afrique" }[I.competitions[c][0]] || I.competitions[c][0]);
function parComp(x) {
  const G = new Map();
  for (const m of x.m) { if (!G.has(m.comp)) G.set(m.comp, []); G.get(m.comp).push(m); }
  return [...G].map(([comp, m]) => ({ comp, T: bilan(m, x.a.filter(a => a[0] === comp)) })).sort((a, b) => b.T.min - a.T.min);
}

/* ---------- blocs ---------- */
const DUO = () => J.length === 2;
const pastille = k => DUO() ? `<i class="past" style="background:var(--j${k})"></i>` : "";
const bloc = (titre, note, corps, id = "") => `<section class="cadre bloc"${id ? ` id="${id}"` : ""}><h2>${titre}</h2>${note ? `<p class="note">${note}</p>` : ""}${corps}</section>`;
const chacun = f => `<div class="${DUO() ? "aDeux" : ""}">${J.map((x, k) => `<div>${DUO() ? `<h3>${pastille(k)}${ech(x.j.nom)}</h3>` : ""}${f(x, k)}</div>`).join("")}</div>`;
function tete() {
  return `<div class="aTete${DUO() ? " duo" : ""}">${J.map((x, k) => {
    const equipes = [...new Set([...x.m].reverse().filter(m => !sel(m)).map(m => club(m.equipe)))];
    return `<div class="c${k}"><div><p class="nom">${ech(x.j.nom)}</p><p>${ech([x.g || POSTES[x.j.poste], equipes.slice(0, 4).join(", "), libelle(x.p)].filter(Boolean).join(", "))}</p></div></div>`; }).join("")}</div>`;
}
function chiffres() {
  const K = [["Matchs", x => x.T.matchs, 0], ["Minutes", x => x.T.min, 0], ["Buts", x => x.T.buts, 0], ["dont penaltys", x => x.T.pen, 0, 1], ["Passes décisives", x => x.T.passes, 0], ["Buts attendus, hors penalty", x => x.T.minT ? x.T.xg : null, 1], ["Passes décisives attendues", x => x.T.minT ? x.T.xa : null, 1],
    ["Apport pour 10 matchs", x => x.T.min >= 270 ? 10 * x.T.q.apport : null, 1, 0, 1]];
  const R = [["Rang au mérite", x => x.r?.r?.rang, x => `${e(x.r.r.rang)} sur ${x.r.r.sur}`], ["Rang probable", x => x.r?.r?.f && null, x => `${x.r.r.f[0]} à ${x.r.r.f[1]}`, x => x.r?.r], ["Rang à son poste", x => x.r?.r?.poste[0], x => `${e(x.r.r.poste[0])} sur ${x.r.r.poste[1]}`], ["Niveau offensif", x => x.r?.n?.rang, x => `${e(x.r.n.rang)} sur ${x.r.n.sur}`],
    ["Rang au Ballon d'Or", x => x.r?.r?.vote?.[0], x => e(x.r.r.vote[0])]];
  const V = [];
  for (const [n, f, d, neutre, sg] of K) V.push([n, J.map(x => { const v = f(x); return { v: neutre || n === "Matchs" || n === "Minutes" ? null : v, t: v == null ? VIDE : sg ? signe(v) : d ? fr(v, d) : v.toLocaleString("fr-FR") }; })]);
  for (const [n, f, t, la] of R) if (J.some(x => la ? la(x) : f(x) != null)) V.push([n, J.map(x => (la ? la(x) : f(x) != null) ? { v: f(x) == null ? null : -f(x), t: t(x) } : { v: null, t: n === "Rang au Ballon d'Or" ? (x.r?.r?.vote ? "Hors liste" : VIDE) : n === "Rang au mérite" || n === "Rang à son poste" ? "Non classé" : VIDE })]);
  const corps = DUO() ? `<div class="faceA">${V.map(([n, c]) => { const m = c.every(q => q.v != null) && c[0].v !== c[1].v ? (c[0].v > c[1].v ? 0 : 1) : -1;
      return `<div><b class="${m === 0 ? "mieux" : ""}">${c[0].t}</b><span>${n}</span><b class="${m === 1 ? "mieux" : ""}">${c[1].t}</b></div>`; }).join("")}</div>`
    : `<div class="chiffres aChiffres">${V.filter(v => v[1][0].t !== VIDE && !(v[0] === "dont penaltys" && v[1][0].t === "0")).map(([n, c]) => `<div><b>${c[0].t}</b>${n}</div>`).join("")}</div>`;
  const an = J[0].p[0] === "a", car = J[0].p === "c";
  const note = "L'apport compte les buts et passes au-dessus de ce qu'on attend d'un joueur au même poste, dans la même équipe, contre le même adversaire." + (an ? " Le rang au mérite existe par saison, pas par année civile." : car ? " Le rang au mérite se lit saison par saison, plus bas." : "");
  return bloc(DUO() ? "Face à face" : "En chiffres", "", `${DUO() ? "" : `<div class="synthese">${synthese(J[0]).map(t => `<p>${ech(t)}</p>`).join("")}</div>`}${corps}<p class="legende">${note}</p>`) ;
}
function profil() {
  const ok = J.map(x => Object.keys(x.C).length > 0);
  if (!ok.some(Boolean)) return bloc("Ses qualités", "", `<p class="vide">Il faut au moins ${MINI} minutes sur la période pour juger ses qualités.</p>`);
  const corps = Object.entries(FAMILLES).map(([f, ks]) => `<div class="famille"><h3>${f}</h3>${Object.entries(ks).map(([k, [n, d, u]]) => `<div class="qualite"><span class="nomQ">${n}</span>${J.map((x, i) => {
    const c = x.C[k], v = x.T.q[k];
    return `<span class="barreQ" style="--c:var(--j${i})"><span class="fondQ"><i style="width:${c ?? 0}%"></i></span><b>${c ?? VIDE}</b><small>${v == null || c == null ? "pas assez de données" : u === "%" ? fr(v, d) + " %" : `${fr(v, d)} par match`}</small></span>`; }).join("")}</div>`).join("")}</div>`).join("");
  const g = [...new Set(J.filter((x, i) => ok[i]).map(x => x.g))];
  return bloc(DUO() ? "Leurs qualités" : "Ses qualités", `Une note de 90 veut dire : mieux que 90 % des ${liste(g.map(q => PLURIEL[q]))} des cinq grands championnats depuis 2007${g.length > 1 ? ". Chacun est comparé à son propre poste" : ""}. « Par match » veut dire pour 90 minutes.`, DUO() ? `<p class="cle">${J.map((x, k) => `<span>${pastille(k)}${ech(x.j.nom)}</span>`).join("")}</p><div class="profil">${corps}</div>` : `<div class="profil">${corps}</div>`);
}
function competitions() {
  return bloc("Par compétition", "", chacun(x => {
    const L = parComp(x);
    return L.length ? `<table class="tab"><thead><tr><th>Compétition</th><th>Matchs</th><th>Buts</th><th>Passes</th><th>Apport</th></tr></thead><tbody>${L.map(({ comp, T }) => `<tr><th>${ech(nomComp(comp))}<small>${T.min.toLocaleString("fr-FR")} min</small></th><td>${T.matchs}</td><td>${T.buts}${T.pen ? `<small>dont ${T.pen} pen.</small>` : ""}${T.minT ? `<small>${fr(T.xg)} att.</small>` : ""}</td><td>${T.passes}${T.minT ? `<small>${fr(T.xa)} att.</small>` : ""}</td><td>${T.min >= 270 ? signe(10 * T.q.apport) : VIDE}</td></tr>`).join("")}</tbody></table>` : `<p class="vide">Aucun match sur cette période.</p>`;
  }) + `<p class="legende">Apport pour 10 matchs, à partir de 270 minutes. « Pen. » : penaltys. « Att. » : attendu selon la qualité des occasions, sans les penaltys. Les compétitions sans cette mesure n'ont pas de valeur attendue.</p>`);
}
function film() {
  return bloc(J[0].p === "c" ? `${DUO() ? "Leur" : "Son"} apport depuis 2007` : "Match après match", "Apport cumulé, en buts au-dessus de l'attendu. Quand la courbe monte, il fait mieux que ce qu'on attend de lui.", `${DUO() ? `<p class="cle">${J.map((x, k) => `<span>${pastille(k)}${ech(x.j.nom)}</span>`).join("")}</p>` : ""}<div class="graphe" id="aFilm"></div>`);
}
function carriere() {
  return bloc("Le parcours, saison par saison", "", chacun(x => {
    const S = Object.keys(x.j.S).map(Number).sort((a, b) => b - a), P = {};
    for (const s of [...S].reverse()) for (const [k, L] of Object.entries(x.j.S[s].t || {})) if (k !== "records") for (const t of L) (P[t.replace(/ 20\d\d$/, "")] ||= []).push(s + 1);
    return `<table class="tab"><thead><tr><th>Saison</th><th>Matchs</th><th>Buts</th><th>Passes</th><th>Mérite</th><th>Vote</th></tr></thead><tbody>${S.map(s => {
      const f = x.j.S[s], T = bilan(f.matchs, f.a), eq = [...new Set(f.matchs.filter(m => !sel(m)).map(m => club(m.equipe)))];
      return `<tr${x.saisons.includes(s) && x.p !== "c" ? ` class="ici"` : ""}><th><button data-per="${s}">${s}/${s - 1999}</button><small>${ech(eq.join(", "))}</small></th><td>${T.matchs}</td><td>${T.buts}</td><td>${T.passes}</td><td>${f.r ? e(f.r.rang) : VIDE}</td><td>${f.r?.vote?.[0] ? e(f.r.vote[0]) : VIDE}</td></tr>`; }).join("")}</tbody></table>
      ${Object.keys(P).length ? `<h4>Titres et prix</h4><ul class="titres">${Object.entries(P).sort((a, b) => b[1].length - a[1].length).map(([t, a]) => `<li>${ech(t)}<small>${a.join(", ")}</small></li>`).join("")}</ul>` : ""}`;
  }) + `<p class="legende">Un tiret au mérite : moins de 1 800 minutes, donc pas de classement. Les titres sont suivis pour les saisons où le joueur est classé, dans les cinq grands championnats, en Europe et en sélection.</p>`)
    + bloc(`${DUO() ? "Leur" : "Son"} niveau au fil des ans`, "Le niveau offensif garde une mémoire d'environ un an et demi. Il se lit en buts et passes de plus qu'un joueur moyen à son poste, pour 10 matchs. La défense n'y est pas.", `<div class="graphe" id="aNiveau"></div>`);
}
function matchs() {
  const tri = L => triMatchs === "date" ? [...L].sort((a, b) => a.date < b.date ? 1 : -1) : [...L].sort((a, b) => b.apport - a.apport);
  return bloc(DUO() ? "Leurs matchs" : "Ses matchs", "", `<div class="onglets" role="group" aria-label="Trier les matchs"><button data-tri="date" aria-pressed="${triMatchs === "date"}">Les plus récents</button><button data-tri="apport" aria-pressed="${triMatchs === "apport"}">Les meilleurs</button></div>` + chacun(x => {
    const L = tri(x.m);
    return `<ul class="matchs">${L.slice(0, montres).map(m => `<li><span class="d">${new Date(m.date + "T12:00").toLocaleDateString("fr-FR", { day: "numeric", month: "short", year: "numeric" })}<small>${ech(nomComp(m.comp))}${TOUR[m.tour] ? ", " + TOUR[m.tour] : ""}</small></span>
      <span class="a">${m.chez || sel(m) || m.tour === 5 ? "contre" : "chez"} ${ech(club(m.adv))}<small>${[score(m), m.min + " min joué" + (m.min > 1 ? "es" : "e")].filter(Boolean).join(", ")}${m.buts ? `, ${nb(m.buts, "but")}` : ""}${m.passes ? `, ${nb(m.passes, "passe")}` : ""}</small></span><b>${signe(m.apport)}</b></li>`).join("")}</ul>${L.length ? "" : `<p class="vide">Aucun match sur cette période.</p>`}`;
  }) + (J.some(x => x.m.length > montres) ? `<button class="plus" data-plus>Afficher plus de matchs</button>` : "") + `<p class="legende">Le chiffre de droite est son apport dans le match. En cas de prolongation, nous n'avons que le score à la 90e minute.</p>`, "aMatchs");
}
function niveaux(boite) {
  const t = s => Date.parse(s + "T12:00:00"), L = boite.clientWidth, H = boite.clientHeight;
  const S_ = J.map((x, k) => ({ nom: x.j.nom, c: `var(--j${k})`, p: Object.keys(x.j.S).sort().flatMap(s => (x.j.S[s].n?.c || []).map(([d, y]) => ({ x: t(jour(d)), y }))) })).filter(s => s.p.length > 1);
  if (!S_.length || !L) { boite.innerHTML = `<p class="vide">Pas assez de matchs pour tracer son niveau.</p>`; return; }
  const tous = S_.flatMap(s => s.p), x0 = Math.min(...tous.map(p => p.x)), x1 = Math.max(...tous.map(p => p.x)), g = 34;
  let y0 = Math.min(0, ...tous.map(p => p.y)), y1 = Math.max(1, ...tous.map(p => p.y));
  const pas = [.5, 1, 2, 5].find(p => (y1 - y0) / p <= 6) || 10;
  y0 = Math.floor(y0 / pas) * pas; y1 = Math.ceil(y1 / pas) * pas;
  const X = v => g + (v - x0) / (x1 - x0) * (L - g - 14), Y = v => 10 + (y1 - v) / (y1 - y0) * (H - 40);
  let s = "";
  for (let v = y0; v <= y1 + 1e-9; v += pas) s += `<line class="${Math.abs(v) < 1e-9 ? "zero" : "grille"}" x1="${g}" x2="${L - 14}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${g - 8}" y="${Y(v) + 4}" text-anchor="end">${fr(v, pas < 1 ? 1 : 0)}</text>`;
  const ans = [];
  for (let a = new Date(x0).getFullYear() + 1; t(a + "-01-01") < x1; a++) ans.push(a);
  const saut = Math.ceil(ans.length / (L / 62));
  ans.forEach((a, i) => { if (i % saut === 0) s += `<text x="${X(t(a + "-01-01"))}" y="${H - 6}" text-anchor="middle">${a}</text>`; });
  for (const q of S_) {                                      // la ligne s'interrompt quand le joueur n'est pas suivi
    let d = "", av = null;
    for (const p of q.p) { d += `${av && p.x - av < 1.2e10 ? "L" : "M"}${X(p.x).toFixed(1)} ${Y(p.y).toFixed(1)}`; av = p.x; }
    s += `<path d="${d}" fill="none" stroke="${q.c}" stroke-width="2" stroke-linejoin="round"/>`;
  }
  boite.innerHTML = `<svg role="img" aria-label="Niveau offensif : ${ech(S_.map(q => `${q.nom} ${signe(q.p.at(-1).y)} aujourd'hui`).join(", "))}">${s}<line class="viseur" y1="10" y2="${H - 30}" visibility="hidden"/></svg>`;
  const vis = boite.querySelector(".viseur");
  boite.onpointermove = boite.onpointerdown = ev => {
    const v = x0 + (ev.clientX - boite.getBoundingClientRect().left - g) / (L - g - 14) * (x1 - x0);
    const P = S_.map(q => ({ q, p: q.p.reduce((a, b) => Math.abs(b.x - v) < Math.abs(a.x - v) ? b : a) })), pr = P.reduce((a, b) => Math.abs(b.p.x - v) < Math.abs(a.p.x - v) ? b : a).p, px = X(pr.x);
    vis.setAttribute("x1", px); vis.setAttribute("x2", px); vis.setAttribute("visibility", "visible");
    bulle(ev, new Date(pr.x).toLocaleDateString("fr-FR", { month: "long", year: "numeric" }) + P.filter(z => Math.abs(z.p.x - pr.x) < 3e9).map(({ q, p }) => `<div style="--c:${q.c}"><i></i>${ech(q.nom)} : ${signe(p.y)}</div>`).join(""));
  };
  boite.onpointerleave = () => { $("bulle").hidden = true; vis.setAttribute("visibility", "hidden"); };
}

/* ---------- affichage ---------- */
function courbes() {
  if ($("aFilm")) courbe($("aFilm"), J.map((x, k) => ({ x, k })).filter(({ x }) => x.m.length).map(({ x, k }) => ({ c: `var(--j${k})`, j: { nom: x.j.nom, parcours: [...x.m].sort((a, b) => a.date < b.date ? -1 : 1).map(m => [m.date, m.apport, m.buts, m.passes, I.competitions[m.comp][1]]) } })));
  if ($("aNiveau")) niveaux($("aNiveau"));
}
function dessine() {
  const autres = J.some(x => x.m.some(m => ["Liga Portugal", "Eredivisie"].includes(I.competitions[m.comp][0])));
  $("aResultat").innerHTML = tete() + chiffres() + profil() + competitions() + film() + carriere() + matchs() +
    `<section class="cadre bloc limites"><h2>Ce que cette fiche ne voit pas</h2><ul><li>Les données commencent en août 2007 : l'année civile 2007 n'a que cinq mois, et le début de carrière des plus anciens manque.</li><li>Jusqu'en 2016/17, la source est moins détaillée : en 2011/12, les passes décisives manquent en coupe nationale et au Portugal, et en Coupe de France elles manquent encore souvent ; en Ligue des champions jusqu'en 2015, seuls les buts, les passes décisives et une partie des tirs sont connus.</li><li>Sont suivis : sept championnats, les coupes nationales des cinq grands pays, les coupes d'Europe et les grands tournois. Les qualifications, la Ligue des nations et les matchs amicaux manquent.</li><li>Ni les appels, ni le pressing, ni le placement défensif ne sont mesurés. La note « Défense » compte des actions, pas la qualité de la défense.</li>${autres ? "<li>Au Portugal et aux Pays-Bas, les notes de qualités sont flattées par un championnat plus faible. L'apport, lui, en tient compte.</li>" : ""}</ul></section>`;
  courbes();
}
function periodes(L) {
  const S = [...new Set(L.flatMap(j => Object.keys(j.S).map(Number)))].sort((a, b) => b - a), A = [...new Set(L.flatMap(j => Object.values(j.S).flatMap(f => f.matchs.map(m => +m.date.slice(0, 4)))))].sort((a, b) => b - a);
  const tout = ["c", ...S.map(String), ...A.map(a => "a" + a)];
  if (!tout.includes(etat.per)) etat.per = String(S[0]);
  $("aPeriode").disabled = false;
  $("aPeriode").innerHTML = `<option value="c">Tout, depuis 2007</option><optgroup label="Saisons">${S.map(s => `<option value="${s}">${s}/${s - 1999}</option>`).join("")}</optgroup><optgroup label="Années civiles">${A.map(a => `<option value="a${a}">${a}</option>`).join("")}</optgroup>`;
  $("aPeriode").value = etat.per;
}
async function montre() {
  const n = ++demande, ids = etat.ids.filter(Boolean);
  [0, 1].forEach(k => { if (document.activeElement !== $("aNom" + k)) $("aNom" + k).value = etat.ids[k] ? parId.get(etat.ids[k]).nom : ""; });
  if (!etat.ids[0]) { J = []; $("aResultat").innerHTML = accueil(); return; }
  if (!J.length) $("aResultat").innerHTML = `<div class="cadre bloc"><p class="vide">Chargement de la fiche…</p></div>`;
  try {
    const L = await Promise.all(ids.map(joueur));
    if (n !== demande) return;
    periodes(L);
    J = L.map(j => analyse(j, etat.per));
    montres = 10;
    dessine();
    try { history.replaceState(null, "", `#analyse/${encodeURIComponent(etat.ids[0])}/${encodeURIComponent(etat.ids[1] || "")}/${etat.per}`); } catch { }
  } catch (x) {
    if (n !== demande) return;
    J = [];
    $("aResultat").innerHTML = `<div class="cadre bloc"><p class="vide">La fiche n'a pas pu être chargée (${ech(x.message)}). Vérifie ta connexion, puis recommence.</p></div>`;
  }
}
const EXEMPLES = [["Luka Modri", "Toni Kroos", "2017"], ["Kylian Mbapp", "Erling Haaland", "a2023"], ["Lamine Yamal", "", "2025"]];
function accueil() {
  const L = EXEMPLES.map(([a, b, p]) => { const q = n => n && I.joueurs.find(j => j.nom.startsWith(n)); const x = q(a), y = q(b); return x && (!b || y) ? `<a class="bouton" href="#analyse/${encodeURIComponent(x.id)}/${y ? encodeURIComponent(y.id) : ""}/${p}">${ech(x.nom)}${y ? " et " + ech(y.nom) : ""}, ${p[0] === "a" ? p.slice(1) : `${p}/${+p - 1999}`}</a>` : ""; }).join(" ");
  return `<div class="cadre bloc"><p class="note">${I.joueurs.length.toLocaleString("fr-FR")} joueurs (dont gardiens) sont suivis : tous ceux qui ont joué au moins 900 minutes dans une saison depuis 2007/08. Quelques idées pour commencer :</p><div class="idees">${L}</div></div>`;
}

/* ---------- recherche ---------- */
function cherche(t) {
  const M = plat(t).split(" ").filter(Boolean);
  if (!M.length) return [];
  return I.joueurs.filter(j => M.every(m => j.q.includes(m))).map(j => [M.every(m => j.q.includes(" " + m)) ? 0 : 1, j]).sort((a, b) => a[0] - b[0]).slice(0, 8).map(x => x[1]);
}
[0, 1].forEach(k => {
  const C = $("aNom" + k), L = $("aListe" + k);
  let R = [], vu = -1;
  const ferme = () => { L.hidden = true; C.setAttribute("aria-expanded", "false"); C.removeAttribute("aria-activedescendant"); };
  const choisit = j => { C.value = j.nom; ferme(); etat.ids[k] = j.id; C.blur(); montre(); };
  const marque = () => { [...L.children].forEach((o, i) => o.setAttribute("aria-selected", i === vu)); if (vu >= 0) C.setAttribute("aria-activedescendant", `aO${k}_${vu}`); };
  const propose = () => {
    if (!I) return;
    R = cherche(C.value); vu = R.length ? 0 : -1;
    L.innerHTML = R.length ? R.map((j, i) => `<li role="option" id="aO${k}_${i}" data-i="${i}">${ech(j.nom)}<small>${ech([club(j.club), POSTES[j.poste], j.debut === j.fin ? `${j.debut}/${j.debut - 1999}` : `${j.debut} à ${j.fin + 1}`].filter(Boolean).join(", "))}</small></li>`).join("") : `<li class="rien">Aucun joueur suivi à ce nom. Les gardiens ne sont pas évalués.</li>`;
    L.hidden = !C.value.trim(); C.setAttribute("aria-expanded", String(!L.hidden)); marque();
  };
  C.addEventListener("input", () => { propose(); if (!C.value.trim() && k === 1 && etat.ids[1]) { etat.ids[1] = null; montre(); } });
  C.addEventListener("focus", () => { C.select(); });
  C.addEventListener("keydown", ev => {
    if (ev.key === "Escape") ferme();
    else if (L.hidden || !R.length) { if (ev.key === "Enter") ev.preventDefault(); }
    else if (ev.key === "ArrowDown" || ev.key === "ArrowUp") { ev.preventDefault(); vu = (vu + (ev.key === "ArrowDown" ? 1 : R.length - 1)) % R.length; marque(); }
    else if (ev.key === "Enter") { ev.preventDefault(); choisit(R[vu]); }
  });
  L.addEventListener("pointerdown", ev => { const o = ev.target.closest("[data-i]"); ev.preventDefault(); if (o) choisit(R[+o.dataset.i]); });
  C.addEventListener("blur", () => { ferme(); C.value = etat.ids[k] ? parId.get(etat.ids[k]).nom : ""; });
});
$("aForme").addEventListener("submit", ev => ev.preventDefault());
$("aPeriode").addEventListener("change", ev => { etat.per = ev.target.value; montre(); });
$("aResultat").addEventListener("click", ev => {
  const p = ev.target.closest("[data-per]"), t = ev.target.closest("[data-tri]"), q = ev.target.closest("[data-plus]");
  if (p) { etat.per = p.dataset.per; montre(); scrollTo({ top: 0 }); }
  if (t) { triMatchs = t.dataset.tri; montres = 10; }
  if (q) montres += 20;
  if (t || q) $("aMatchs").outerHTML = matchs();
});
window.Analyse = {
  index,
  trouveId,
  redessine: () => J.length && courbes(),
  async ouvre() {
    const n = ++demande;
    if (!I) $("aResultat").innerHTML = `<div class="cadre bloc"><p class="vide">Chargement de la liste des joueurs…</p></div>`;
    try { await index(); } catch (x) { $("aResultat").innerHTML = `<div class="cadre bloc"><p class="vide">La liste des joueurs n'a pas pu être chargée (${ech(x.message)}).</p></div>`; return; }
    if (n !== demande) return;
    const [, a, b, p] = location.hash.split("/").map(decodeURIComponent);
    if (a && parId.has(a)) etat = { ids: [a, parId.has(b) && b !== a ? b : null], per: p || etat.per };
    else if (a) { $("aResultat").innerHTML = `<div class="cadre bloc"><p class="vide">Ce joueur n'est pas suivi dans l'analyse.</p></div>`; return; }
    montre();
  },
};
if (location.hash.startsWith("#analyse") && !$("analyse").hidden) window.Analyse.ouvre();
}
