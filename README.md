# Client Insight & Data 
Projet  de simulation d'analyse de données d'une maison de joaillerie VCA
> **Toutes les données de ce projet sont 100% simulées.** Aucune donnée
> réelle n'est utilisé. 

---

## Pourquoi ce projet

Le projet couvre deux volets qui se répondent : une expertise **valeur
et fidélisation client** (dépense client observée, rétention, panier moyen, RFM) et une expertise
**parcours client omnicanal** (boutique / digital / événementiel), le tout au
service d'une mission transverse d'**harmonisation des indicateurs entre le
siège et les marchés**. Ce projet reproduit cette chaîne complète, de la
donnée brute au dashboard de restitution, pour démontrer une approche
concrète plutôt que déclarative de ces sujets.

## Ce que couvre le projet

| Thématique | Où | Détail |
|---|---|---|
| Génération de données | `data/` | Base clients / transactions / points de contact CRM multi-marchés, 23 mois calendaires, avec dynamique comportementale réaliste |
| Requêtes SQL | `sql/` | 6 requêtes BigQuery : dépense client observée, rétention/cohortes, panier moyen, mix omnicanal, harmonisation marchés, segmentation RFM |
| Analyse Python | `analysis/` | Script pandas qui recalcule les mêmes indicateurs et exporte le JSON consommé par le dashboard |
| Documentation KPI | `kpi-documentation/` | Définition, formule, usage métier et limites de chaque indicateur |
| Dashboard | `dashboard/` | Restitution en une page HTML autonome, esthétique "maison de luxe" (ivoire / noir / or), thème clair/sombre |

## Structure du repo

```
vca-client-insight-portfolio/
├── data/
│   ├── generate_synthetic_data.py      # génération des 3 tables sources
│   ├── customers.csv
│   ├── transactions.csv
│   └── touchpoints.csv
├── sql/
│   ├── 01_clv_par_marche_tier.sql
│   ├── 02_retention_cohortes.sql
│   ├── 03_panier_moyen_frequence.sql
│   ├── 04_mix_omnicanal.sql
│   ├── 05_harmonisation_marches.sql
│   └── 06_segmentation_rfm.sql
├── analysis/
│   └── build_dashboard_data.py         # pandas -> dashboard/vca_dashboard_data.json
├── kpi-documentation/
│   └── documentation_kpis.md
├── dashboard/
│   ├── vca_client_insight_dashboard.html   # dashboard autonome (1 fichier)
│   └── vca_dashboard_data.json
├── docs/
│   └── index.html                      # copie du dashboard, pour GitHub Pages
└── requirements.txt
```

Les requêtes SQL de `sql/` sont écrites en dialecte **Google BigQuery** ; elles
sont fournies comme livrable de compétence technique (elles ciblent des tables
`client_insight.customers` / `client_insight.transactions` qu'il faudrait
charger dans un projet BigQuery pour les exécuter telles quelles). La logique
métier équivalente est réimplémentée en pandas dans `analysis/build_dashboard_data.py`,
qui est le script réellement exécuté pour produire les données du dashboard.


## Choix de conception notables

- **Harmonisation siège/marchés** : toute transaction porte un montant en
  devise locale *et* son équivalent EUR ; tous les indicateurs consolidés
  utilisent exclusivement l'EUR, sur une fenêtre de 23 mois calendaires identique pour
  tous les marchés (voir `kpi-documentation/documentation_kpis.md`, section 1).
- **Dépense observée moyenne ET médiane** : la distribution de la dépense est très
  asymétrique en joaillerie (quelques achats Haute Joaillerie très élevés) ;
  la médiane évite de surestimer la valeur du client "typique" d'un segment.
- **RFM en complément du tier CRM**, pas à sa place : le tier reflète la
  valeur cumulée historique, le RFM le comportement récent — un client Very
  VIP inactif depuis 8 mois reste "Very VIP" dans son tier mais apparaît
  "À risque" en RFM, ce qui déclenche une action différente.
- **Design volontairement différent d'un précédent portfolio** (Air France,
  univers Ground Ops / OTP, palette marine et rouge) : ici palette ivoire /
  noir / or, typographie serif + sans-serif, ornement géométrique abstrait
  (aucun motif, logo ou photo d'une maison de joaillerie réelle).
- **Calibration sur des sources de marché publiques réelles** : la
  concentration de valeur client, le poids relatif des marchés et la part du
  canal digital ont été comparés à des rapports publics (Richemont, Bain &
  Company / Altagamma, Business of Fashion, Grand View Research) avant de
  fixer les paramètres du générateur — voir
  `kpi-documentation/documentation_kpis.md`, section 9 "Sources et
  calibration marché", pour le détail sourcé et les limites assumées.


## Reproduction du dashboard

Depuis la racine du dépôt :

```bash
python -m pip install -r requirements.txt
python data/generate_synthetic_data.py
python analysis/build_dashboard_data.py
python -m unittest discover -s tests
```

La première date d'achat (NULL pour non-acheteurs) et l'activité à six mois sont dérivées des achats observés. La fenêtre couvre 23 mois complets (septembre 2024 à juillet 2026 inclus). Les tables BigQuery sont des requêtes illustratives non exécutées sur un compte distant ; les définitions et agrégations sont alignées sur pandas, avec une seule fenêtre et un test de cohérence des données. Le JSON complet inclut la matrice des cohortes ; le template embarque un sous-ensemble des résultats calculés dans les deux pages HTML. Rétention pondérée, cohortes éligibles, cellules zéro incluses. Dépense observée ≠ CLV prédictive. Les associations de parcours ne permettent pas d’inférer la causalité.
