# Feuille de route

Historique des versions : [CHANGELOG.md](CHANGELOG.md).

## En cours

- Suivi en réel du capteur de porte qui vide ses piles très vite (pile neuve posée pour l'essai) : vérifier la détection « à surveiller » et ajuster les réglages choisis pour la 0.1 (remontée de 25 points, marge de 5 points, facteur 3).

## Prévu

- **Qualité du lien radio** (décision de Mathieu du 2026-12-02 : version future, après une première version fiable) : tenir compte du LQI ou du RSSI moyen de chaque appareil à pile pour estimer une baisse rapide, et conseiller de rapprocher ou d'ajouter un routeur Zigbee (exemple : Frient Zigbee Range Extender). Quand l'autonomie fond, afficher « lien radio faible » comme cause probable.
- **Relais vers Sentinel Report** : faire remonter piles basses, appareils muets, relèves biaisées et appareils suspects dans le rapport de Sentinel Report, pour l'administrateur qui n'ouvre pas la page. Méthode à chercher avec l'agent Sentinel Report, par une interface publique seulement.
- Reconnaître dans les Compléments une carte Lovelace installée (Battery State Card), quand le socle hub_sdr le permettra.

## Idées

- Lien avec Device Passport : date d'achat de l'appareil à côté de la mise en service de la pile.
- Type de pile lu dans les entités publiques de Battery Notes, s'il est installé.
- Entités *nombre* de classe batterie.
- Écart exact qui fait juger un appareil « à surveiller » (3 fois plus vite en 0.1.0) à ajuster d'après les premiers retours.

## Jalons

- 2026-12-02 : idée et nom validés par Mathieu (fiche Evernote 20), nom vérifié libre.
- 2026-12-29 : nom revérifié libre (HACS default, cœur HA, GitHub), v0.1.0 développée, essai réel, v0.1.1, demande d'entrée au catalogue.
- 2026-12-30 : au catalogue du Marketplace.
