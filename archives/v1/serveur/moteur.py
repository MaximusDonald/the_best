"""Prepare les saisons en arriere-plan en executant les notebooks du projet.

Les notebooks restent la seule version du modele : rien n'est recopie ici, donc l'application
donne exactement les memes resultats que Kaggle. Chaque etape terminee est gardee sur le disque.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
NOTEBOOKS = Path(os.environ.get("NOTEBOOKS", RACINE / "notebooks"))
STOCKAGE = Path(os.environ.get("STOCKAGE", RACINE / "stockage"))
TRAVAIL, COMPLETES = STOCKAGE / "travail", STOCKAGE / "saisons"
RESUMES = RACINE / "application" / "web" / "donnees"
SAISONS = list(range(2017, 2026))

ETAPES = [
    ("01", "01_collecte_brute.ipynb", "Téléchargement des matchs et des joueurs"),
    ("02", "02_traitement.ipynb", "Mise en relation des sources"),
    ("03", "03_socle_et_m2.ipynb", "Calcul de l'apport offensif"),
    ("05", "05_votants_et_verdict.ipynb", "Impact sur le terrain, votes et classement"),
]
SOURCES = {"selections": "Sélections nationales", "transfermarkt": "Transfermarkt", "espn": "ESPN",
           "understat": "Understat", "elo": "Niveau des clubs", "statsbomb": "StatsBomb"}


class Echec(Exception):
    """Erreur dont le message peut etre montre tel quel."""


def code_du_notebook(nom):
    cellules = json.loads((NOTEBOOKS / nom).read_text(encoding="utf-8"))["cells"]
    code = "\n\n".join("".join(c["source"]) for c in cellules if c["cell_type"] == "code")
    code = re.sub(r"^\s*[%!].*$", "", code, flags=re.M)
    code = code.replace('"/kaggle/', '"/hors_kaggle/')      # toujours travailler dans le dossier de l'etape
    return "def display(*a):\n    for x in a:\n        print(x)\n\n" + code


def lien(source, cible):
    if cible.is_symlink() or cible.is_file():
        cible.unlink()
    cible.symlink_to(source.resolve())


def branche_entrees(cle):
    d = TRAVAIL / cle
    if cle == "02":
        lien(TRAVAIL / "01" / "raw", d / "entree")
    elif cle == "03":
        lien(TRAVAIL / "02" / "traite", d / "entree3")
    elif cle == "05":
        (d / "entree4").mkdir(exist_ok=True)
        for f in [TRAVAIL / "02" / "traite" / n for n in ("segments.csv", "matchs.csv", "joueurs.csv")] + [
                TRAVAIL / "03" / "socle" / "joueur_match_m2.csv", TRAVAIL / "03" / "modeles" / "m2_reglages.json"]:
            lien(f, d / "entree4" / f.name)


def sources_en_echec():
    f = TRAVAIL / "01" / "rapport" / "journal.json"
    if not f.exists():
        return ["toutes"]
    return [SOURCES.get(j["source"], j["source"]) for j in json.loads(f.read_text(encoding="utf-8"))["sources"] if j["statut"] != "OK"]


class Preparation:
    """Une seule preparation a la fois. Elle sert toutes les saisons : le modele apprend sur l'ensemble."""

    def __init__(self):
        self.verrou = threading.Lock()
        self.processus = None
        self.arret = False
        self.etat = {"etat": "inactive", "etapes": self._etapes(), "debut": None, "fin": None, "message": "", "erreur": None, "journal": []}

    @staticmethod
    def _etapes():
        return [{"cle": c, "titre": t, "etat": "attente"} for c, _, t in ETAPES]

    def lire(self):
        with self.verrou:
            e = json.loads(json.dumps(self.etat))
        e["duree"] = round((e["fin"] or time.time()) - e["debut"]) if e["debut"] else 0
        return e

    def lancer(self, relancer=False):
        with self.verrou:
            if self.etat["etat"] == "en_cours" or (self.etat["etat"] == "echouee" and not relancer):
                return
            self.etat = {"etat": "en_cours", "etapes": self._etapes(), "debut": time.time(), "fin": None, "message": "", "erreur": None, "journal": []}
        threading.Thread(target=self._tout, daemon=True).start()

    def arreter(self):
        self.arret = True
        if self.processus and self.processus.poll() is None:
            self.processus.terminate()

    def _maj(self, **k):
        with self.verrou:
            self.etat.update(k)

    def _ligne(self, ligne):
        with self.verrou:
            self.etat["journal"] = (self.etat["journal"] + [ligne[:300]])[-40:]
            m = re.match(r"\[(OK|PARTIEL|ECHEC)\] (\w+)", ligne)
            if m:
                self.etat["message"] = f"{SOURCES.get(m[2], m[2])} : " + {"OK": "reçu", "PARTIEL": "reçu en partie", "ECHEC": "indisponible"}[m[1]]

    def _tout(self):
        i = 0
        try:
            empreinte = ""
            for i, (cle, nom, _) in enumerate(ETAPES):
                code = code_du_notebook(nom)
                empreinte = hashlib.sha256((empreinte + code).encode()).hexdigest()
                dossier = TRAVAIL / cle
                dossier.mkdir(parents=True, exist_ok=True)
                fini = dossier / "termine.txt"
                with self.verrou:
                    self.etat["etapes"][i]["etat"] = "en_cours"
                    self.etat["message"] = ""
                if not (fini.exists() and fini.read_text() == empreinte):
                    fini.unlink(missing_ok=True)
                    branche_entrees(cle)
                    self._executer(cle, dossier, code)
                    fini.write_text(empreinte)
                with self.verrou:
                    self.etat["etapes"][i]["etat"] = "faite"
            self._publier()
            self._maj(etat="terminee", fin=time.time(), message="")
        except Exception as e:
            with self.verrou:
                self.etat["etapes"][i]["etat"] = "echouee"
                self.etat.update(etat="echouee", fin=time.time(), erreur=str(e) if isinstance(e, Echec) else f"Erreur inattendue : {type(e).__name__}. Consulte le journal.")
                self.etat["journal"].append(repr(e)[:300])

    def _executer(self, cle, dossier, code):
        (dossier / "etape.py").write_text(code, encoding="utf-8")
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
        self.processus = subprocess.Popen([sys.executable, "etape.py"], cwd=dossier, env=env, text=True, encoding="utf-8", errors="replace",
                                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        with open(dossier / "journal.txt", "w", encoding="utf-8") as f:
            for ligne in self.processus.stdout:
                f.write(ligne)
                f.flush()
                if ligne.strip():
                    self._ligne(ligne.rstrip())
        code_retour = self.processus.wait()
        if self.arret:
            raise Echec("Préparation interrompue par l'arrêt du serveur.")
        if code_retour in (-9, 137):
            raise Echec("Le serveur n'a pas assez de mémoire pour cette étape.")
        if cle == "01" and sources_en_echec():
            raise Echec(f"Source indisponible ou incomplète : {', '.join(sources_en_echec())}. Réessaie plus tard : ce qui est déjà téléchargé est gardé.")
        if code_retour:
            raise Echec("Le calcul s'est arrêté sur une erreur. Le détail est dans le journal.")

    @staticmethod
    def _publier():
        fichiers = sorted((TRAVAIL / "05" / "application").glob("saison_*.json"))
        if len(fichiers) != len(SAISONS):
            raise Echec("Le calcul n'a pas produit toutes les saisons.")
        COMPLETES.mkdir(parents=True, exist_ok=True)
        for f in fichiers:
            json.loads(f.read_text(encoding="utf-8"))
            tmp = COMPLETES / (f.name + ".tmp")
            shutil.copy(f, tmp)
            os.replace(tmp, COMPLETES / f.name)            # une saison n'est jamais lisible a moitie ecrite


def fichier_saison(s):
    """Le resultat le plus complet disponible pour une saison."""
    trouves = [f for f in (COMPLETES / f"saison_{s}.json", RESUMES / f"saison_{s}.json") if f.exists()]
    for f in trouves:
        if json.loads(f.read_text(encoding="utf-8"))["niveau"] == "complet":
            return f, "complet"
    return (trouves[0], "resume") if trouves else (None, "aucun")
