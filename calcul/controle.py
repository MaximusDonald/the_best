"""Compare les saisons recalculees a la version en ligne. S'arrete en erreur si un calcul parait faux ou si les saisons n'ont pas toutes
le meme modele : rien n'est alors publie.

    python calcul/controle.py dossier_ancien dossier_nouveau
"""
import json, os, sys
from pathlib import Path

lit = lambda f: json.loads(f.read_text(encoding="utf-8"))
buts = lambda d: {j["id"]: j["buts"] for j in d["joueurs"]}
joues = lambda d: (d["en_cours"] or {"matchs_joues": 10 ** 6})["matchs_joues"]

def controle_identites(jm, saison_annee=None):
    """Verifie l'integrite des identites joueur-match : 2 matchs/jour bloquant, >3 clubs hors sel. ou >5500 min en alerte."""
    import pandas as pd
    bloquants, alertes = [], []
    if jm.empty:
        return bloquants, alertes
    d = jm.copy()
    if "date" in d.columns:
        d["_jour"] = pd.to_datetime(d["date"], errors="coerce").dt.strftime("%Y-%m-%d")
        d_ok = d[d["_jour"].notna()]
        dup = d_ok.groupby(["player_id", "_jour"]).size()
        bad = dup[dup >= 2]
        if not bad.empty:
            bloquants.append(f"{len(bad)} cas joueur-jour avec >=2 matchs le meme jour")
    if "type" in d.columns and "team_name" in d.columns:
        clubs = d[d["type"] == "club"].groupby("player_id")["team_name"].nunique()
        multi = clubs[clubs > 3]
        for pid, n in multi.items():
            alertes.append(f"alerte >3 clubs ({n}) : {pid}")
    if "minutes" in d.columns:
        mins = d.groupby("player_id")["minutes"].sum()
        noms = d.groupby("player_id")["player_name"].first().to_dict() if "player_name" in d.columns else {}
        for pid, mn in mins[mins > 5500].items():
            nom = noms.get(pid, str(pid))
            if saison_annee == 2014 and "Messi" in str(nom) and mn <= 5700:
                continue
            alertes.append(f"alerte >5500 min ({int(mn)}) : {nom} ({pid})")
    return bloquants, alertes


def defauts_saison(ancien, nouveau):
    a, n = buts(ancien), buts(nouveau)
    communs, D = a.keys() & n.keys(), []
    if joues(nouveau) < joues(ancien) - 3:
        D.append(f"moins de matchs qu'avant : {joues(nouveau)} contre {joues(ancien)}")
    if not 500 <= nouveau["candidats"] <= 2600:
        D.append(f"nombre de joueurs inhabituel : {nouveau['candidats']}")
    rangs = sorted(j["rang"] for j in nouveau["joueurs"])
    if rangs[:60] != list(range(1, 61)) or (nouveau["en_cours"] and len(rangs) != 60):
        D.append("classement incomplet")
    if any(j.get("poste") == "Goalkeeper" for j in nouveau["joueurs"]):
        D.append("gardien present dans le classement des joueurs de champ")
    if nouveau["joueurs"] and "p1" in nouveau["joueurs"][0]:
        s_p1 = sum(j.get("p1") or 0.0 for j in nouveau["joueurs"])
        if not 0.95 <= s_p1 <= 1.05:
            D.append(f"somme des p1 joueurs de champ invalide : {s_p1:.3f}")
    if len(communs) < 25:
        D.append(f"seulement {len(communs)} joueurs communs avec la version precedente")
    perdus = [i for i in communs if n[i] < a[i] - 1]         # un but peut etre retire apres coup, pas deux
    if perdus:
        D.append(f"des joueurs perdent des buts : {[j['nom'] for j in nouveau['joueurs'] if j['id'] in perdus]}")
    c = nouveau.get("couverture", {}).get("championnats")
    if c and c["avec_statistiques"] < 0.95 * c["joues"]:
        D.append(f"statistiques absentes pour trop de matchs : {c['avec_statistiques']} sur {c['joues']}")
    return D

def main(avant, apres):
    A, N = ({f.name: lit(f) for f in sorted(Path(d).glob("saison_*.json"))} for d in (avant, apres))
    lignes, defauts = [], []
    if manquent := A.keys() - N.keys():
        defauts.append(f"saisons disparues : {sorted(manquent)}")
    modeles = {d.get("modele") for d in N.values()}
    if len(modeles) != 1 or None in modeles:
        defauts.append("les saisons n'ont pas toutes le meme modele : " + ", ".join(f"{d['libelle']} {d.get('modele')}" for d in N.values()))
    for nom, n in N.items():
        a = A.get(nom)
        if a is None or a == n:
            continue
        defauts += [f"{n['libelle']} : {x}" for x in defauts_saison(a, n)]
        c, avant_ = n["en_cours"], {j["id"]: j["rang"] for j in a["joueurs"]}
        lignes += [f"## Saison {n['libelle']}", "", f"{c['matchs_joues']} matchs de championnat sur {c['matchs_total']}, jusqu'au {c['dernier_match']}." if c else "Saison terminée.", "", "| Rang | Joueur | Score | Avant |", "|---|---|---|---|"]
        lignes += [f"| {j['rang']} | {j['nom']} | {j['score']} | {avant_.get(j['id'], '-')} |" for j in n["joueurs"][:10]] + [""]
    ia, ib = Path(avant) / "joueurs" / "index.json", Path(apres) / "joueurs" / "index.json"
    if ia.exists():                                          # donnees de la page Analyse
        if not ib.exists() or len(lit(ib)["joueurs"]) < 0.95 * len(lit(ia)["joueurs"]):
            defauts.append("analyse : des joueurs ont disparu de la recherche")
        elif any(len(list((ib.parent / g).glob("*.json"))) != n for g, n in (("p", 256), ("c", 32))):
            defauts.append("analyse : paquets de joueurs manquants")
    lignes.append("**Rien n'est publié :** " + " ; ".join(defauts) if defauts else f"Contrôles réussis. Modèle {modeles.pop()}, {len(N)} saisons.")
    print("\n".join(lignes))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text("\n".join(lignes), encoding="utf-8")
    return 1 if defauts else 0

if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
