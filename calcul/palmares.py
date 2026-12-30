"""Palmares utilises par le modele des votants. Clubs et selections : expressions cherchees dans les noms Opta normalises.
Memes sources que application/trophees.py. Seuls figurent les prix connus avant le vote."""
S = range(2007, 2026)
C1 = dict(zip(S, ["manchester united", "barcelona", "internazionale|inter milan", "barcelona", "chelsea", "bayern", "real madrid", "fc barcelona", "real madrid", "real madrid", "real madrid", "liverpool", "bayern", "chelsea", "real madrid", "manchester city", "real madrid", "paris saint germain", "paris saint germain"]))
EUROPE = {2007: ["zenit"], 2008: ["shakhtar"], 2009: ["atletico de madrid"], 2010: ["porto"], 2011: ["atletico de madrid"], 2012: ["chelsea"], 2013: ["sevilla"], 2014: ["sevilla"], 2015: ["sevilla"], 2016: ["manchester united"], 2017: ["atletico de madrid"], 2018: ["chelsea"], 2019: ["sevilla"], 2020: ["villarreal"], 2021: ["eintracht frankfurt", "^as roma|associazione sportiva roma"], 2022: ["sevilla", "west ham"],
          2023: ["atalanta"], 2024: ["tottenham", "chelsea"], 2025: ["aston villa", "crystal palace"]}
COUPES = {   # coupe nationale principale de chaque pays, comme la v1
    2007: ["portsmouth", "valencia", "bayern", "roma", "lyon"], 2008: ["chelsea", "barcelona", "werder bremen", "lazio", "guingamp"],
    2009: ["chelsea", "sevilla", "bayern", "internazionale|inter milan", "paris saint germain"], 2010: ["manchester city", "real madrid", "schalke", "internazionale|inter milan", "lille"],
    2011: ["chelsea", "fc barcelona", "dortmund", "napoli", "lyonnais"], 2012: ["wigan", "atletico de madrid", "bayern", "lazio", "bordeaux"],
    2013: ["arsenal", "real madrid", "bayern", "napoli", "guingamp"], 2014: ["arsenal", "fc barcelona", "wolfsburg", "juventus", "paris saint germain"],
    2015: ["manchester united", "fc barcelona", "bayern", "juventus", "paris saint germain"], 2016: ["arsenal", "fc barcelona", "dortmund", "juventus", "paris saint germain"],
    2017: ["chelsea", "fc barcelona", "eintracht frankfurt", "juventus", "paris saint germain"], 2018: ["manchester city", "valencia", "bayern", "lazio", "rennais"],
    2019: ["arsenal", "real sociedad", "bayern", "napoli", "paris saint germain"], 2020: ["leicester", "fc barcelona", "dortmund", "juventus", "paris saint germain"],
    2021: ["liverpool", "real betis", "leipzig", "internazionale", "nantes"], 2022: ["manchester city", "real madrid", "leipzig", "internazionale", "toulouse"],
    2023: ["manchester united", "^athletic club", "leverkusen", "juventus", "paris saint germain"], 2024: ["crystal palace", "fc barcelona", "stuttgart", "bologna", "paris saint germain"],
    2025: ["manchester city", "real sociedad", "bayern", "internazionale", "lens"]}
SELECTIONS = {2007: {"UEFA Euro": "spain", "African Cup of Nations": "egypt"}, 2009: {"FIFA World Cup": "spain", "African Cup of Nations": "egypt"}, 2010: {"Copa America": "uruguay"},
              2011: {"UEFA Euro": "spain", "African Cup of Nations": "zambia"}, 2012: {"African Cup of Nations": "nigeria"}, 2013: {"FIFA World Cup": "germany"}, 2014: {"Copa America": "chile", "African Cup of Nations": "cote d ivoire|ivory"},
              2015: {"UEFA Euro": "portugal", "Copa America": "chile"}, 2016: {"African Cup of Nations": "cameroon"}, 2017: {"FIFA World Cup": "france"}, 2018: {"Copa America": "brazil", "African Cup of Nations": "algeria"}, 2020: {"UEFA Euro": "italy", "Copa America": "argentina"}, 2021: {"African Cup of Nations": "senegal"},
              2022: {"FIFA World Cup": "argentina"}, 2023: {"UEFA Euro": "spain", "Copa America": "argentina", "African Cup of Nations": "cote d ivoire|ivory"}, 2025: {"FIFA World Cup": "spain", "African Cup of Nations": "senegal"}}
# Meilleur joueur d'un grand tournoi ou de la Ligue des champions
TOURNOI = {2007: ["Xavi"], 2008: [], 2009: ["Diego Forlán"], 2010: ["Luis Suárez"], 2011: ["Andrés Iniesta"], 2012: [], 2013: ["Lionel Messi"], 2014: [], 2015: ["Antoine Griezmann", "Alexis Sánchez"], 2016: [], 2017: ["Luka Modrić"], 2018: ["Dani Alves"], 2019: [], 2020: ["Lionel Messi"], 2021: ["Karim Benzema", "Sadio Mané"], 2022: ["Lionel Messi", "Rodri"], 2023: ["Vinicius Junior", "Rodri"], 2024: ["Ousmane Dembélé"], 2025: ["Khvicha Kvaratskhelia", "Rodri"]}
UEFA = {2007: ["Cristiano Ronaldo"], 2008: ["Lionel Messi"], 2009: ["Diego Milito"], 2010: ["Lionel Messi"], 2011: ["Andrés Iniesta"], 2012: ["Franck Ribéry"], 2013: ["Cristiano Ronaldo"], 2014: ["Lionel Messi"], 2015: ["Cristiano Ronaldo"], 2016: ["Cristiano Ronaldo"], 2017: ["Luka Modrić"], 2018: ["Virgil van Dijk"], 2020: ["Jorginho"], 2021: ["Karim Benzema"], 2022: ["Erling Haaland"]}
# Meilleur joueur d'un des cinq championnats
CHAMPIONNAT = {2007: ["Cristiano Ronaldo", "Karim Benzema", "Franck Ribéry"], 2008: ["Lionel Messi", "Ryan Giggs", "Zlatan Ibrahimović", "Yoann Gourcuff"],
    2009: ["Lionel Messi", "Wayne Rooney", "Diego Milito", "Arjen Robben", "Lisandro López"], 2010: ["Lionel Messi", "Gareth Bale", "Zlatan Ibrahimović", "Eden Hazard"],
    2011: ["Vincent Kompany", "Eden Hazard"], 2012: ["Gareth Bale", "Zlatan Ibrahimović"], 2013: ["Luis Suárez", "Zlatan Ibrahimović"], 2014: ["Eden Hazard", "Alexandre Lacazette"],
    2015: ["Jamie Vardy", "Zlatan Ibrahimović"], 2016: ["N'Golo Kanté", "Edinson Cavani"], 2017: ["Mohamed Salah", "Neymar"],
    2018: ["Cristiano Ronaldo", "Kylian Mbappé", "Virgil van Dijk"],
    2019: ["Kevin De Bruyne", "Paulo Dybala", "Robert Lewandowski"],
    2020: ["Erling Haaland", "Kylian Mbappé", "Romelu Lukaku", "Rúben Dias"],
    2021: ["Christopher Nkunku", "Kevin De Bruyne", "Kylian Mbappé", "Rafael Leão"],
    2022: ["Erling Haaland", "Jude Bellingham", "Khvicha Kvaratskhelia", "Kylian Mbappé"],
    2023: ["Florian Wirtz", "Jude Bellingham", "Kylian Mbappé", "Lautaro Martínez", "Phil Foden"],
    2024: ["Harry Kane", "Mohamed Salah", "Ousmane Dembélé", "Raphinha", "Scott McTominay"],
    2025: ["Bruno Fernandes", "Federico Dimarco", "Lamine Yamal", "Michael Olise", "Ousmane Dembélé"]}
# Meilleurs buteurs d'un championnat, de la Ligue des champions ou d'un tournoi, et Soulier d'or
BUTEURS = {2007: ["Cristiano Ronaldo", "Dani Güiza", "Alessandro Del Piero", "Luca Toni", "Karim Benzema", "David Villa"],
    2008: ["Cristiano Ronaldo", "Diego Forlán", "Lionel Messi", "Nicolas Anelka", "Zlatan Ibrahimović", "Grafite", "André-Pierre Gignac"],
    2009: ["Cristiano Ronaldo", "Diego Forlán", "Didier Drogba", "Lionel Messi", "Antonio Di Natale", "Edin Džeko", "Mamadou Niang", "Thomas Müller"],
    2010: ["Antonio Di Natale", "Cristiano Ronaldo", "Dimitar Berbatov", "Carlos Tévez", "Lionel Messi", "Mario Gómez", "Moussa Sow"],
    2011: ["Fernando Torres", "Klaas-Jan Huntelaar", "Lionel Messi", "Nenê", "Olivier Giroud", "Robin van Persie", "Zlatan Ibrahimović"],
    2012: ["Cristiano Ronaldo", "Edinson Cavani", "Lionel Messi", "Robin van Persie", "Stefan Kießling", "Zlatan Ibrahimović"],
    2013: ["Ciro Immobile", "Cristiano Ronaldo", "James Rodríguez", "Luis Suárez", "Robert Lewandowski", "Zlatan Ibrahimović"],
    2014: ["Alexander Meier", "Alexandre Lacazette", "Cristiano Ronaldo", "Lionel Messi", "Luca Toni", "Mauro Icardi", "Neymar", "Sergio Agüero"],
    2015: ["Antoine Griezmann", "Cristiano Ronaldo", "Gonzalo Higuaín", "Harry Kane", "Luis Suárez", "Robert Lewandowski", "Zlatan Ibrahimović"],
    2016: ["Cristiano Ronaldo", "Edin Dzeko", "Edinson Cavani", "Harry Kane", "Lionel Messi", "Pierre-Emerick Aubameyang"], 2017: ["Ciro Immobile", "Cristiano Ronaldo", "Edinson Cavani", "Harry Kane", "Lionel Messi", "Mauro Icardi", "Mohamed Salah", "Robert Lewandowski"],
    2018: ["Fabio Quagliarella", "Kylian Mbappé", "Lionel Messi", "Mohamed Salah", "Pierre-Emerick Aubameyang", "Robert Lewandowski", "Sadio Mané"],
    2019: ["Ciro Immobile", "Jamie Vardy", "Kylian Mbappé", "Lionel Messi", "Robert Lewandowski"],
    2020: ["Cristiano Ronaldo", "Erling Haaland", "Harry Kane", "Kylian Mbappé", "Lionel Messi", "Robert Lewandowski"],
    2021: ["Ciro Immobile", "Heung-min Son", "Karim Benzema", "Kylian Mbappé", "Mohamed Salah", "Robert Lewandowski"],
    2022: ["Christopher Nkunku", "Erling Haaland", "Kylian Mbappé", "Niclas Füllkrug", "Robert Lewandowski", "Victor Osimhen"],
    2023: ["Artem Dovbyk", "Erling Haaland", "Harry Kane", "Kylian Mbappé", "Lautaro Martínez"],
    2024: ["Harry Kane", "Kylian Mbappé", "Mateo Retegui", "Mohamed Salah", "Ousmane Dembélé", "Raphinha", "Serhou Guirassy"],
    2025: ["Erling Haaland", "Harry Kane", "Kylian Mbappé", "Lautaro Martínez"]}
# Record battu ou egale
RECORDS = {2007: ["Cristiano Ronaldo"], 2009: ["Lionel Messi"], 2010: ["Cristiano Ronaldo"],
    2011: ["Lionel Messi"], 2013: ["Cristiano Ronaldo"], 2015: ["Gonzalo Higuaín", "Jamie Vardy"], 2017: ["Mohamed Salah"],
    2019: ["Ciro Immobile", "Kevin De Bruyne", "Lionel Messi", "Thomas Müller"],
    2020: ["Robert Lewandowski"],
    2022: ["Erling Haaland", "Lionel Messi"],
    2023: ["Harry Kane", "Lamine Yamal"],
    2024: ["Mohamed Salah"],
    2025: ["Bruno Fernandes", "Kylian Mbappé"]}
