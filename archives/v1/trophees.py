"""Palmares de chaque saison, affiche sur la fiche des joueurs. Il n'entre pas dans le score au merite.

Sources : listes de vainqueurs de Wikipedia, resultats openfootball pour les champions, premierleague.com et
bundesliga.com pour les passeurs, feuilles de match StatsBomb pour les selections. CAN 2025 : titre rendu au Senegal
par le Tribunal arbitral du sport le 24 novembre 2026. Supercoupes et Mondial des clubs non comptes.
Lancer : python application/trophees.py  (controle les noms puis ecrit web/donnees/trophees.json)."""
import json
from pathlib import Path

W = Path(__file__).resolve().parent / "web" / "donnees"
BA, RM, ATM, PSG, BAY, CITY, LIV, JUV, INT = ("FC Barcelona", "Real Madrid", "Atlético de Madrid", "Paris Saint-Germain", "Bayern Munich",
                                              "Manchester City", "Liverpool FC", "Juventus FC", "Inter Milan")
CHE, MU, ARS, NAP, MIL, LEV, LAZ = "Chelsea FC", "Manchester United", "Arsenal FC", "SSC Napoli", "AC Milan", "Bayer 04 Leverkusen", "Società Sportiva Lazio S.p.A."
S = range(2017, 2026)
CLUBS = {
    "Premier League": dict(zip(S, [CITY, CITY, LIV, CITY, CITY, CITY, CITY, LIV, ARS])),
    "La Liga": dict(zip(S, [BA, BA, RM, ATM, RM, BA, RM, BA, BA])),
    "Serie A": dict(zip(S, [JUV, JUV, JUV, INT, MIL, NAP, INT, NAP, INT])),
    "Bundesliga": dict(zip(S, [BAY] * 6 + [LEV, BAY, BAY])),
    "Ligue 1": dict(zip(S, [PSG, PSG, PSG, "LOSC Lille"] + [PSG] * 5)),
    "Ligue des champions": dict(zip(S, [RM, LIV, BAY, CHE, RM, CITY, RM, PSG, PSG])),
    "Ligue Europa": dict(zip(S, [ATM, CHE, "Sevilla FC", "Villarreal CF", "Eintracht Frankfurt", "Sevilla FC", "Atalanta BC", "Tottenham Hotspur", "Aston Villa"])),
    "Ligue Conférence": {2021: "Associazione Sportiva Roma", 2022: "West Ham United", 2023: "Olympiacos", 2024: CHE, 2025: "Crystal Palace"},
    "FA Cup": dict(zip(S, [CHE, CITY, ARS, "Leicester City", LIV, CITY, MU, "Crystal Palace", CITY])),
    "Coupe de la Ligue anglaise": dict(zip(S, [CITY, CITY, CITY, CITY, LIV, MU, LIV, "Newcastle United", CITY])),
    "Coupe du Roi": dict(zip(S, [BA, "Valencia CF", "Real Sociedad", BA, "Real Betis Balompié", RM, "Athletic Bilbao", BA, "Real Sociedad"])),
    "Coupe d'Allemagne": dict(zip(S, ["Eintracht Frankfurt", BAY, BAY, "Borussia Dortmund", "RB Leipzig", "RB Leipzig", LEV, "VfB Stuttgart", BAY])),
    "Coupe d'Italie": dict(zip(S, [JUV, LAZ, NAP, JUV, INT, INT, JUV, "Bologna", INT])),
    "Coupe de France": dict(zip(S, [PSG, "Stade Rennais FC", PSG, PSG, "Nantes", "Toulouse", PSG, PSG, "RC Lens"])),
    "Coupe de la Ligue": {2017: PSG, 2018: "Strasbourg", 2019: PSG},
}
# Transferts en cours de saison : l'export ne connait que le club principal
PLUS = {2017: {"Philippe Coutinho": ["La Liga", "Coupe du Roi"]}, 2022: {"João Cancelo": ["Bundesliga"]}, 2024: {"Khvicha Kvaratskhelia": ["Serie A"]}}
MOINS = {2022: {"João Cancelo": ["Ligue des champions", "FA Cup"]}}        # parti en janvier
SELECTIONS = {
    2017: {"Coupe du monde": "Kylian Mbappé;Antoine Griezmann;Paul Pogba;N'Golo Kanté;Raphaël Varane;Florian Thauvin;Corentin Tolisso"},
    2018: {"Copa América": "Roberto Firmino;Marquinhos", "Ligue des nations": "Cristiano Ronaldo;Bernardo Silva;Raphaël Guerreiro"},
    2020: {"Euro": "Federico Chiesa;Lorenzo Insigne;Ciro Immobile;Domenico Berardi;Nicolò Barella;Leonardo Bonucci;Jorginho;Giorgio Chiellini",
           "Copa América": "Lionel Messi;Ángel Di María;Rodrigo De Paul;Lautaro Martínez"},
    2021: {"Coupe d'Afrique des nations": "Sadio Mané", "Ligue des nations": "Kylian Mbappé;Karim Benzema;Moussa Diaby;Wissam Ben Yedder"},
    2022: {"Coupe du monde": "Lionel Messi;Lautaro Martínez;Julián Alvarez", "Ligue des nations": "Rodri;Marco Asensio"},
    2023: {"Euro": "Rodri;Alejandro Grimaldo;Daniel Carvajal;Pedri;Álvaro Morata;Nico Williams;Joselu;Lamine Yamal", "Copa América": "Julián Alvarez;Lautaro Martínez"},
    2024: {"Ligue des nations": "Nuno Mendes;Vitinha;João Neves"},
    2025: {"Coupe du monde": "Alejandro Grimaldo;Marcos Llorente;Ferran Torres;Fabián Ruiz;Dani Olmo;Pedro Porro;Rodri;Lamine Yamal;Mikel Oyarzabal;Pau Cubarsí;Marc Cucurella",
           "Coupe d'Afrique des nations": "Nicolas Jackson"},
}
B, G = "Meilleur buteur de ", "Meilleur joueur de "
PRIX = {
    2017: {"Ballon d'Or 2018": "Luka Modrić", "The Best FIFA 2018": "Luka Modrić", "Joueur UEFA de l'année": "Luka Modrić", "Meilleur joueur de la Coupe du monde": "Luka Modrić",
           "Meilleur buteur de la Coupe du monde": "Harry Kane", "Meilleur jeune de la Coupe du monde": "Kylian Mbappé", "Trophée Kopa 2018": "Kylian Mbappé", "Soulier d'or européen": "Lionel Messi",
           B + "Ligue des champions": "Cristiano Ronaldo", B + "Premier League": "Mohamed Salah", B + "La Liga": "Lionel Messi", B + "Serie A": "Mauro Icardi;Ciro Immobile",
           B + "Bundesliga": "Robert Lewandowski", B + "Ligue 1": "Edinson Cavani", "Meilleur passeur de Premier League": "Kevin De Bruyne", G + "Premier League": "Mohamed Salah", G + "Ligue 1": "Neymar"},
    2018: {"Ballon d'Or 2019": "Lionel Messi", "The Best FIFA 2019": "Lionel Messi", "Joueur UEFA de l'année": "Virgil van Dijk", "Soulier d'or européen": "Lionel Messi", B + "Ligue des champions": "Lionel Messi",
           B + "Premier League": "Mohamed Salah;Sadio Mané;Pierre-Emerick Aubameyang", B + "La Liga": "Lionel Messi", B + "Serie A": "Fabio Quagliarella", B + "Bundesliga": "Robert Lewandowski",
           B + "Ligue 1": "Kylian Mbappé", "Meilleur passeur de Premier League": "Eden Hazard", G + "Premier League": "Virgil van Dijk", G + "Serie A": "Cristiano Ronaldo", G + "Ligue 1": "Kylian Mbappé"},
    2019: {"The Best FIFA 2020": "Robert Lewandowski", "Joueur UEFA de l'année": "Robert Lewandowski", "Soulier d'or européen": "Ciro Immobile", B + "Ligue des champions": "Robert Lewandowski", B + "Premier League": "Jamie Vardy",
           B + "La Liga": "Lionel Messi", B + "Serie A": "Ciro Immobile", B + "Bundesliga": "Robert Lewandowski", B + "Ligue 1": "Kylian Mbappé", "Meilleur passeur de Premier League": "Kevin De Bruyne",
           "Meilleur passeur de Bundesliga": "Thomas Müller", G + "Premier League": "Kevin De Bruyne", G + "Serie A": "Paulo Dybala", G + "Bundesliga": "Robert Lewandowski"},
    2020: {"Ballon d'Or 2021": "Lionel Messi", "The Best FIFA 2021": "Robert Lewandowski", "Joueur UEFA de l'année": "Jorginho", "Trophée Gerd Müller 2021": "Robert Lewandowski", "Trophée Kopa 2021": "Pedri", "Soulier d'or européen": "Robert Lewandowski",
           "Meilleur joueur de la Copa América": "Lionel Messi", "Meilleur buteur de l'Euro": "Cristiano Ronaldo", "Meilleur jeune de l'Euro": "Pedri", B + "Ligue des champions": "Erling Haaland",
           B + "Premier League": "Harry Kane", B + "La Liga": "Lionel Messi", B + "Serie A": "Cristiano Ronaldo", B + "Bundesliga": "Robert Lewandowski", B + "Ligue 1": "Kylian Mbappé",
           "Meilleur passeur de Premier League": "Harry Kane", "Meilleur passeur de Bundesliga": "Thomas Müller", G + "Premier League": "Rúben Dias", G + "Serie A": "Romelu Lukaku", G + "Bundesliga": "Erling Haaland", G + "Ligue 1": "Kylian Mbappé"},
    2021: {"Ballon d'Or 2022": "Karim Benzema", "Joueur UEFA de l'année": "Karim Benzema", "Trophée Gerd Müller 2022": "Robert Lewandowski", "Soulier d'or européen": "Robert Lewandowski", "Meilleur joueur de la Ligue des champions": "Karim Benzema",
           "Meilleur joueur de la Coupe d'Afrique": "Sadio Mané", B + "Ligue des champions": "Karim Benzema", B + "Premier League": "Mohamed Salah;Heung-min Son", B + "La Liga": "Karim Benzema", B + "Serie A": "Ciro Immobile",
           B + "Bundesliga": "Robert Lewandowski", B + "Ligue 1": "Kylian Mbappé", "Meilleur passeur de Premier League": "Mohamed Salah", "Meilleur passeur de Bundesliga": "Thomas Müller",
           G + "Premier League": "Kevin De Bruyne", G + "Serie A": "Rafael Leão", G + "Bundesliga": "Christopher Nkunku", G + "Ligue 1": "Kylian Mbappé"},
    2022: {"Ballon d'Or 2023": "Lionel Messi", "The Best FIFA 2022": "Lionel Messi", "The Best FIFA 2023": "Lionel Messi", "Joueur UEFA de l'année": "Erling Haaland", "Trophée Gerd Müller 2023": "Erling Haaland", "Trophée Kopa 2023": "Jude Bellingham",
           "Soulier d'or européen": "Erling Haaland", "Meilleur joueur de la Coupe du monde": "Lionel Messi", "Meilleur buteur de la Coupe du monde": "Kylian Mbappé", "Meilleur joueur de la Ligue des champions": "Rodri",
           B + "Ligue des champions": "Erling Haaland", B + "Premier League": "Erling Haaland", B + "La Liga": "Robert Lewandowski", B + "Serie A": "Victor Osimhen", B + "Bundesliga": "Niclas Füllkrug;Christopher Nkunku",
           B + "Ligue 1": "Kylian Mbappé", "Meilleur passeur de Premier League": "Kevin De Bruyne", G + "Premier League": "Erling Haaland", G + "Serie A": "Khvicha Kvaratskhelia", G + "Bundesliga": "Jude Bellingham", G + "Ligue 1": "Kylian Mbappé"},
    2023: {"Ballon d'Or 2024": "Rodri", "The Best FIFA 2024": "Vinicius Junior", "Trophée Gerd Müller 2024": "Harry Kane;Kylian Mbappé", "Trophée Kopa 2024": "Lamine Yamal", "Soulier d'or européen": "Harry Kane",
           "Meilleur joueur de l'Euro": "Rodri", "Meilleur jeune de l'Euro": "Lamine Yamal", "Meilleur buteur de la Copa América": "Lautaro Martínez", "Meilleur joueur de la Ligue des champions": "Vinicius Junior",
           B + "Ligue des champions": "Harry Kane;Kylian Mbappé", B + "Premier League": "Erling Haaland", B + "La Liga": "Artem Dovbyk", B + "Serie A": "Lautaro Martínez", B + "Bundesliga": "Harry Kane", B + "Ligue 1": "Kylian Mbappé",
           "Meilleur passeur de Premier League": "Ollie Watkins", G + "Premier League": "Phil Foden", G + "La Liga": "Jude Bellingham", G + "Serie A": "Lautaro Martínez", G + "Bundesliga": "Florian Wirtz", G + "Ligue 1": "Kylian Mbappé"},
    2024: {"Ballon d'Or 2025": "Ousmane Dembélé", "The Best FIFA 2025": "Ousmane Dembélé", "Trophée Kopa 2025": "Lamine Yamal", "Soulier d'or européen": "Kylian Mbappé", "Meilleur joueur de la Ligue des champions": "Ousmane Dembélé",
           B + "Ligue des champions": "Raphinha;Serhou Guirassy", B + "Premier League": "Mohamed Salah", B + "La Liga": "Kylian Mbappé", B + "Serie A": "Mateo Retegui", B + "Bundesliga": "Harry Kane", B + "Ligue 1": "Ousmane Dembélé",
           "Meilleur passeur de Premier League": "Mohamed Salah", "Meilleur passeur de Bundesliga": "Michael Olise", G + "Premier League": "Mohamed Salah", G + "La Liga": "Raphinha", G + "Serie A": "Scott McTominay",
           G + "Bundesliga": "Harry Kane", G + "Ligue 1": "Ousmane Dembélé"},
    2025: {"Ballon d'Or 2026": "Harry Kane", "Trophée Gerd Müller 2026": "Harry Kane", "Trophée Kopa 2026": "Lamine Yamal", "Soulier d'or européen": "Harry Kane", "Meilleur joueur de la Coupe du monde": "Rodri",
           "Meilleur buteur de la Coupe du monde": "Kylian Mbappé", "Meilleur jeune de la Coupe du monde": "Pau Cubarsí", "Meilleur joueur de la Ligue des champions": "Khvicha Kvaratskhelia",
           B + "Ligue des champions": "Kylian Mbappé", B + "Premier League": "Erling Haaland", B + "La Liga": "Kylian Mbappé", B + "Serie A": "Lautaro Martínez", B + "Bundesliga": "Harry Kane",
           "Meilleur passeur de Premier League": "Bruno Fernandes", "Meilleur passeur de Bundesliga": "Michael Olise", G + "Premier League": "Bruno Fernandes", G + "La Liga": "Lamine Yamal", G + "Serie A": "Federico Dimarco",
           G + "Bundesliga": "Michael Olise", G + "Ligue 1": "Ousmane Dembélé"},
}
RECORDS = {
    2017: {"Mohamed Salah": "Record de buts en Premier League sur une saison de 38 matchs (32), battu depuis"},
    2019: {"Ciro Immobile": "Record de buts en Serie A sur une saison égalé (36)", "Thomas Müller": "Record de passes décisives en Bundesliga sur une saison (21)",
           "Kevin De Bruyne": "Record de passes décisives en Premier League sur une saison égalé (20), battu depuis", "Lionel Messi": "Record de passes décisives en Liga sur une saison (21)"},
    2020: {"Robert Lewandowski": "Record de buts en Bundesliga sur une saison (41)"},
    2022: {"Erling Haaland": "Record de buts en Premier League sur une saison (36)", "Lionel Messi": "Premier joueur élu deux fois meilleur joueur d'une Coupe du monde"},
    2023: {"Harry Kane": "Record de buts pour une première saison en Bundesliga (36)", "Lamine Yamal": "Plus jeune buteur de l'histoire de l'Euro"},
    2024: {"Mohamed Salah": "Record de buts et passes cumulés en Premier League sur 38 matchs (47)"},
    2025: {"Bruno Fernandes": "Record de passes décisives en Premier League sur une saison (21)", "Kylian Mbappé": "Meilleur buteur de l'histoire de la Coupe du monde"},
}

out, alertes = {}, []
for s in S:
    J = {j["nom"]: j for j in json.loads((W / f"saison_{s}.json").read_text(encoding="utf-8"))["joueurs"]}
    p = {n: {"club": [t for t, v in CLUBS.items() if v.get(s) == j.get("club")], "selection": [], "prix": [], "records": []} for n, j in J.items()}
    for n, L in PLUS.get(s, {}).items():
        p[n]["club"] += L
    for n, L in MOINS.get(s, {}).items():
        p[n]["club"] = [t for t in p[n]["club"] if t not in L]
    for cle, table in (("selection", SELECTIONS), ("prix", PRIX)):
        for titre, noms in table.get(s, {}).items():
            for n in noms.split(";"):
                if n in p:
                    p[n][cle].append(titre.replace("de Ligue des champions", "de la Ligue des champions").replace("de La Liga", "de la Liga"))
                else:
                    alertes.append(f"{s} {titre} : {n} absent de l'export")
    for n, t in RECORDS.get(s, {}).items():
        p[n]["records"].append(t)
    out[s] = {J[n]["id"]: {k: v for k, v in x.items() if v} for n, x in p.items() if any(x.values())}
(W / "trophees.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print("\n".join(alertes) or "Tous les noms sont reconnus")
