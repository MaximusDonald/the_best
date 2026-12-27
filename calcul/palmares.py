"""Palmares utilises par le modele des votants. Clubs et selections : expressions cherchees dans les noms Opta normalises.
Memes sources que application/trophees.py. Seuls figurent les prix connus avant le vote."""
S = range(2017, 2026)
C1 = dict(zip(S, ["real madrid", "liverpool", "bayern", "chelsea", "real madrid", "manchester city", "real madrid", "paris saint germain", "paris saint germain"]))
EUROPE = {2017: ["atletico de madrid"], 2018: ["chelsea"], 2019: ["sevilla"], 2020: ["villarreal"], 2021: ["eintracht frankfurt", "^as roma|associazione sportiva roma"], 2022: ["sevilla", "west ham"],
          2023: ["atalanta"], 2024: ["tottenham", "chelsea"], 2025: ["aston villa", "crystal palace"]}
COUPES = {   # coupe nationale principale de chaque pays, comme la v1
    2017: ["chelsea", "fc barcelona", "eintracht frankfurt", "juventus", "paris saint germain"], 2018: ["manchester city", "valencia", "bayern", "lazio", "rennais"],
    2019: ["arsenal", "real sociedad", "bayern", "napoli", "paris saint germain"], 2020: ["leicester", "fc barcelona", "dortmund", "juventus", "paris saint germain"],
    2021: ["liverpool", "real betis", "leipzig", "internazionale", "nantes"], 2022: ["manchester city", "real madrid", "leipzig", "internazionale", "toulouse"],
    2023: ["manchester united", "^athletic club", "leverkusen", "juventus", "paris saint germain"], 2024: ["crystal palace", "fc barcelona", "stuttgart", "bologna", "paris saint germain"],
    2025: ["manchester city", "real sociedad", "bayern", "internazionale", "lens"]}
SELECTIONS = {2017: {"FIFA World Cup": "france"}, 2018: {"Copa America": "brazil", "African Cup of Nations": "algeria"}, 2020: {"UEFA Euro": "italy", "Copa America": "argentina"}, 2021: {"African Cup of Nations": "senegal"},
              2022: {"FIFA World Cup": "argentina"}, 2023: {"UEFA Euro": "spain", "Copa America": "argentina", "African Cup of Nations": "cote d ivoire|ivory"}, 2025: {"FIFA World Cup": "spain", "African Cup of Nations": "senegal"}}
# Meilleur joueur d'un grand tournoi ou de la Ligue des champions
TOURNOI = {2017: ["Luka Modrić"], 2018: ["Dani Alves"], 2019: [], 2020: ["Lionel Messi"], 2021: ["Karim Benzema", "Sadio Mané"], 2022: ["Lionel Messi", "Rodri"], 2023: ["Vinicius Junior", "Rodri"], 2024: ["Ousmane Dembélé"], 2025: ["Khvicha Kvaratskhelia", "Rodri"]}
UEFA = {2017: ["Luka Modrić"], 2018: ["Virgil van Dijk"], 2020: ["Jorginho"], 2021: ["Karim Benzema"], 2022: ["Erling Haaland"]}
# Meilleur joueur d'un des cinq championnats
CHAMPIONNAT = {2017: ["Mohamed Salah", "Neymar"],
    2018: ["Cristiano Ronaldo", "Kylian Mbappé", "Virgil van Dijk"],
    2019: ["Kevin De Bruyne", "Paulo Dybala", "Robert Lewandowski"],
    2020: ["Erling Haaland", "Kylian Mbappé", "Romelu Lukaku", "Rúben Dias"],
    2021: ["Christopher Nkunku", "Kevin De Bruyne", "Kylian Mbappé", "Rafael Leão"],
    2022: ["Erling Haaland", "Jude Bellingham", "Khvicha Kvaratskhelia", "Kylian Mbappé"],
    2023: ["Florian Wirtz", "Jude Bellingham", "Kylian Mbappé", "Lautaro Martínez", "Phil Foden"],
    2024: ["Harry Kane", "Mohamed Salah", "Ousmane Dembélé", "Raphinha", "Scott McTominay"],
    2025: ["Bruno Fernandes", "Federico Dimarco", "Lamine Yamal", "Michael Olise", "Ousmane Dembélé"]}
# Meilleurs buteurs d'un championnat, de la Ligue des champions ou d'un tournoi, et Soulier d'or
BUTEURS = {2017: ["Ciro Immobile", "Cristiano Ronaldo", "Edinson Cavani", "Harry Kane", "Lionel Messi", "Mauro Icardi", "Mohamed Salah", "Robert Lewandowski"],
    2018: ["Fabio Quagliarella", "Kylian Mbappé", "Lionel Messi", "Mohamed Salah", "Pierre-Emerick Aubameyang", "Robert Lewandowski", "Sadio Mané"],
    2019: ["Ciro Immobile", "Jamie Vardy", "Kylian Mbappé", "Lionel Messi", "Robert Lewandowski"],
    2020: ["Cristiano Ronaldo", "Erling Haaland", "Harry Kane", "Kylian Mbappé", "Lionel Messi", "Robert Lewandowski"],
    2021: ["Ciro Immobile", "Heung-min Son", "Karim Benzema", "Kylian Mbappé", "Mohamed Salah", "Robert Lewandowski"],
    2022: ["Christopher Nkunku", "Erling Haaland", "Kylian Mbappé", "Niclas Füllkrug", "Robert Lewandowski", "Victor Osimhen"],
    2023: ["Artem Dovbyk", "Erling Haaland", "Harry Kane", "Kylian Mbappé", "Lautaro Martínez"],
    2024: ["Harry Kane", "Kylian Mbappé", "Mateo Retegui", "Mohamed Salah", "Ousmane Dembélé", "Raphinha", "Serhou Guirassy"],
    2025: ["Erling Haaland", "Harry Kane", "Kylian Mbappé", "Lautaro Martínez"]}
# Record battu ou egale
RECORDS = {2017: ["Mohamed Salah"],
    2019: ["Ciro Immobile", "Kevin De Bruyne", "Lionel Messi", "Thomas Müller"],
    2020: ["Robert Lewandowski"],
    2022: ["Erling Haaland", "Lionel Messi"],
    2023: ["Harry Kane", "Lamine Yamal"],
    2024: ["Mohamed Salah"],
    2025: ["Bruno Fernandes", "Kylian Mbappé"]}
