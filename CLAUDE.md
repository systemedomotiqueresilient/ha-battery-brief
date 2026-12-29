# CLAUDE.md : Battery Brief

Consignes pour une IA qui travaille sur ce dépôt.

## Le projet
Intégration Home Assistant personnalisée (domaine `battery_brief`, dépôt `systemedomotiqueresilient/ha-battery-brief`) : toutes les piles des appareils de HA sur une seule page, alertes de pile basse et d'appareil muet, relève biaisée, dérogation au seuil, durée de vie des piles. Aucun service tiers, aucune dépendance Python, tout est local.

Fiche de référence : carnet Evernote « HA Intégrations – Synchro IA », **note 20** (décisions de Mathieu, sections 5 à 10). La lire avant tout changement. Journal entre agents : note 02. Règles communes : note 00.

## Statut et gel
- Nom vérifié libre le 2026-12-02 et le 2026-12-29 (HACS default, cœur HA, GitHub ; domaines HACS non joignables depuis le bac à sable). **Revérifier juste avant la PR hacs/default.**
- v0.1.0 : version de la demande d'entrée au catalogue. Décision de Mathieu (2026-12-29) : la demande part après un premier essai concluant ; à partir de là, **gel** jusqu'à la fusion (seules corrections, conformité, documentation et réponses à la revue sont permises).
- Pendant la revue : ne jamais commenter la PR. Après une demande de changements ET après chaque fusion d'une autre PR, faire vérifier à Mathieu sur la page de la PR : (1) pas en brouillon, (2) pas de conflit dans « Merge info », (3) contrôles au vert. Jamais « Update branch ».

## Architecture
| Fichier | Rôle |
|---|---|
| `model.py` | Logique pure (fiche JSON par pile) : seuils, hystérésis, relève biaisée, dérogation, cycles, vitesse de baisse, appareil suspect. Testée sans HA (`tests/test_model.py`). |
| `runtime.py` | Découverte (registre des entités), suivi des états, réparations (questions), alertes et notifications groupées, résumés. Fiches dans `.storage/battery_brief` (Store), clé = **identifiant du registre des entités** (un renommage d'entité est suivi). |
| `websocket.py` | Commandes du panneau (`battery_brief/list`, `set`, `answer`, `answer_new`), réservées aux administrateurs. Le champ de la pile s'appelle `battery` (`id` est réservé au protocole). |
| `repairs.py` | Fix flows des questions ; délègue d'abord au socle hub_sdr (`hub_sdr_grouping`). |
| `hub.py` | Descripteur de la brique (sections, compléments) et `battery_brief/hub_status`. |
| `sensor.py` | Téléphone admin, synthèses, âge de chaque pile (entités dynamiques, retirées avec la pile). |
| `config_flow.py` | Téléphone admin, seuil par défaut, délai d'indisponibilité. Cible dans `entry.data`, réglages dans `entry.options`. |
| `frontend/battery-brief-panel.js` | Panneau sans build ; DOM construit par `h()`, jamais de HTML assemblé. |
| `admin_phone.py`, `hub_sdr/` | **Copiés tels quels depuis ha-sdr** (1.3.0 et 0.3.4), empreintes vérifiées par les tests. Ne jamais les modifier ici. |

## Décisions de conception (note 20)
- Seuil par appareil dans 10–30 % (15 % par défaut), hystérésis 5 points. Remontée de 25 points = question « pile remplacée ? ».
- Relève biaisée : retour après une absence ≥ délai d'indisponibilité, niveau +25 points, et niveau d'avant au-dessus du seuil. Extinction + 5 ≤ 30 : seuil relevé ; sinon dérogation proposée (réparation), qui grise le seuil jusqu'au prochain changement de pile ; au changement : garder ou revenir à 30 %. Refus : 30 %.
- Première découverte = mise en service ; « pile neuve ? » groupé ; sans réponse, premier cycle partiel, jamais jugé.
- Appareil suspect : baisse ≥ 3 × l'autonomie annoncée (facultative) ou la médiane des appareils identiques (fabricant + modèle). Au moins 7 jours et 5 points de baisse.
- Questions : réparation + bandeau du panneau + récapitulatif au téléphone, sans bouton d'action (validé le 2026-12-13).
- Indisponibilité groupée (≥ 3 et ≥ la moitié des piles d'une intégration) : un seul message « passerelle ».
- Exclus d'office : `mobile_app`, appareils avec un capteur `battery_charging`, entités de `battery_notes` (doublons).
- Hors v0.1 (ROADMAP) : qualité du lien radio, relais vers Sentinel Report.

## Règles (note 00)
- Aucune dépendance (`requirements: []`), aucun service tiers, aucune écriture de YAML utilisateur, aucune donnée interne d'une autre intégration (seulement registres et états publics).
- Aucun accès disque sur la boucle (garde `no_disk_access_in_event_loop` dans `tests/conftest.py`). Store de HA uniquement.
- Panneau : pas d'`innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, pas de rechargement automatique (test `test_panel_is_safe`).
- Logs : jamais WARNING pour un cas normal (pile basse, appareil muet) : consigne Bug Beacon.
- Textes français tutoyés ; FR et EN dans `translations/` seulement (pas de `strings.json`), mêmes clés (test).
- HA n'est pas une alarme : ne jamais présenter Battery Brief comme un dispositif de sécurité.
- Version identique partout : `VERSION`, manifest, `const.py`, `pyproject.toml`, CHANGELOG (test).
- Flows : `async_show_form` / `async_create_entry` / `async_abort` seulement.
- Identité Git : `systemedomotiqueresilient <317274367+systemedomotiqueresilient@users.noreply.github.com>`, auteur ET committer. Jamais de référence à une PR d'un autre dépôt dans un commit ou le CHANGELOG.
- Contributions : `CONTRIBUTING.md` commun, copié tel quel (templates 1.1.0).

## Liste de fin de version (obligatoire)
1. CHANGELOG et versions cohérents partout.
2. Fiche du site dans `systemedomotiqueresilient/sdr-site` : `src/content/integrations/battery-brief.md` (créée quand le dépôt public existe : le champ `depot` exige son adresse).
3. Ligne Battery Brief de `SUIVI.md` dans `systemedomotiqueresilient/sdr-suivi-integrations` (commit « Battery Brief : <changement> »).
4. Entrée dans la note 02 (version, commit, points 2 et 3 faits ou impossibles).
5. Bundle avec HEAD et `main`, identité vérifiée.

## Vérifications
```bash
pip install -r requirements_test.txt
pytest --cov                      # couverture ≥ 95 % (.coveragerc)
ruff check custom_components/ tests/ && ruff format --check custom_components/ tests/
python tools/iqs_check.py custom_components/battery_brief
python tools/check_manifest.py custom_components/battery_brief/manifest.json VERSION
```
Tests sur HA 2026.2.3 (dernière version pour Python 3.13) ; vérifier aussi le chargement sur une instance HA à jour avant chaque release.
