"use strict";
{
const $ = id => document.getElementById(id);
const ech = t => String(t ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fr = (v, d = 1) => (Math.abs(v) < .5 / 10 ** d ? 0 : Number(v)).toLocaleString("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d }).replace("-", "−");
const signe = v => (v >= .05 ? "+" : "") + fr(v);
const pct = v => v > 0 && v < 0.01 ? "< 1 %" : Math.round(v * 100) + " %";
const e = n => n === 1 ? "1er" : n + "e";
const POSTES = { Attack: "Attaquant", Midfield: "Milieu", Defender: "Défenseur" };
const VOLETS = { finition: "Finition", creation: "Création", construction: "Construction", penaltys: "Penaltys tirés et obtenus", impact: "Impact d'équipe" };
const CRITERES = { matchs_elim_selection: "4 matchs à élimination directe en sélection", prix_meilleur_joueur: "Meilleur joueur d'un tournoi", ligue_des_champions: "Ligue des champions gagnée",
  elo_club: "Club plus fort de 100 points Elo", coupe_du_monde: "Coupe du monde gagnée", titre_continental: "Titre continental", buts_10: "10 buts de plus", renommee: "Renommée (votes précédents)",
  matchs_elim_C1: "7 matchs à élimination directe en C1", merite: "Meilleur score au mérite", meilleur_passeur: "Meilleur passeur du championnat", passes_10: "10 passes décisives de plus" };
const COMP = { C1: "Ligue des champions", CM: "Coupe du monde", CH: "Championnat", SE: "Sélection", CN: "Coupe nationale", SU: "Supercoupe", EU: "Autre coupe d'Europe" };
const PREMIERE = 2011, DERNIERE = 2026;

const CLUB = { "Società Sportiva Lazio S.p.A.": "Lazio", "Associazione Sportiva Roma": "AS Roma" };

const TERRAIN = [["Ailier gauche", "ag"], ["Avant-centre", "ac"], ["Ailier droit", "ad"], ["Milieu offensif", "mo"], ["Milieu central", "mc"], ["Milieu défensif", "md"], ["Latéral gauche", "lg"], ["Défenseur central", "dc"], ["Latéral droit", "ld"]];
const PLURIEL = { "Ailier gauche": "Ailiers gauches", "Avant-centre": "Avants-centres", "Ailier droit": "Ailiers droits", "Milieu offensif": "Milieux offensifs", "Milieu central": "Milieux centraux", "Milieu défensif": "Milieux défensifs", "Latéral gauche": "Latéraux gauches", "Défenseur central": "Défenseurs centraux", "Latéral droit": "Latéraux droits" };
let P6 = null, posteVu = "Avant-centre", formation = null, montresP = 10, montresN = 10;
let V = "saison", mode = "postes", T = {}, D = null, S = null, serveur = false, niveaux = {}, choisis = [], montres = 15, minuteur = 0, demande = 0, essaye = false;
const par = id => D.joueurs.find(j => j.id === id);

/* ---------- données ---------- */
async function json(url, options) {
  const r = await fetch(url, options);
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "Réponse " + r.status);
  return r.json();
}
async function demarre() {
  const trophees = json("donnees/trophees.json").then(t => { T = t; }).catch(() => { });
  const postes = json("donnees/postes.json").then(p => { P6 = p; }).catch(() => { });
  try {
    const r = await json("api/saisons");
    serveur = true;
    r.saisons.forEach(s => niveaux[s.saison] = s.niveau);
    essaye = r.tache.etat === "echouee";
    if (r.tache.etat === "en_cours" || essaye) suivre(r.tache);
  } catch { serveur = false; }                              // sans serveur : résultats enregistrés avec la page
  for (let s = PREMIERE; s <= DERNIERE; s++) {
    const b = document.createElement("button");
    b.textContent = s + "/" + (s - 1999); b.dataset.s = s;
    b.onclick = () => ouvre(s);
    $("piste").append(b);
  }
  $("avant").onclick = () => ouvre(S - 1);
  $("apres").onclick = () => ouvre(S + 1);
  await trophees; await postes;
  const lue = () => { const h = Number(location.hash.replace(/^#(saison|postes|onze)-/, "")); return h >= PREMIERE && h <= DERNIERE ? h : S || DERNIERE; };
  const vue = () => {                                        // trois vues : classements d'une saison, postes d'une saison, analyse d'un joueur
    V = location.hash.startsWith("#analyse") ? "analyse" : /^#(postes|onze)/.test(location.hash) ? "postes" : "saison";
    if (V === "postes") mode = location.hash.startsWith("#onze") ? "onze" : "postes";
    $("page").hidden = V !== "saison"; $("vuePostes").hidden = V !== "postes"; $("analyse").hidden = V !== "analyse"; $("navSaisons").hidden = V === "analyse";
    for (const [b, v] of [["versSaison", "saison"], ["versPostes", "postes"], ["versAnalyse", "analyse"]]) v === V ? $(b).setAttribute("aria-current", "page") : $(b).removeAttribute("aria-current");
    liens();
    if ($("fiche").open) $("fiche").close();
    if (V === "analyse") window.Analyse?.ouvre(); else if (lue() !== S || !D) ouvre(lue()); else dessine();
  };
  addEventListener("hashchange", vue);
  vue();
}
const liens = () => { $("versSaison").href = "#saison-" + (S || DERNIERE); $("versPostes").href = `#${mode}-${S || DERNIERE}`; $("lienPostes").href = "#postes-" + (S || DERNIERE); };
async function ouvre(s) {
  if (s < PREMIERE || s > DERNIERE) return;
  S = s;
  const n = ++demande;
  document.querySelectorAll("#piste button").forEach(b => {
    const oui = Number(b.dataset.s) === s;
    b.setAttribute("aria-pressed", oui);
    if (oui) $("piste").scrollTo({ left: b.offsetLeft - $("piste").offsetLeft - ($("piste").clientWidth - b.clientWidth) / 2 });
  });
  $("avant").disabled = s === PREMIERE; $("apres").disabled = s === DERNIERE;
  try { history.replaceState(null, "", `#${V === "postes" ? mode : V}-${s}`); } catch { }
  liens();
  $("page").setAttribute("aria-busy", "true");
  if (serveur && niveaux[s] && niveaux[s] !== "complet" && !essaye) prepare(false);
  try {
    const d = await json(serveur && niveaux[s] ? "api/saisons/" + s : "donnees/saison_" + s + ".json");
    if (n !== demande) return;
    D = d; formation = null; montres = 15; montresP = 10; montresN = 10;
    choisis = D.joueurs.filter(j => j.parcours).slice(0, 3).map(j => j.id);
    dessine();
  } catch (x) {
    if (n !== demande) return;
    D = null;
    document.querySelectorAll("#page .bloc:not(.limites), #posteDetail").forEach(b => b.hidden = true);
    $("duel").innerHTML = `<div class="camp merite"><p class="quoi">Au mérite</p><p class="pied"><b>Pas encore de résultat</b>${serveur ? "Il s'affichera ici dès la fin du calcul." : ech(x.message)}</p></div><div class="camp vote"><p class="quoi">Au vote</p></div>`;
  }
  $("page").setAttribute("aria-busy", "false");
}

/* ---------- préparation en arrière-plan ---------- */
async function prepare(relancer) {
  try { suivre(await json(`api/saisons/${S}/preparation${relancer ? "?relancer=true" : ""}`, { method: "POST" })); }
  catch (x) { $("tache").hidden = false; $("tache").innerHTML = `<div class="cadre">Le serveur ne répond pas (${ech(x.message)}). Recharge la page pour réessayer.</div>`; }
}
async function suivre(t) {
  clearTimeout(minuteur);
  const b = $("tache");
  if (t.etat === "inactive") { b.hidden = true; return; }
  if (t.etat === "terminee") {
    if (Object.values(niveaux).some(n => n !== "complet")) {
      for (const s in niveaux) niveaux[s] = "complet";
      ouvre(S);
    }
    b.hidden = true; return;
  }
  const ouvert = b.querySelector("details")?.open, m = Math.floor(t.duree / 60);
  essaye = t.etat === "echouee";
  b.hidden = false;
  b.innerHTML = `<div class="cadre">${essaye ? `<strong>La préparation s'est arrêtée.</strong> ${ech(t.erreur)}` :
    `<strong>Les données complètes se préparent en arrière-plan</strong>, depuis ${m ? m + " min" : t.duree + " s"}. Tu peux continuer à naviguer. Ce calcul n'a lieu qu'une fois et sert pour toutes les saisons.`}
    <ol>${t.etapes.map(x => `<li class="${x.etat}">${ech(x.titre)}${x.etat === "en_cours" && t.message ? `<br>${ech(t.message)}` : ""}</li>`).join("")}</ol>
    ${essaye ? `<button class="bouton" id="relance">Relancer la préparation</button>` : ""}
    <details${ouvert ? " open" : ""}><summary>Voir le journal</summary><pre>${ech(t.journal.join("\n"))}</pre></details></div>`;
  if (essaye) $("relance").onclick = () => prepare(true);
  else minuteur = setTimeout(async () => {
    try { suivre(await json("api/tache")); } catch { minuteur = setTimeout(() => suivre(t), 8000); }
  }, 3000);
}

/* ---------- affichage ---------- */
function dessine() {
  if (V === "postes") { $("posteDetail").hidden = false; return postes(); }
  const complet = D.niveau === "complet";
  $("minimum").textContent = `Il faut au moins ${(D.en_cours?.minutes_min ?? 1800).toLocaleString("fr-FR")} minutes dans la saison pour être classé${D.en_cours ? " à ce stade, et 1 800 à la fin" : ""}.`;
  document.querySelectorAll("#page .bloc").forEach(b => b.hidden = false);
  $("parcoursBloc").hidden = !complet;
  couverture();
  duel(); partiel(); enCours(); face(); faceVotes(); if (complet) parcours(); filtres(); classement(); niveauListe(); votants();
}
const voix = (v, seul) => D.vote === "fifa" ? fr(v, v < 1 ? 2 : 1) + " %" + (seul ? "" : " des votes") : v.toLocaleString("fr-FR") + (seul ? "" : " points");
function duel() {
  const a = D.joueurs[0], o = D.officiel[0], v = o && o.id != null ? par(o.id) : null;
  const m = D.joueurs.filter(j => j.rang_votants).sort((x, y) => x.rang_votants - y.rang_votants)[0];
  const cote = o ? `<p class="quoi">Au vote, Ballon d'Or ${D.edition}</p>
      ${v ? `<button class="qui" data-j="${ech(v.id)}">${ech(o.nom)}</button>` : `<p class="qui">${ech(o.nom)}</p>`}
      <p class="pied"><b>${voix(o.points)}</b>${v ? e(v.rang) + " au mérite" : D.niveau === "complet" || o.evalue === false ? "Non évalué par le modèle" : "Hors de notre top 10 au mérite"}</p>`
    : D.en_cours ? `<p class="quoi">Au vote, Ballon d'Or ${D.edition}</p><p class="qui">À venir</p><p class="pied">Le vote aura lieu après la saison</p>`
    : `<p class="quoi">Au vote</p><p class="qui">Édition annulée</p><p class="pied">${m ? `<b>${ech(m.nom)}</b>favori de nos votants simulés, avec ${pct(m.part_votants)} des votes` : "Aucun Ballon d'Or n'a été remis pour cette saison"}</p>`;
  $("duel").innerHTML = `<div class="camp merite"><p class="quoi">Au mérite${D.en_cours ? ", à ce jour" : ""}</p>
      <button class="qui" data-j="${ech(a.id)}">${ech(a.nom)}</button>
      <p class="pied"><b>${pct(a.p1)} de chances d'être 1er${D.en_cours ? " aujourd'hui" : ""}</b>${D.officiel.length ? (a.rang_officiel ? e(a.rang_officiel) + " du vote" : `Absent des ${D.officiel.length} nommés`) : "Score de " + fr(a.score)}</p></div>
    <div class="camp vote">${cote}</div>`;
}
function couverture() {
  const c = D.couverture, n = x => x.toLocaleString("fr-FR");
  $("couverture").hidden = !c;
  if (c) $("couverture").textContent = `En ${D.libelle}, nous avons les statistiques de ${n(c.championnats.avec_statistiques)} matchs de championnat sur ${n(c.championnats.joues)} joués, et de ${n(c.autres.avec_statistiques)} matchs de coupe, d'Europe et de sélection sur ${n(c.autres.joues)}.`;
}
function partiel() {
  $("partiel").hidden = D.detail !== "partiel";
  $("partiel").innerHTML = `<h2>Saison moins détaillée</h2><p class="note">Le calcul est le même que pour les autres saisons, avec moins d'informations. En championnat, tout y est${D.saison < 2015 ? ", sauf au Portugal" : ""}. ${D.saison < 2015 ? "En Ligue des champions, seuls les buts, les passes décisives et une partie des tirs sont connus. " : ""}${D.saison === 2011 ? "La FA Cup manque, et les passes décisives manquent dans les autres coupes nationales et au Portugal" : "En coupe nationale et au Portugal, les passes décisives viennent d'une seconde source ; elles manquent encore en Coupe de France"} : une passe inconnue ne compte ni pour ni contre un joueur.${D.saison === 2011 ? " L'impact sur l'équipe est moins sûr, faute de saisons précédentes." : ""}</p>`;
}
function enCours() {
  const c = D.en_cours;
  $("enCours").hidden = !c;
  if (!c) return;
  const jour = new Date(c.dernier_match + "T12:00:00").toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" });
  $("enCours").innerHTML = `<h2>Saison en cours</h2>
    <div class="avance" role="img" aria-label="${pct(c.avancement)} des matchs de championnat joués"><i style="width:${c.avancement * 100}%"></i></div>
    <p class="note">${c.matchs_joues.toLocaleString("fr-FR")} matchs de championnat sur ${c.matchs_total.toLocaleString("fr-FR")}, jusqu'au ${jour}. Ce classement est provisoire : il dit qui mène, pas qui va gagner.</p>
    <p class="note">Sur les trois dernières saisons, le futur premier était déjà dans les trois premiers fin décembre, et 6 joueurs du top 10 y restaient en moyenne.</p>
    <a class="bouton" href="https://github.com/MaximusDonald/the_best/actions/workflows/saison.yml" target="_blank" rel="noopener">Mettre à jour les résultats</a>
    <p class="legende">Mise à jour automatique chaque lundi soir sur <a href="https://maximusdonald.github.io/the_best/">le site</a>. Le bouton ouvre GitHub : le propriétaire du projet y choisit « Run workflow ».</p>`;
}
function duo(boite, g, d, titres, couleurs) {               // deux listes de dix, un trait relie le même joueur
  const h = innerWidth <= 700 ? 52 : 46;
  const l = (n, x) => `<${x.id != null ? `button data-j="${ech(x.id)}"` : "div"} class="rang"><span class="n">${n}</span><span class="t"><span>${ech(x.nom)}</span><small>${x.sous}</small></span></${x.id != null ? "button" : "div"}>`;
  let traits = "";
  g.forEach((j, i) => {
    const k = d.findIndex(o => o.id != null && o.id === j.id), y = 30 + h * (i + .5);
    if (k >= 0) { const z = 30 + h * (k + .5); traits += `<path data-l="${ech(j.id)}" d="M4 ${y}C50 ${y} 50 ${z} 96 ${z}" vector-effect="non-scaling-stroke"/>`; }
  });
  const pts = (x, L, c) => L.map((_, i) => `<circle cx="${x}" cy="${30 + h * (i + .5)}" r="5" fill="var(${c})"/>`).join("");
  boite.innerHTML = `<div class="g"><h3>${titres[0]}</h3>${g.map((x, i) => l(i + 1, x)).join("")}</div>
    <div class="lien"><svg viewBox="0 0 100 ${30 + h * 10}" preserveAspectRatio="none" aria-hidden="true">${traits}</svg>
      <svg aria-hidden="true"><g>${pts("4%", g, couleurs[0])}${pts("96%", d, couleurs[1])}</g></svg></div>
    <div class="d"><h3>${titres[1]}</h3>${d.map((x, i) => l(i + 1, x)).join("")}</div>`;
  boite.querySelectorAll("[data-j]").forEach(b => {
    const t = oui => boite.querySelectorAll("[data-j],[data-l]").forEach(x => x.classList.toggle("actif", oui && (x.dataset.j ?? x.dataset.l) === b.dataset.j));
    b.onpointerenter = b.onfocus = () => t(true); b.onpointerleave = b.onblur = () => t(false);
  });
}
function statutVotants() {
  return { hors_edition: "Ce modèle a appris sur les autres éditions, sans voir celle-ci.", ancienne: `Ce modèle a appris sur les éditions 2018 à 2026, sans voir celle-ci.${D.vote === "fifa" ? " Le vote était alors celui de la FIFA : capitaines, sélectionneurs et journalistes jugeaient l'année civile." : ""}`, annulee: "L'édition a été annulée : voici le vote que le modèle imagine." }[D.votants.statut];
}
function faceVotes() {
  const P = D.joueurs.filter(j => j.rang_votants && j.part_votants != null).sort((a, b) => a.rang_votants - b.rang_votants).slice(0, 10), R = D.officiel.slice(0, 10);
  const oui = R.length > 0 && P.length > 0;
  $("votesBloc").hidden = !oui;
  if (!oui) return;
  const v = R[0].id != null && par(R[0].id), n = P.filter(j => R.some(o => o.id === j.id)).length;
  $("votesNote").textContent = `À gauche, le vote que notre modèle attendait, d'après la saison, les titres et la renommée. À droite, le vrai. ${v && v.rang_votants === 1 ? `Il avait le bon vainqueur, ${v.nom}` : v && v.rang_votants ? `Il attendait ${P[0].nom} ; le vainqueur, ${v.nom}, était prévu ${e(v.rang_votants)}` : `Il attendait ${P[0].nom} ; le vainqueur, ${R[0].nom}, n'est pas évalué`}, et ${n} des dix premiers.`;
  duo($("faceVotes"), P.map(j => ({ nom: j.nom, id: j.id, sous: `${pct(j.part_votants)}, ${j.rang_officiel ? e(j.rang_officiel) + " en réalité" : "non nommé"}` })),
    R.map(o => { const j = o.id != null && par(o.id); return { nom: o.nom, id: j ? o.id : null, sous: voix(o.points).replace(" points", " pts").replace(" des votes", "") + (j ? j.rang_votants ? `, prévu ${e(j.rang_votants)}` : "" : ", non évalué") }; }), ["Vote prévu", "Vote réel"], ["--gris", "--mOr"]);
  $("votesLegende").textContent = statutVotants() + " Les gardiens et les joueurs d'autres championnats ne sont pas évalués.";
}
function face() {
  $("ecarts").hidden = !D.officiel.length;
  if (!D.officiel.length) return;
  const g = D.joueurs.slice(0, 10), d = D.officiel.slice(0, 10);
  const cr = D.votants.correlation_merite;
  $("ecartsNote").textContent = `Joueurs présents dans les deux top 10 : ${g.filter(j => d.some(o => o.id === j.id)).length}. Un trait relie chacun d'eux ; touche un nom pour ouvrir sa fiche.`;
  duo($("face"), g.map(j => ({ nom: j.nom, id: j.id, sous: D.officiel.length && !j.rang_officiel ? "non nommé" : e(j.rang_officiel) + " du vote" })), d.map(o => { const j = o.id != null && par(o.id);
    return { nom: o.nom, id: j ? o.id : null, sous: j ? e(j.rang) + " au mérite" : D.niveau === "complet" || o.evalue === false ? "non évalué" : "hors de notre top 10" }; }), ["Mérite", `Ballon d'Or ${D.edition}`], ["--mBleu", "--mOr"]);
  $("faceLegende").textContent = "Un milieu ou un défenseur bien plus haut au vote n'est pas forcément surcoté : notre modèle voit mal le travail défensif." +
    (cr != null ? ` Accord entre les deux classements, parmi les nommés : ${fr(cr, 2)} sur 1.` : "");
}

/* ---------- film de la saison ---------- */
window.Outils = { $, ech, fr, signe, pct, e, POSTES, VOLETS, CLUB, COMP, courbe, bulle, json };
function parcours() {
  const reste = D.joueurs.filter(j => j.parcours && !choisis.includes(j.id));
  $("puces").innerHTML = choisis.map((id, k) => `<button class="puce" style="--c:var(--j${k})" data-x="${ech(id)}" aria-label="Retirer ${ech(par(id).nom)}"><i></i>${ech(par(id).nom)} <b>×</b></button>`).join("") +
    (choisis.length < 3 ? `<select id="ajoute" aria-label="Ajouter un joueur"><option value="">Ajouter un joueur</option>${reste.map(j => `<option value="${ech(j.id)}">${ech(j.nom)}</option>`).join("")}</select>` : "");
  $("puces").querySelectorAll("[data-x]").forEach(b => b.onclick = () => { choisis = choisis.filter(i => i !== b.dataset.x); parcours(); });
  if ($("ajoute")) $("ajoute").onchange = ev => { choisis.push(ev.target.value); parcours(); };
  courbe($("parcours"), choisis.map((id, k) => ({ j: par(id), c: `var(--j${k})` })), choisis.length + " joueurs");
}
function courbe(boite, series, titre) {
  const L = boite.clientWidth, H = boite.clientHeight;
  if (!series.length || !L) { boite.innerHTML = `<p class="vide">Ajoute un joueur pour voir sa courbe.</p>`; return; }
  const t = s => Date.parse(s + "T12:00:00");
  const S_ = series.map(({ j, c }) => { let q = 0; return { j, c, p: j.parcours.map(m => ({ x: t(m[0]), y: q += m[1], m })) }; });
  const tous = S_.flatMap(s => s.p), x0 = Math.min(...tous.map(p => p.x)), x1 = Math.max(...tous.map(p => p.x), x0 + 1);
  let y0 = Math.min(0, ...tous.map(p => p.y)), y1 = Math.max(1, ...tous.map(p => p.y));
  const pas = [.5, 1, 2, 5, 10, 20, 50].find(p => (y1 - y0) / p <= 6) || 100;
  y0 = Math.floor(y0 / pas) * pas; y1 = Math.ceil(y1 / pas) * pas;
  const g = 34, dr = L > 620 && series.length > 1 ? 130 : 14, X = v => g + (v - x0) / (x1 - x0) * (L - g - dr), Y = v => 10 + (y1 - v) / (y1 - y0) * (H - 40);
  let s = "";
  for (let v = y0; v <= y1 + 1e-9; v += pas) s += `<line class="${Math.abs(v) < 1e-9 ? "zero" : "grille"}" x1="${g}" x2="${L - dr}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${g - 8}" y="${Y(v) + 4}" text-anchor="end">${fr(v, pas < 1 ? 1 : 0)}</text>`;
  const d = new Date(x0); d.setDate(1); d.setMonth(d.getMonth() + 1);
  const mois = Math.max(L < 520 ? 3 : 2, Math.ceil((x1 - x0) / 2.63e9 / (L < 520 ? 4 : 7)));
  for (; d < x1; d.setMonth(d.getMonth() + mois)) s += `<text x="${X(+d)}" y="${H - 6}" text-anchor="middle">${d.toLocaleDateString("fr-FR", mois > 3 ? { month: "short", year: "2-digit" } : { month: "short" })}</text>`;
  const fins = [];
  S_.forEach(k => {
    const f = k.p.at(-1);
    s += `<path d="M${X(k.p[0].x)} ${Y(0)}${k.p.map(p => `L${X(p.x).toFixed(1)} ${Y(p.y).toFixed(1)}`).join("")}" fill="none" stroke="${k.c}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/><circle cx="${X(f.x)}" cy="${Y(f.y)}" r="4.5" fill="${k.c}" stroke="var(--fond)" stroke-width="2"/>`;
    fins.push({ y: Y(f.y), x: X(f.x), k });
  });
  fins.sort((a, b) => a.y - b.y);
  if (dr > 20 && fins.every((f, i) => !i || f.y - fins[i - 1].y > 17)) fins.forEach(f => s += `<text class="nom" x="${f.x + 10}" y="${f.y + 5}">${ech(f.k.j.nom.split(" ").at(-1))}</text>`);
  boite.innerHTML = `<svg role="img" aria-label="Apport cumulé : ${ech(S_.map(k => k.j.nom + " " + fr(k.p.at(-1).y)).join(", "))}">${s}<line class="viseur" y1="10" y2="${H - 30}" visibility="hidden"/></svg>`;
  const vis = boite.querySelector(".viseur");
  boite.onpointermove = boite.onpointerdown = ev => {
    const r = boite.getBoundingClientRect(), v = x0 + (ev.clientX - r.left - g) / (L - g - dr) * (x1 - x0);
    const ps = S_.map(k => ({ k, p: k.p.reduce((a, b) => Math.abs(b.x - v) < Math.abs(a.x - v) ? b : a) }));
    const pr = ps.reduce((a, b) => Math.abs(b.p.x - v) < Math.abs(a.p.x - v) ? b : a), px = X(pr.p.x);
    vis.setAttribute("x1", px); vis.setAttribute("x2", px); vis.setAttribute("visibility", "visible");
    const m = pr.p.m;
    bulle(ev, `${new Date(pr.p.x).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" })}<br>${ech(pr.k.j.nom)}, ${COMP[m[4]].toLowerCase()} : ${m[2]} but${m[2] > 1 ? "s" : ""}, ${m[3]} passe${m[3] > 1 ? "s" : ""} (${signe(m[1])})` +
      ps.map(({ k }) => { const q = k.p.filter(p => p.x <= pr.p.x).at(-1); return `<div style="--c:${k.c}"><i></i>${ech(k.j.nom)} : ${fr(q ? q.y : 0)}</div>`; }).join(""));
  };
  boite.onpointerleave = () => { $("bulle").hidden = true; vis.setAttribute("visibility", "hidden"); };
}
function bulle(ev, html) {
  const b = $("bulle"), hote = $("fiche").open ? $("fiche") : document.body;
  if (b.parentNode !== hote) hote.append(b);                // au-dessus de la fiche quand elle est ouverte
  b.innerHTML = html; b.hidden = false;
  b.style.left = Math.max(8, Math.min(ev.clientX + 14, innerWidth - b.offsetWidth - 8)) + "px";
  b.style.top = Math.max(8, ev.clientY - b.offsetHeight - 14) + "px";
}

/* ---------- classement ---------- */
function filtres() {
  const c = [...new Set(D.joueurs.map(j => j.championnat).filter(Boolean))].sort(), avant = $("championnat").value;
  $("championnat").innerHTML = `<option value="">Tous</option>` + c.map(x => `<option>${ech(x)}</option>`).join("");
  $("championnat").value = c.includes(avant) ? avant : "";
  $("champLabel").hidden = c.length < 2 || D.niveau !== "complet";
  $("filtres").hidden = D.joueurs.length <= 10;
  if ($("filtres").hidden) { $("cherche").value = $("poste").value = $("championnat").value = ""; }
  $("classementNote").textContent = "Le score compte les buts créés au-dessus de l'attendu, à poste, équipe et adversaire comparables. Les grands matchs pèsent plus." +
    " Championnats, coupes et sélections comptent : on juge les matchs joués, pas les titres." +
    (D.saison < 2022 ? " Pour cette saison, la source n'a pas tous les matchs de coupe en Italie et en France." : "") +
    (D.niveau === "complet" ? ` ${D.candidats} joueurs évalués.` : " Liste partielle : les statistiques complètes arrivent avec le calcul détaillé.");
}
function classement() {
  const q = $("cherche").value.trim().toLowerCase().normalize("NFD").replace(/\p{M}/gu, ""), p = $("poste").value, c = $("championnat").value;
  const L = D.joueurs.filter(j => (!q || j.nom.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").includes(q)) && (!p || j.poste === p) && (!c || j.championnat === c));
  const max = D.joueurs[0].score;
  $("classement").innerHTML = L.length ? `<div class="ligne tete"><span>Rang</span><span>Joueur</span><span>Score au mérite</span><span class="c">Être 1er</span><span class="c">Au vote</span></div>` +
    L.slice(0, montres).map(j => `<button class="ligne" data-j="${ech(j.id)}"><span class="n">${j.rang}</span>
      <span class="j">${ech(j.nom)}<small>${ech([POSTES[j.poste], j.championnat, j.buts != null ? `${j.buts} buts, ${j.passes} passes` : ""].filter(Boolean).join(", "))}</small></span>
      <span class="v"><i style="width:${Math.max(0, j.score / max * 78)}%"></i>${fr(j.score)}</span>
      <span class="c c1"><em>Être 1er : </em>${pct(j.p1)}</span><span class="c c2"><em>Vote : </em>${j.rang_officiel ? e(j.rang_officiel) : D.officiel.length ? "non nommé" : D.en_cours ? "à venir" : "annulé"}</span></button>`).join("")
    : `<p class="vide">Aucun joueur ne correspond. Efface un filtre pour élargir la recherche.</p>`;
  $("plus").hidden = L.length <= montres;
}

/* ---------- niveau ---------- */
function niveauListe() {
  const L = D.niveaux;
  $("niveauBloc").hidden = !L;
  if (!L) return;
  const max = L[0].niveau;
  $("niveauNote").textContent = `Le mérite juge la saison. Le niveau offensif dit ce que vaut un joueur ${D.en_cours ? "aujourd'hui" : "à la fin de la saison"} devant le but et à la passe, avec une mémoire d'environ un an et demi : le passé récent compte plus que l'ancien. La défense n'y est pas. Il se lit en buts et passes de plus qu'un joueur moyen à son poste, pour 10 matchs.`;
  $("niveaux").innerHTML = L.slice(0, montresN).map(x => {
    const j = x.id != null && par(x.id), d = x.debut == null ? null : x.niveau - x.debut;
    const t = `<span class="n">${x.rang}</span><span class="j">${ech(x.nom)}<small>${ech([POSTES[x.poste], CLUB[x.club] || x.club].filter(Boolean).join(", "))}</small></span>
      <span class="v"><i style="width:${Math.max(0, x.niveau / max * 70)}%"></i>${signe(x.niveau)}</span>
      <span class="ev">${d == null ? "" : Math.abs(d) < .3 ? "Stable depuis août" : `${signe(d)} depuis août`}${j ? `, ${e(j.rang)} au mérite` : ""}</span>`;
    return j ? `<button class="ligneN" data-j="${ech(x.id)}">${t}</button>` : `<div class="ligneN">${t}</div>`;
  }).join("");
  $("plusNiveaux").hidden = L.length <= montresN;
}
function niveauFiche(j) {
  const n = j.niveau;
  if (!n) return "";
  const avis = { haut: "au-dessus de son niveau", egal: "à son niveau", bas: "en dessous de son niveau" };
  return `<div><h3>Son niveau offensif, match après match</h3><div class="graphe" id="ficheNiveau" style="height:200px"></div>
    <p class="petit">${n.rang ? `${e(n.rang)} sur ${n.sur} ${D.en_cours ? "aujourd'hui" : "en fin de saison"}. ` : ""}En buts et passes de plus qu'un joueur moyen à son poste, pour 10 matchs. Chaque point marque le début d'une compétition.</p>
    ${n.rendez_vous.map(r => `<div class="rdv"><strong>${ech(r.titre)}</strong><span>Niveau la veille : ${signe(r.niveau)}${r.rang ? ` (${e(r.rang)})` : ""}. Il y a joué à ${signe(r.fait)} en ${r.matchs} match${r.matchs > 1 ? "s" : ""}, <b class="${r.avis}">${avis[r.avis]}</b>.${r.avance ? ` Pour amener le ballon près du but adverse : ${e(r.avance[0])} milieu sur ${r.avance[1]}, par match joué.` : ""}</span></div>`).join("")}</div>`;
}
function courbeNiveau(boite, n) {
  const L = boite.clientWidth, H = boite.clientHeight, t = s => Date.parse(s + "T12:00:00"), P = n.courbe.map(([d, y]) => ({ x: t(d), y }));
  if (!L || P.length < 2) { boite.innerHTML = `<p class="vide">Pas assez de matchs pour tracer sa courbe.</p>`; return; }
  const R = n.rendez_vous.map(r => ({ x: t(r.date), y: r.niveau, r })), x0 = P[0].x, x1 = P.at(-1).x, ys = [...P, ...R].map(p => p.y);
  let y0 = Math.min(0, ...ys), y1 = Math.max(1, ...ys);
  const pas = [.5, 1, 2, 5].find(p => (y1 - y0) / p <= 5) || 10;
  y0 = Math.floor(y0 / pas) * pas; y1 = Math.ceil(y1 / pas) * pas;
  const g = 34, X = v => g + (v - x0) / (x1 - x0) * (L - g - 14), Y = v => 10 + (y1 - v) / (y1 - y0) * (H - 40);
  let s = "";
  for (let v = y0; v <= y1 + 1e-9; v += pas) s += `<line class="${Math.abs(v) < 1e-9 ? "zero" : "grille"}" x1="${g}" x2="${L - 14}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${g - 8}" y="${Y(v) + 4}" text-anchor="end">${fr(v, pas < 1 ? 1 : 0)}</text>`;
  const d = new Date(x0); d.setDate(1); d.setMonth(d.getMonth() + 1);
  for (; d < x1; d.setMonth(d.getMonth() + 3)) s += `<text x="${X(+d)}" y="${H - 6}" text-anchor="middle">${d.toLocaleDateString("fr-FR", { month: "short" })}</text>`;
  s += `<path d="M${P.map(p => `${X(p.x).toFixed(1)} ${Y(p.y).toFixed(1)}`).join("L")}" fill="none" stroke="var(--j0)" stroke-width="2" stroke-linejoin="round"/>`;
  s += R.map(p => `<circle cx="${X(Math.max(x0, p.x))}" cy="${Y(p.y)}" r="5" fill="var(--j0)" stroke="var(--fond)" stroke-width="2"/>`).join("");
  boite.innerHTML = `<svg role="img" aria-label="Niveau de ${signe(P[0].y)} en début de saison à ${signe(P.at(-1).y)}">${s}</svg>`;
  boite.onpointermove = boite.onpointerdown = ev => {
    const v = x0 + (ev.clientX - boite.getBoundingClientRect().left - g) / (L - g - 14) * (x1 - x0), p = P.reduce((a, b) => Math.abs(b.x - v) < Math.abs(a.x - v) ? b : a);
    bulle(ev, `${new Date(p.x).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" })}<br>Niveau : ${signe(p.y)}`);
  };
  boite.onpointerleave = () => { $("bulle").hidden = true; };
}

/* ---------- par poste ---------- */
const jauges = (poste, q) => { const w = P6.poids[poste];       // les qualités qui comptent vraiment à ce poste, la plus lourde d'abord
  return `<span class="jauges">${Object.entries(P6.qualites).map(([k, n], i) => [n, q[i], w[k]]).filter(x => x[2] >= 10 && x[1] != null).sort((a, b) => b[2] - a[2]).map(([n, v]) => `<span class="jauge"><span>${n}</span><span class="fond"><i style="width:${v}%"></i></span><span>${v}</span></span>`).join("")}</span>`; };
function postes() {
  const s = P6?.saisons[D.saison], cours = D.en_cours;
  $("modes").querySelectorAll("button").forEach(b => { b.setAttribute("aria-pressed", b.dataset.m === mode); b.onclick = () => { location.hash = `#${b.dataset.m}-${S}`; }; });
  $("xi").hidden = $("xiDetail").hidden = mode !== "onze" || !s;
  $("postesTitre").textContent = mode === "onze" ? "Le XI de la saison" : "Le Ballon d'Or de chaque poste";
  document.querySelector(".terrain").hidden = mode === "onze";
  if (mode === "onze") { $("onze").hidden = $("posteDetail").hidden = true; return equipe(s); }
  $("postesIntro").textContent = s ? `Le meilleur joueur de ${D.libelle} à chaque poste${cours ? ", à ce jour" : ""}, jugé sur les qualités de son poste et non sur le classement général. Touche un poste pour voir le classement.` : "Pas encore disponible pour cette saison.";
  $("posteDetail").hidden = $("onze").hidden = !s;
  if (!s) return;
  $("onze").innerHTML = TERRAIN.map(([p, c]) => { const j = s.postes[p].joueurs[0];
    return `<button class="${c}" data-p="${p}" aria-pressed="${p === posteVu}"><small>${p}</small><b>${ech(j.nom)}</b><small>${ech(CLUB[j.club] || j.club)}</small></button>`; }).join("");
  $("onze").querySelectorAll("button").forEach(b => b.onclick = () => { posteVu = b.dataset.p; montresP = 10; postes(); if (innerWidth <= 700) $("posteDetail").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth" }); else $("onze").querySelector(`[data-p="${posteVu}"]`).focus({ preventScroll: true }); });
  const g = s.postes[posteVu], L = g.joueurs, a = L[0], w = Object.entries(P6.poids[posteVu]).filter(x => x[1] >= 10).sort((x, y) => y[1] - x[1]).map(([k, v]) => `${P6.qualites[k].toLowerCase()} ${v}\u00a0%`);
  const o = D.officiel.find(o => o.id != null && s.profils[o.id]?.poste === posteVu), ro = o && s.profils[o.id];
  $("posteNom").textContent = PLURIEL[posteVu];
  $("postesNote").textContent = `${a.nom} ${cours ? "mène" : "l'emporte"} parmi ${g.effectif} joueurs. ${a.premier >= .995 ? "Il reste premier quels que soient les poids" : `Il est premier dans ${pct(a.premier)} des calculs quand on change les poids${L.some(j => j.premier > a.premier) ? ` ; ${L.reduce((x, y) => y.premier > x.premier ? y : x).nom} l'est plus souvent (${pct(Math.max(...L.map(j => j.premier)))}), donc rien n'est joué` : ""}`}.` +
    (o ? ` Au vrai Ballon d'Or, le mieux voté de ce poste est ${o.nom}, ${e(o.rang)}${o.id === a.id ? "" : ro.rang ? ` : il est ${e(ro.rang)} ici` : ""}.` : D.officiel.length ? " Aucun joueur de ce poste n'était nommé au vrai Ballon d'Or." : "") +
    ` Ce qui compte le plus : ${w.join(", ")}. Une note de 90 veut dire : mieux que 90 % des joueurs du poste.`;
  $("postes").innerHTML = L.slice(0, montresP).map(j => {
    const v = j.id && par(j.id), off = v && v.rang_officiel;
    const t = `<span class="n">${j.rang}</span><span class="j">${ech(j.nom)}<small>${ech([CLUB[j.club] || j.club, j.minutes.toLocaleString("fr-FR") + " min"].join(", "))}<br>${j.bas === j.haut ? `${e(j.bas)} dans presque tous les calculs` : `Entre ${e(j.bas)} et ${e(j.haut)} selon les poids`}${off ? `<br>${e(off)} au Ballon d'Or` : ""}</small></span>${jauges(posteVu, j.qualites)}`;
    return v ? `<button class="ligneP" data-j="${ech(j.id)}">${t}</button>` : `<div class="ligneP">${t}</div>`;
  }).join("");
  $("plusPostes").hidden = L.length <= montresP;
}

/* ---------- XI de la saison ---------- */
const _4 = [[-.8, .315], [-.27, .185], [.27, .185], [.8, .315]], _3 = [[-.58, .22], [0, .18], [.58, .22]], _2 = [[-.34, .85], [.34, .85]];
const PLACES = {                                             // largeur de -1 à 1, profondeur de 0 (notre but) à 1
  "4-3-3": [..._4, [-.54, .52], [0, .43], [.54, .52], [-.74, .77], [0, .86], [.74, .77]], "4-2-3-1": [..._4, [-.34, .45], [.34, .45], [-.76, .67], [0, .64], [.76, .67], [0, .88]],
  "4-4-2": [..._4, [-.82, .6], [-.3, .48], [.3, .48], [.82, .6], ..._2], "4-3-1-2": [..._4, [-.56, .48], [0, .41], [.56, .48], [0, .615], ..._2],
  "3-5-2": [..._3, [-.85, .5], [-.3, .42], [.3, .42], [.85, .5], [0, .635], ..._2], "3-4-3": [..._3, [-.85, .52], [-.3, .43], [.3, .43], [.85, .52], [-.72, .76], [0, .86], [.72, .76]] };
const MAILLOT = `<path d="M20 5 8 10 2 22l9 5 3-4v28h28V23l3 4 9-5-6-12-12-5c-2 4-5 6-8 6s-6-2-8-6Z"/>`;
let presente = "";                                          // la dernière équipe déjà présentée, pour ne rejouer l'entrée qu'à chaque nouvelle saison
function pelouse(boite) {                                    // terrain vu de derrière notre but, tracé en perspective
  const L = boite.clientWidth, H = L <= 560 ? L * 1.72 : Math.min(L * 1.12, 860), k = .42, haut = 26, bas = H - 34;
  boite.style.height = H + "px";
  const P = (u, v) => { const s = 1 / (1 + k * v); return [L / 2 + u * (L / 2 - 6) * s, bas - (bas - haut) * v * (1 + k) * s]; };
  const l = (...p) => "M" + p.map(([u, v]) => P(u, v).map(n => n.toFixed(1)).join(" ")).join("L"), arc = (u0, v0, a, b, r = .27, q = .087) => l(...Array.from({ length: 41 }, (_, i) => { const t = a + (b - a) * i / 40; return [u0 + r * Math.cos(t), v0 + q * Math.sin(t)]; }));
  const cadre = (x, v0, v1) => l([-x, v0], [-x, v1], [x, v1], [x, v0]), pi = Math.PI, point = (u, v) => { const [x, y] = P(u, v); return `<ellipse cx="${x}" cy="${y}" rx="3" ry="2"/>`; };
  const bandes = Array.from({ length: 12 }, (_, i) => { const y = P(0, i / 12)[1], z = P(0, (i + 1) / 12)[1]; return `<rect y="${z}" width="${L}" height="${y - z + .5}" fill="var(--herbe${i % 2})"/>`; }).join("");
  const cage = v => { const h = 20 / (1 + k * v), [x0, y] = P(-.11, v), [x1] = P(.11, v); return `<path class="cage" d="M${x0} ${y}V${y - h}H${x1}V${y}"/>`; };
  boite.querySelector("svg")?.remove();
  boite.insertAdjacentHTML("afterbegin", `<svg viewBox="0 0 ${L} ${H}" aria-hidden="true"><rect width="${L}" height="${H}" fill="var(--herbe0)"/>${bandes}<g class="lignes"><path d="${l([-1, 0], [-1, 1], [1, 1], [1, 0])}Z"/><path d="${l([-1, .5], [1, .5])}"/><path d="${arc(0, .5, 0, 2 * pi)}Z"/>
    <path d="${cadre(.59, 0, .157)}"/><path d="${cadre(.27, 0, .052)}"/><path d="${cadre(.59, 1, .843)}"/><path d="${cadre(.27, 1, .948)}"/><path d="${arc(0, .105, .64, pi - .64)}"/><path d="${arc(0, .895, pi + .64, 2 * pi - .64)}"/></g>
    <g fill="#fff">${point(0, .5)}${point(0, .105)}${point(0, .895)}</g>${cage(1)}${cage(0)}</svg>`);
  return P;
}
function equipe(s) {
  const O = s?.onze;
  $("postesIntro").textContent = O ? `Les onze meilleurs joueurs de ${D.libelle}${D.en_cours ? ", à ce jour" : ""}, chacun à un poste qu'il a vraiment occupé. Un joueur polyvalent change de poste si l'équipe y gagne.` : "Pas encore disponible pour cette saison.";
  if (!O) { $("xi").hidden = $("xiDetail").hidden = true; return; }
  const f = formation || O.retenue, E = O.formations[f], g = O.gardiens[0], tri = Object.entries(O.formations).sort((a, b) => b[1].total - a[1].total), bas = p => p.charAt(0).toLowerCase() + p.slice(1);
  const X = [...(g ? [{ ...g, place: [0, .035], but: true }] : []), ...E.joueurs.map((j, i) => ({ ...j, place: PLACES[f][i] }))].map(x => ({ ...x, cle: x.nom + "|" + x.club, id: x.id && par(x.id) ? x.id : null, bouge: x.habituel && x.habituel !== x.poste }));
  $("formations").innerHTML = tri.map(([n]) => `<button data-f="${n}" aria-pressed="${n === f}">${n}</button>`).join("") + `<button data-f="">Au hasard</button>`;
  $("formations").querySelectorAll("button").forEach(b => b.onclick = () => { const L = Object.keys(O.formations).filter(n => n !== f); formation = b.dataset.f || L[Math.floor(Math.random() * L.length)]; equipe(s); $("formations").querySelector(`[data-f="${b.dataset.f ? formation : ""}"]`).focus({ preventScroll: true }); });
  // le terrain : un joueur gardé d'une formation à l'autre se déplace, les autres entrent ligne par ligne
  const boite = $("pelouse"), P = pelouse(boite), calme = matchMedia("(prefers-reduced-motion:reduce)").matches, neuf = presente !== String(D.saison), avant = {};
  if (neuf) boite.querySelectorAll(".joueur").forEach(n => n.remove());
  boite.querySelectorAll(".joueur").forEach(n => { avant[n.dataset.cle] = n; });
  for (const c in avant) if (!X.some(x => x.cle === c)) avant[c].remove();
  X.forEach(x => {
    const [gx, y] = P(...x.place), mots = x.nom.split(" "), nom = mots.length > 1 ? mots.slice(1).join(" ") : x.nom, connu = avant[x.cle], n = document.createElement(x.id ? "button" : "div");
    n.className = "joueur" + (x.but ? " gardien" : "") + (nom.split(/[ -]/).some(m => m.length > 9) ? " long" : ""); n.dataset.cle = x.cle; if (x.id) n.dataset.j = x.id;
    n.style.left = gx + "px"; n.style.top = y + "px";
    n.innerHTML = `<svg viewBox="0 0 56 54" aria-hidden="true">${MAILLOT}<text x="28" y="39" text-anchor="middle">${x.numero ?? ""}</text></svg><span class="plaque">${mots.length > 1 ? `<small>${ech(mots[0])}</small>` : ""}<b>${ech(nom)}</b></span>${x.bouge ? `<span class="ailleurs">${ech(x.poste)}</span>` : ""}`;
    const de = connu && [parseFloat(connu.style.left) - gx, parseFloat(connu.style.top) - y];
    connu ? connu.replaceWith(n) : boite.append(n);
    if (calme) return;
    if (de) n.animate([{ translate: `${de[0]}px ${de[1]}px` }, { translate: "0 0" }], { duration: 650, easing: "cubic-bezier(.3,.8,.3,1)" });
    else n.animate([{ opacity: 0, translate: "0 34px" }, { opacity: 1, translate: "0 0" }], { duration: 420, delay: neuf ? x.place[1] * 1300 : 250, fill: "backwards", easing: "ease-out" });
  });
  presente = String(D.saison);
  // la feuille de match
  const ordre = [["Gardien", x => x.but], ["Défense", x => !x.but && /^(Latéral|Défenseur)/.test(x.poste)], ["Milieu", x => /^Milieu/.test(x.poste)], ["Attaque", x => /^(Ailier|Avant)/.test(x.poste)]];
  $("compo").innerHTML = `<h3>La composition en ${f}</h3>` + ordre.map(([t, q]) => { const L = X.filter(q); return L.length ? `<h4>${t}</h4><ul>${L.map(x => { const c = `<span class="no">${x.numero ?? ""}</span><span><b>${ech(x.nom)}</b><small>${ech(CLUB[x.club] || x.club)}, ${bas(x.poste)}${x.bouge ? ` <em>(d'habitude ${bas(x.habituel)})</em>` : ""}</small></span>`;
    return `<li>${x.id ? `<button data-j="${ech(x.id)}">${c}</button>` : `<div>${c}</div>`}</li>`; }).join("")}</ul>` : ""; }).join("");
  $("xiNom").textContent = f + (f === O.retenue ? ", la meilleure formation" : "");
  const rang = tri.findIndex(([n]) => n === f) + 1, ecart = tri[0][1].total - (f === O.retenue ? tri[1][1].total : E.total);
  $("xiNote").textContent = f === O.retenue ? `C'est la formation où les dix joueurs de champ totalisent le plus : ${fr(E.total)} points, ${ecart < .5 ? `à peine plus que le ${tri[1][0]} (${fr(tri[1][1].total)})` : `contre ${fr(tri[1][1].total)} pour le ${tri[1][0]}`}. Un point vaut un écart-type au-dessus de la moyenne du poste.` : `Avec cette formation, les dix joueurs de champ totalisent ${fr(E.total)} points : ${e(rang)} choix sur ${tri.length}, derrière le ${O.retenue} (${fr(tri[0][1].total)}).`;
  $("xiGardien").textContent = g ? `Gardien : ${g.nom}. D'après la qualité des tirs cadrés subis, il a évité ${fr(g.evites)} buts. Suivent ${O.gardiens.slice(1).map(x => `${x.nom} (${fr(x.evites)})`).join(" et ")}.` : "";
}

/* ---------- votants ---------- */
function votants() {
  const M = Object.entries(D.multiplicateurs).filter(([k]) => CRITERES[k]).sort((a, b) => b[1] - a[1]).slice(0, 8), mx = M[0][1];
  $("criteres").innerHTML = `<h3>Effet sur les votes</h3>` + M.map(([k, v]) => `<div class="barreR"><span>${CRITERES[k]}</span><span class="b"><i style="width:${v / mx * 72}%"></i>× ${fr(v)}</span></div>`).join("") +
    `<p><strong>Une saison sans titre, sans prix de meilleur buteur et sans record divise les votes par ${fr(1 / D.multiplicateurs.saison_vide, 0)} environ.</strong></p>` +
    `<p>Le triplé n'ajoute rien de visible une fois la Ligue des champions comptée.</p>`;
  $("previsions").hidden = D.officiel.length > 0;           // vote connu : le face-à-face plus haut suffit
  const P = D.joueurs.filter(j => j.part_votants != null).sort((a, b) => a.rang_votants - b.rang_votants).slice(0, 6);
  $("previsions").innerHTML = `<h3>Le vote prévu pour ${D.edition}</h3>` + (P.length ? P.map(j => `<div class="barreR"><span>${ech(j.nom)}</span><span class="b"><i style="width:${j.part_votants / P[0].part_votants * 40}%"></i>${pct(j.part_votants)}</span></div>`).join("") +
    `<p>${statutVotants()}</p>` : `<p>${D.en_cours ? "Les titres et les prix pèsent trop lourd dans les votes pour prévoir dès maintenant. La prévision viendra à la fin de la saison." : "La prévision de cette édition arrive avec le calcul détaillé."}</p>`);
}

/* ---------- fiche ---------- */
function palmares(j) {
  if (D.en_cours) return "";                                 // titres et prix : connus en fin de saison
  const t = T[D.saison]?.[j.id];
  if (!Object.keys(T).length) return "";
  const G = [["club", "En club"], ["selection", "En sélection"], ["prix", "Prix individuels"], ["records", "Records"]].filter(([k]) => t?.[k]);
  return `<div><h3>Palmarès de la saison</h3>${G.length ? `<dl class="palmares">${G.map(([k, n]) => `<dt>${n}</dt><dd><ul>${t[k].map(x => `<li>${ech(x)}</li>`).join("")}</ul></dd>`).join("")}</dl>` : `<p>Aucun titre ni prix parmi ceux que nous suivons.</p>`}
    <p class="petit">Pour information : le palmarès n'entre pas dans le score au mérite.</p></div>`;
}
function fiche(id) {
  const j = par(id);
  if (!j) return;
  const c = [["Score au mérite", fr(j.score)], ["Chances d'être 1er", pct(j.p1)], j.p10 != null && ["Chances d'être dans les 10", pct(j.p10)], j.fourchette && ["Rang probable", j.fourchette[0] === j.fourchette[1] ? e(j.fourchette[0]) : `${j.fourchette[0]} à ${j.fourchette[1]}`],
    j.minutes != null && ["Minutes", j.minutes.toLocaleString("fr-FR")], j.buts != null && ["Buts" + (j.penaltys ? `, dont ${j.penaltys} penaltys` : ""), j.buts], j.passes != null && ["Passes décisives", j.passes],
    D.officiel.length && ["Rang au Ballon d'Or", j.rang_officiel ? e(j.rang_officiel) : "Non nommé"], j.points > 0 && [D.vote === "fifa" ? "Part des votes" : "Points reçus", voix(j.points, true)], j.rang_votants && ["Rang prévu au vote", e(j.rang_votants)]].filter(Boolean);
  let h = `<div class="fTete"><button class="fermer" aria-label="Fermer la fiche">×</button><h2 id="ficheNom">${ech(j.nom)}</h2><p>${ech([e(j.rang) + " au mérite en " + D.libelle + (D.en_cours ? ", à ce jour" : ""), POSTES[j.poste] && POSTES[j.poste].toLowerCase(), CLUB[j.club] || j.club || j.championnat].filter(Boolean).join(", "))}</p></div>
    <div class="fCorps"><div class="chiffres">${c.map(([a, b]) => `<div><b>${b}</b>${a}</div>`).join("")}</div>${j.fourchette ? `<p class="petit">Rang probable : dans 9 calculs sur 10, quand on retire des matchs au sort et qu'on change les poids, il finit entre ces deux places.</p>` : ""}`;
  h += `<a class="bouton" href="#analyse/${encodeURIComponent(j.id)}//${D.saison}">Voir son analyse complète</a>`;
  h += palmares(j);
  const pr = P6?.saisons[D.saison]?.profils[j.id];
  if (pr) h += `<div><h3>Son profil : ${pr.poste.toLowerCase()}</h3>${jauges(pr.poste, pr.qualites)}<p class="petit">${pr.rang ? `${e(pr.rang)} sur ${pr.effectif} à ce poste. ` : ""}Une note de 90 veut dire : mieux que 90 % des joueurs de ce poste.</p></div>`;
  if (j.progression) {
    const g = j.progression;
    h += `<div><h3>Faire avancer le ballon</h3><p><strong>${e(g.rang)} sur ${g.sur}</strong> joueurs, ${e(g.rang_poste)} sur ${g.sur_poste} parmi les ${POSTES[j.poste].toLowerCase()}s.</p>
      <p class="petit">Ses passes et ses conduites de balle : combien elles rapprochent son équipe d'un but, comparé aux joueurs de son poste. Pour information : cela n'entre pas dans le score au mérite.</p></div>`;
  }
  h += niveauFiche(j);
  if (j.volets) {
    const V = Object.entries(VOLETS).map(([k, n]) => [n, j.volets[k]]), bas = Math.min(0, ...V.map(v => v[1])), haut = Math.max(.5, ...V.map(v => v[1])), z = -bas / (haut - bas) * 100;
    h += `<div><h3>D'où vient son apport</h3>${V.map(([n, v]) => { const w = Math.abs(v) / (haut - bas) * 100;
      return `<div class="volet"><span>${n}</span><span class="axe" style="--z:${z}%"><i style="width:${w}%;left:${v < 0 ? z - w : z}%;border-radius:${v < 0 ? "4px 0 0 4px" : "0 4px 4px 0"}"></i></span><span>${signe(v)}</span></div>`; }).join("")}
      <p class="petit">En buts au-dessus de l'attendu. Le score final retire la moyenne des candidats (${fr(D.moyenne)}).</p></div>`;
    const halt = (n, a, b) => { const m = Math.max(a, b, 1) * 1.05, x = a / m * 100, y = b / m * 100;
      return `<div style="margin-top:10px">${n} : <strong>${a}</strong> pour ${fr(b)} attendu${b >= 2 ? "s" : ""}<div class="halt"><span class="t" style="left:${Math.min(x, y)}%;width:${Math.abs(x - y)}%"></span><span class="p x" style="left:${y}%"></span><span class="p" style="left:${x}%"></span></div></div>`; };
    h += `<div><h3>Réussite face aux occasions</h3>${halt("Buts hors penalty", j.buts_xg, j.xg)}${halt("Passes décisives", j.passes_xg, j.xa)}<p class="petit">Point plein : réel. Cercle : attendu selon la qualité des tirs. Seuls les matchs où cette mesure existe sont comptés.</p></div>
      <div><h3>Sa saison</h3><div class="graphe" id="ficheCourbe" style="height:230px"></div></div>`;
  } else h += `<p class="petit">Le détail par volet, les buts attendus et la courbe de la saison s'affichent une fois les données complètes préparées.</p>`;
  const f = $("fiche");
  if ($("bulle").parentNode === f) document.body.append($("bulle"));
  f.innerHTML = h + "</div>";
  f.querySelector(".fermer").onclick = () => f.close();
  if (!f.open) f.showModal();
  f.scrollTop = 0;
  if (j.niveau) courbeNiveau($("ficheNiveau"), j.niveau);
  if (j.parcours) courbe($("ficheCourbe"), [{ j, c: "var(--j0)" }]);
}
$("fiche").addEventListener("click", ev => { if (ev.target === $("fiche")) $("fiche").close(); });
$("fiche").addEventListener("close", () => { $("bulle").hidden = true; });
for (const v of ["page", "vuePostes"]) $(v).addEventListener("click", ev => { const b = ev.target.closest("[data-j]"); if (b && D) fiche(b.dataset.j); });
for (const [id, ev] of [["cherche", "input"], ["poste", "change"], ["championnat", "change"]]) $(id).addEventListener(ev, () => { montres = 15; if (D) classement(); });
$("plusNiveaux").onclick = () => { montresN = 30; niveauListe(); };
$("plusPostes").onclick = () => { montresP += 15; postes(); };
$("plus").onclick = () => { montres += 20; classement(); };
let largeur = innerWidth, attente = 0;
addEventListener("resize", () => { if (innerWidth === largeur) return; largeur = innerWidth; clearTimeout(attente); attente = setTimeout(() => V === "analyse" ? window.Analyse?.redessine() : D && dessine(), 120); });
demarre();
}
