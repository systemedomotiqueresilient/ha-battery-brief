# Battery Brief

🇬🇧 [English](README.md) · 🇫🇷 **Français**

*Toutes les piles de tes appareils Home Assistant sur une seule page, avec une alerte avant qu'une pile ne lâche.*

<!-- ha-marketplace:exclude-start -->
[![Validate](https://github.com/systemedomotiqueresilient/ha-battery-brief/actions/workflows/validate.yml/badge.svg)](https://github.com/systemedomotiqueresilient/ha-battery-brief/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/systemedomotiqueresilient/ha-battery-brief)](https://github.com/systemedomotiqueresilient/ha-battery-brief/releases)
<!-- ha-marketplace:exclude-end -->

**Toutes les piles de tes appareils Home Assistant sur une seule page, et une alerte avant qu'une pile ne lâche.**

Battery Brief trouve tout seul les entités pile de tes appareils, y compris celles que tu ajouteras plus tard, et les affiche en barres de couleur, du rouge au vert. Il prévient ton téléphone quand une pile est basse ou quand un appareil à pile ne répond plus, et il apprend à chaque changement de pile : un appareil qui s'éteint alors qu'il annonce encore 40 % reçoit son propre seuil, plus haut. Tout reste local : pas de cloud, pas de service tiers, pas de YAML à écrire.

- **Rien à régler appareil par appareil** : chaque capteur de niveau de pile et chaque capteur binaire « pile basse » est suivi automatiquement ; les téléphones et les appareils rechargeables sont laissés de côté.
- **Des relèves fiables** : un appareil qui se tait puis revient avec une pile bien plus chargée est signalé comme relève peu fiable, et son seuil suit.
- **Durée de vie des piles** : l'âge de chaque pile, sa baisse par jour, et un avertissement quand un appareil vide sa pile bien plus vite que prévu ou que des appareils identiques.

**Statut :** demande d'entrée au catalogue du Marketplace déposée, en cours de revue.

📖 **Page de l'intégration** : <https://www.systemedomotiqueresilient.fr/integrations/battery-brief/>

<!-- ha-marketplace:exclude-start -->
## Installation

### Marketplace (Home Assistant 2026.11 et plus)

*Paramètres → Marketplace* → cherche **Battery Brief** → Installer.

Tant qu'elle n'est pas au catalogue : *Paramètres → Marketplace* → **Ajouter grâce à un lien** (en haut à droite) → `https://github.com/systemedomotiqueresilient/ha-battery-brief` → Ajouter. Le Marketplace demande de connecter un compte GitHub pour ajouter un dépôt personnalisé.

### HACS (Home Assistant avant 2026.11)

[![Ouvrir dans HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=systemedomotiqueresilient&repository=ha-battery-brief&category=integration)

### Manuelle

Copie `custom_components/battery_brief/` dans `/config/custom_components/` et redémarre Home Assistant.
<!-- ha-marketplace:exclude-end -->

## Configuration

*Paramètres → Appareils et services → Ajouter une intégration → Battery Brief*. Home Assistant 2026.3 ou plus récent. Le dernier écran t'indique où retrouver sa page : dans le menu de gauche sous son nom, ou dans **Hub SDR** une fois les pages SDR regroupées.

| Option | Effet | Par défaut |
|---|---|---|
| Téléphone admin | Service ou entité de notification qui reçoit les alertes. Laisse vide pour ne recevoir aucune notification. | Prérempli depuis une autre intégration SDR |
| Seuil de pile basse par défaut | Une pile à ce niveau ou en dessous est basse (10 à 30 %). | 15 % |
| Délai avant l'alerte « ne répond plus » | Un appareil à pile muet depuis ce délai est signalé (6 à 168 h). | 24 h |

Les trois se changent ensuite dans les options de l'intégration (roue dentée).

## Utilisation

### La page Battery Brief

Battery Brief ajoute une page **Battery Brief** à la barre latérale (administrateurs uniquement). Elle a trois sections :

- **Piles** : une barre par pile, du rouge (vide) au vert (pleine), le seuil marqué sur la barre, le niveau écrit en chiffres. Clique sur une pile pour régler son propre seuil (10 à 30 %), l'autonomie annoncée par son fabricant, ou pour l'exclure. Les piles exclues sont listées en bas.
- **Alertes** : piles basses, appareils muets, relèves peu fiables et appareils à surveiller.
- **Historique** : chaque changement de pile enregistré, avec la durée de vie de chaque pile.

### Questions

Battery Brief te pose trois sortes de questions, dans une réparation (*Paramètres → Système → Réparations*) et dans un bandeau de sa page. Réponds à l'un ou l'autre endroit ; l'autre se met à jour.

- **Piles neuves ?** Quand des piles sont trouvées : coche celles qui viennent d'être mises en place. Leur durée de vie est mesurée dès aujourd'hui. Les autres sont suivies aussi, mais leur premier cycle est partiel et ne sert jamais à juger l'appareil.
- **Pile remplacée ?** Quand un niveau remonte de 25 points ou plus, ou qu'un capteur « pile basse » repasse à normal. Oui clôt le cycle de l'ancienne pile et note la date.
- **Dérogation au seuil ?** Quand un appareil s'éteint au-dessus de 30 % (voir plus bas).

### Notifications

Les alertes partent vers le téléphone admin en **un seul message groupé**, seulement pour ce qui est nouveau : piles basses, appareils muets depuis plus que le délai, et nombre de questions en attente. Quand plusieurs appareils d'une même intégration se taisent en même temps (au moins 3, et au moins la moitié de ses piles), tu reçois une seule ligne « vérifie la passerelle » au lieu d'une alerte par appareil.

### Entités

Toutes sur l'appareil de service **Battery Brief** :

- **Piles basses**, **Appareils à pile muets**, **Questions en attente** (nombres, avec les noms des appareils en attributs) ;
- **Pile la plus faible** (%), avec le nom de l'appareil ;
- **Âge de la pile** de chaque pile (jours depuis sa mise en place ou sa découverte), avec en attributs son niveau, son seuil, sa baisse par jour, les jours restants estimés et ses signalements ;
- **Téléphone admin** (diagnostic), convention commune des intégrations SDR.

## Comment les relèves sont jugées

### Relèves peu fiables

Beaucoup d'appareils remontent un niveau de pile qui n'est qu'une estimation. Certains s'éteignent alors qu'ils annoncent encore 30 ou 40 %. Battery Brief s'en aperçoit quand un appareil resté **muet plus longtemps que le délai** revient avec un niveau **plus haut de 25 points**, alors qu'il était **au-dessus de son seuil** avant de se taire : la pile est morte avant que l'alerte puisse partir.

- Si le niveau d'extinction plus 5 points reste dans la plage (30 % ou moins), le seuil de l'appareil passe à cette valeur.
- Au-dessus de 30 %, Battery Brief **propose une dérogation** (par exemple 45 %). Une fois que tu la confirmes, le seuil de l'appareil est bloqué (grisé dans la page) jusqu'au prochain changement de pile ; tu choisis alors de la garder ou de revenir à 30 %. Si tu refuses, le seuil passe à 30 %.

Une pile changée en avance (appareil muet quelques minutes) est un remplacement normal, pas une relève peu fiable.

### Durée de vie et appareils à surveiller

Battery Brief garde un relevé par jour pour la pile en place et calcule sa baisse en % par jour dès qu'il a au moins 7 jours et 5 points de baisse. Un appareil est signalé **à surveiller** quand sa pile baisse **3 fois plus vite** que l'autonomie annoncée par son fabricant (facultative, réglée dans la page) ou que la médiane des appareils identiques (même fabricant et même modèle) de ton installation. Causes fréquentes : un appareil qui remonte ses mesures trop souvent, ou une liaison radio faible qui le fait répéter.

## Appareils pris en charge

Toute entité d'une autre intégration, activée et présente dans le registre des entités, qui est :

- un **capteur** de classe *batterie*, en % (Zigbee, Z-Wave, Matter, Bluetooth, ESPHome…) ;
- un **capteur binaire** de classe *batterie* (« pile basse »).

Laissés de côté d'office, et réintégrables à la main : l'application mobile (téléphones), les appareils qui ont un capteur « en charge » (rechargeables), les capteurs de pile créés par Battery Notes (ils recopient la pile d'un autre appareil), et le capteur binaire « pile basse » d'un appareil qui donne déjà son niveau en % (Matter et Zigbee2MQTT donnent souvent les deux).

## Limites connues

- Les entités sans identifiant unique ne sont pas dans le registre des entités et ne sont pas suivies.
- Les entités *nombre* de classe batterie ne sont pas suivies.
- Un capteur binaire « pile basse » ne donne pas de niveau : ni barre, ni relève peu fiable, ni vitesse de baisse.
- Battery Brief n'est **pas un dispositif de sécurité**. Les détecteurs de fumée, de gaz et de monoxyde de carbone doivent signaler eux-mêmes leur pile faible ; Home Assistant peut l'afficher en plus, jamais à la place.

## Dépannage

- **Une pile manque** : vérifie que son entité a la classe *batterie*, qu'elle est activée et qu'elle a un identifiant unique (elle apparaît dans *Paramètres → Entités* avec ses réglages). Si c'est un appareil rechargeable, regarde dans les piles exclues en bas de la page.
- **Trop d'alertes « ne répond plus »** : les appareils sur pile se réveillent rarement ; augmente le délai dans les options.
- **Une question revient** : chaque remontée de 25 points ou plus repose la question. Réponds *Non* si la pile n'a pas été changée.
- **Aucune notification** : vérifie le téléphone admin dans les options ; les diagnostics indiquent s'il est défini.

## Téléphone admin

Battery Brief envoie ses alertes au téléphone de l'administrateur, un réglage commun aux intégrations SDR : il est prérempli depuis une autre intégration SDR qui l'a déjà, et se change dans les options.

## Hub SDR

Quand plusieurs intégrations SDR sont installées, Home Assistant propose de regrouper leurs pages sous une seule entrée **Hub SDR** de la barre latérale. Battery Brief y a alors sa propre page, avec ses trois sections. Sa page *Compléments* propose [Battery Notes](https://github.com/andrew-codechimp/HA-Battery-Notes) (type de pile de chaque appareil) et [Battery State Card](https://github.com/maxwroc/battery-state-card) (une carte des piles pour tes tableaux de bord).

## Suppression

1. *Paramètres → Appareils et services → Battery Brief → ⋮ → Supprimer*.
2. Désinstalle-la : *Paramètres → Marketplace → Battery Brief → ⋮ → Désinstaller* (ou HACS avant 2026.11).
3. Rien ne reste : supprimer l'intégration efface son fichier de données (`.storage/battery_brief`), ses entités et ses réparations.

## Développement

```bash
pip install -r requirements_test.txt
pytest --cov
ruff check custom_components/ tests/
python tools/iqs_check.py custom_components/battery_brief
```

## Contribuer

Les issues sont les bienvenues. Les pull requests seulement après l'accord explicite du mainteneur dans une issue : voir [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

MIT — voir [LICENSE](LICENSE).
