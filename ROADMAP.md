# Feuille de route

Historique des versions : [CHANGELOG.md](CHANGELOG.md).

## En cours

- Premier essai réel chez Mathieu (instance de test RPi 4, puis production), avec le capteur de porte qui vide ses piles très vite comme cas réel. La demande d'entrée au catalogue part après cet essai concluant ; ensuite, gel jusqu'à la fusion.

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
- 2026-12-29 : nom revérifié libre (HACS default, cœur HA, GitHub), v0.1.0 développée.
