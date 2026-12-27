# Déployer sur Google Cloud

L'application tourne sur une machine Compute Engine : le calcul est long, et les données doivent rester sur le disque.
Tout se fait depuis Cloud Shell (l'icône de terminal dans la console Google Cloud), sans rien installer.

```bash
gcloud config set project ID_DU_PROJET
git clone https://github.com/MaximusDonald/the_best && cd the_best
bash deploiement/gcp.sh creer
```

Ouvre ensuite l'adresse affichée. La première visite lance la préparation en arrière-plan ; tu peux fermer la page.

| Commande | Effet |
|---|---|
| `etat` | adresse et avancement du calcul |
| `journal` | derniers messages de l'installation et du calcul |
| `reduire` | passe à une petite machine, une fois le calcul fini |
| `agrandir` | revient à 16 Go pour un nouveau calcul |
| `maj` | installe la dernière version de GitHub (interrompt un calcul en cours, qui reprend à la prochaine visite) |
| `recalculer` | efface les données et repart de zéro |
| `supprimer` | supprime la machine, ses données, l'adresse et la règle réseau |

Le site est en HTTP et ouvert à tous : il n'y a ni compte ni donnée privée. Aucun token n'est nécessaire.
