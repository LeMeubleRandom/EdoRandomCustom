# EdoRandomCustom

Projet de cartes personnalisées pour **EDOPro / Project Ignis**.

Une grande partie de ce dépôt est consacrée à une bibliothèque d’illustrations
HD de cartes. Cette collection comprend également des versions **OverFrame**
pour une partie des cartes.

Le dépôt contient aussi les bases de données, les scripts Lua et les
illustrations nécessaires à l’utilisation de cartes personnalisées dans
EDOPro. Les cartes sont réparties entre deux ensembles :

- **Reclaimer / Halo** : 12 cartes utilisant les identifiants `955000001` à
  `955000012`.
- **Hieratic** : 1 carte utilisant l’identifiant `987000001`.

## Cartes incluses

### Reclaimer / Halo

|        ID | Nom                           |
| --------: | ----------------------------- |
| 955000001 | The Chosen One                |
| 955000002 | The Fallen One                |
| 955000003 | `"I Need A Weapon"`           |
| 955000004 | Earth Recruits                |
| 955000005 | Elites Soldiers               |
| 955000006 | Infested Sanghel `"Elites"`   |
| 955000007 | The Gravemind                 |
| 955000008 | Space Recruits                |
| 955000009 | Installation 04               |
| 955000010 | Infested Recruits             |
| 955000011 | Recruits in Plague            |
| 955000012 | Infested Humanoid `"Spartan"` |

Les scripts de ces cartes se trouvent dans `script/Reclaimer/`.

### Hieratic

|        ID | Nom                     |
| --------: | ----------------------- |
| 987000001 | Hieratic Dragon of Seth |

Le script de cette carte se trouve dans `script/Hieratic/`.

## Illustrations HD et OverFrame

Le dossier `pics/` contient une collection de plus de 15 000 illustrations,
principalement en haute résolution. Les fichiers y sont nommés avec l’ID de
la carte, par exemple `pics/101403130.jpg`.

Une partie de cette collection est proposée en **OverFrame**. Ces versions
font partie des ressources graphiques du dépôt et sont utilisées comme
illustrations de cartes dans EDOPro. Elles sont associées à l’ID de la carte
concernée.

- `pics/` : bibliothèque principale des illustrations HD, avec les versions
  OverFrame disponibles.
- `protoCustom/` : illustrations de prototypes ou de références pour les cartes
  personnalisées.
- `skysaviorPics/` : ressources graphiques supplémentaires, regroupées par
  catégorie.

Les fichiers `protoCustom/` et `skysaviorPics/` ne sont pas nécessaires au
chargement des cartes dans EDOPro. La collection `pics/` constitue la source
principale des illustrations utilisées par le client.

## Structure du dépôt

```text
EdoRandomCustom/
├── halo.cdb                  # Données des cartes Reclaimer / Halo
├── hieratic.cdb              # Données de la carte Hieratic
├── strings.conf              # Noms des archetypes personnalisés
├── script/
│   ├── MeubleConstant.lua    # Constantes communes
│   ├── Reclaimer/            # Scripts des cartes 955000001 à 955000012
│   └── Hieratic/             # Script de la carte 987000001
├── pics/                     # Bibliothèque HD, dont certaines images OverFrame
├── protoCustom/              # Illustrations de prototypes et de références
└── skysaviorPics/            # Ressources graphiques supplémentaires
```

## Installation

### Installation manuelle

1. Fermez EDOPro.
2. Localisez le dossier `repositories` de votre installation EDOPro.
3. Copiez le contenu de ce dépôt dans ce dossier, en conservant les chemins relatifs.
4. Redémarrez EDOPro.

_facultatif_ : Si vous souhaitez que cette extension soit automatiquement mise à jour, copier le contenu de `configFile` dans votre propre dossier `config` de votre installation EDOPro.

Après l’installation, le dossier doit contenir au minimum :

```text
repositories/
└── EdoRandomCustom/
    ├── halo.cdb
    ├── hieratic.cdb
    ├── strings.conf
    ├── script/
    └── pics/
```

### Installation avec Git

Depuis le dossier `repositories` d’EDOPro :

```bash
git clone https://github.com/LeMeubleRandom/EdoRandomCustom.git EdoRandomCustom
```

_facultatif_ : Si vous souhaitez que cette extension soit automatiquement mise à jour, copier le contenu de `configFile` dans votre propre dossier `config` de votre installation EDOPro.

Puis redémarrez EDOPro.

## Développement

Les fichiers Lua suivent le modèle des scripts de cartes d’EDOPro. Chaque script
est nommé avec l’identifiant de la carte, par exemple `c955000001.lua`.

Pour ajouter ou modifier une carte :

1. Ajouter ou mettre à jour sa fiche dans la base `.cdb` correspondante.
2. Ajouter ou mettre à jour son script Lua dans `script/`.
3. Ajouter son illustration HD dans `pics/`, avec un nom correspondant à son ID.
   Ajouter une variante OverFrame sous le même ID si elle est disponible.
4. Ajouter les nouveaux noms d’archetypes dans `strings.conf` si nécessaire.

Les constantes communes aux cartes Reclaimer sont centralisées dans
`script/MeubleConstant.lua`.

## Compatibilité

Ce projet est conçu pour **EDOPro / Project Ignis**. Une version récente
d’EDOPro est recommandée afin de bénéficier des API Lua et des constantes
utilisées par les scripts.

## Remarque

Ces cartes sont personnalisées et ne sont pas des cartes officielles de Yu-Gi-Oh!.
