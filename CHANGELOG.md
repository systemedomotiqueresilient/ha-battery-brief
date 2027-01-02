# Changelog

Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/), versions selon [SemVer](https://semver.org/lang/fr/).

## [0.1.4] - 2027-01-02

Retour de l'essai de terrain : un capteur d'ouverture défectueux a perdu 88 points de pile en 19 heures sans être signalé, faute de 7 jours de mesures.

### Ajouté
- Baisse rapide : dès 12 heures après la première mesure de la pile et au moins 20 points perdus, la vitesse de baisse est calculée sans attendre 7 jours (moyenne depuis la première mesure, donc sans effet sur la chute normale d'une pile en fin de vie). Pour un cycle commencé avant cette version, le repère est la première mesure reçue après la mise à jour.
- Appareil « à surveiller » quand sa pile serait vide en moins de 10 jours (au moins 10 % par jour), même sans autonomie annoncée ni appareil identique, avec un avertissement qui dit combien de points ont été perdus et en combien de temps. Un premier cycle partiel n'est toujours pas jugé.
- Notification au téléphone admin quand un appareil devient « à surveiller », une seule fois par pile, dans le message groupé habituel.

## [0.1.3] - 2027-01-01

Retour de l'essai de terrain sur des capteurs d'ouverture Sonoff.

### Corrigé
- Appareils identiques : la comparaison des vitesses de baisse se fait sur le fabricant et la référence de l'appareil quand Home Assistant la connaît, sinon sur le fabricant et le modèle comme avant. Sous Zigbee2MQTT, le modèle n'est qu'une description commune à plusieurs produits (« Contact sensor ») : un SNZB-04 et un SNZB-04P, aux piles très différentes, ne sont plus comparés entre eux.

## [0.1.2] - 2026-12-30

Battery Brief est au catalogue du Marketplace depuis le 30 décembre 2026.

### Corrigé
- La découverte relancée au démarrage de Home Assistant passe par `async_at_started` : recharger l'intégration après le démarrage (par exemple après un changement d'options) ne journalise plus l'erreur « Unable to remove unknown job listener » (remarque de la revue du catalogue).

## [0.1.1] - 2026-12-29

Retours du premier essai réel.

### Ajouté
- Dernier écran de l'ajout de l'intégration : où retrouver la page (menu de gauche sous le nom « Battery Brief », ou « Hub SDR » quand les pages SDR sont regroupées) et première étape à faire.

### Corrigé
- Une pile n'apparaît plus deux fois quand son appareil donne à la fois un niveau en % et un capteur binaire « pile basse » (Matter, Zigbee2MQTT) : le capteur binaire est exclu d'office, et réintégrable à la main.

## [0.1.0] - 2026-12-29

Première version, pour la demande d'entrée au catalogue du Marketplace.

### Ajouté
- Découverte automatique des piles : capteurs de classe « batterie » en % et capteurs binaires « pile basse », y compris ceux ajoutés plus tard (registre des entités). Suivi par identifiant du registre : un renommage d'entité est suivi.
- Rechargeables exclus d'office (application mobile, appareils qui ont un capteur « en charge »), ainsi que les doublons de Battery Notes ; inclusion ou exclusion possible à la main.
- Page « Battery Brief » (brique du Hub SDR, socle hub_sdr 0.3.4) : une barre par pile, du rouge au vert en passant par les couleurs intermédiaires, avec le seuil marqué ; sections Piles, Alertes et Historique.
- Seuil de pile basse par défaut (15 %) et par appareil, dans la plage 10 à 30 %, avec hystérésis de 5 points.
- Alerte « ne répond plus » après 24 h par défaut (6 à 168 h) ; plusieurs appareils muets d'une même intégration donnent un seul message « vérifie la passerelle ».
- Relève biaisée : un appareil qui revient d'une absence avérée avec une pile bien plus chargée, alors qu'il n'était pas sous son seuil, est marqué « relève peu fiable » ; son seuil est relevé au niveau d'extinction appris plus 5 points, ou une dérogation au-dessus de 30 % est proposée à l'administrateur. Une dérogation confirmée grise le réglage du seuil jusqu'au prochain changement de pile, où l'administrateur choisit de la garder ou de revenir à 30 %.
- Questions à l'administrateur (« pile neuve ? », « pile remplacée ? », « dérogation ? ») par une réparation, un bandeau dans la page et un récapitulatif sur le téléphone.
- Durée de vie de chaque pile : la première découverte vaut mise en service ; cycles clos au remplacement confirmé ; vitesse de baisse en % par jour ; appareil signalé « à surveiller » quand sa pile baisse 3 fois plus vite que l'autonomie annoncée (facultative) ou que les appareils identiques. Un premier cycle partiel n'est jamais jugé.
- Capteurs : piles basses, appareils muets, questions en attente, pile la plus faible, âge de chaque pile, téléphone admin.
- Notifications groupées vers le téléphone admin, sans répétition. Convention commune : `admin_phone.py` 1.3.0 copié tel quel depuis ha-sdr (SHA-256 `38f74609…8ddf8`).
- Compléments du Hub SDR : Battery Notes et Battery State Card.
- Options, diagnostics sans noms ni identifiants, textes FR et EN, icône.
- Barème de qualité (54 règles, argent) vérifié par `iqs_check.py` 1.1.0 ; manifest vérifié par `check_manifest.py` ; couverture de test d'au moins 95 % ; garde de tests « aucun accès disque sur la boucle ».
