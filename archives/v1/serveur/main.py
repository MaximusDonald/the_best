"""Serveur de l'application : API des saisons et page web."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .moteur import RACINE, SAISONS, Preparation, fichier_saison

preparation = Preparation()


@asynccontextmanager
async def cycle(app):
    yield
    preparation.arreter()


app = FastAPI(title="Mérite ou vote", lifespan=cycle)


def verifie(s):
    if s not in SAISONS:
        raise HTTPException(404, "Cette saison n'est pas couverte par les données.")


@app.get("/api/saisons")
def saisons(r: Response):
    r.headers["Cache-Control"] = "no-store"
    return {"saisons": [{"saison": s, "niveau": fichier_saison(s)[1]} for s in SAISONS], "tache": preparation.lire()}


@app.get("/api/saisons/{s}")
def saison(s: int):
    verifie(s)
    f, _ = fichier_saison(s)
    if f is None:
        raise HTTPException(404, "Cette saison n'est pas encore calculée.")
    return FileResponse(f, media_type="application/json", headers={"Cache-Control": "no-cache"})


@app.post("/api/saisons/{s}/preparation", status_code=202)
def prepare(s: int, relancer: bool = False):
    verifie(s)
    if fichier_saison(s)[1] != "complet":
        preparation.lancer(relancer)
    return preparation.lire()


@app.get("/api/tache")
def tache(r: Response):
    r.headers["Cache-Control"] = "no-store"
    return preparation.lire()


app.mount("/", StaticFiles(directory=RACINE / "application" / "web", html=True), name="web")
