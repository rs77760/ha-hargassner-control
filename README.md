# Hargassner Control for Home Assistant — pellet boiler, heating curve and buffer tank

[Français](#français) · [English](#english)

Community Hargassner pellet boiler integration for Home Assistant with cloud sensor readings, buffer tank monitoring, heating curve adjustment, operating modes and installer parameters via Hargassner Connect.

Suivez et pilotez votre chaudière à granulés Hargassner depuis Home Assistant via Hargassner Connect : températures, ballon tampon, pente de chauffe, modes de chauffage et paramètres installateur.

[![Open the integration in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=rs77760&repository=ha-hargassner-control&category=integration)

## Français

Version dérivée de [knirzinger/hargassner-ha](https://github.com/knirzinger/hargassner-ha), destinée à Home Assistant et au portail Hargassner Connect. Intégration communautaire indépendante du constructeur.

## Installation

Version testée avec Home Assistant 2026.12.2. Copier `custom_components/hargassner_control` dans `config/custom_components`, redémarrer et ajouter **Hargassner Control** avec un compte Hargassner Connect. Pour une installation existante, conserver le domaine et l'identifiant de configuration afin de conserver les entités.

## Fonctions supplémentaires

- Mesures de chaudière, de ballon tampon et de circuit de chauffage selon les informations exposées par le portail.
- Fréquence de synchronisation réglable de 30 à 900 secondes, actualisation manuelle et diagnostic des communications.
- Réglages utilisateur, installation et installateur selon les données et permissions du portail.
- Pente de chauffe, mode de chauffage, limites et consignes.
- Validation des paramètres, confirmation de modification et contrôle de concurrence par ETag.

L'accès en écriture reste soumis aux autorisations et limites du portail Hargassner. Les réglages installateur peuvent avoir des conséquences sur le fonctionnement de la chaudière. Utiliser uniquement des valeurs adaptées à son installation.

## Cartes facultatives

Copier les fichiers de `lovelace/` dans `config/www/hargassner/`, puis enregistrer chacun comme ressource JavaScript de type module à partir de `/local/hargassner/`.

```yaml
type: custom:hargassner-portal-settings-v2
```

Pour la carte de réglage rapide, remplacer les deux valeurs génériques par les identifiants de son propre équipement :

```yaml
type: custom:hargassner-quick-controls
mode_entity: select.mon_chauffage_heating_mode
parameter_device: "IDENTIFIANT_APPAREIL"
```

Le service `hargassner_control.portal_parameter` accepte l'action `list` pour retrouver les identifiants d'appareil et de paramètre.

Le code d'origine est attribué à Ronald Knirzinger et à ses contributeurs. Se référer au dépôt amont pour son historique et sa documentation.

### Ajout depuis le Marketplace

Le lien ci-dessus ouvre la fiche du dépôt dans Home Assistant 2026.11 ou plus récent. Si le projet n’est pas encore présent, ajoutez-le en tant que dépôt personnalisé. La procédure d'installation manuelle reste disponible ci-dessus. Voir la [documentation Marketplace](https://www.home-assistant.io/integrations/marketplace/).

## English

### Features

- Boiler, heating circuit and buffer tank sensor data when exposed by Hargassner Connect.
- Adjustable cloud polling interval from 30 to 900 seconds, manual refresh and connection diagnostics.
- User, installation and installer settings according to portal data and permissions.
- Heating curve slope, heating mode, limits and setpoint controls.
- Parameter validation, confirmation and ETag-based concurrency checks.

### Installation

Tested with Home Assistant 2026.12.2.

1. Copy `custom_components/hargassner_control` into `config/custom_components/`.
2. Restart Home Assistant.
3. Open Settings → Devices & services → Add integration, select Hargassner Control and sign in with your Hargassner Connect account.
4. Existing users should retain the integration domain and config entry to preserve entity identities; replace the original integration's files carefully and avoid reinstalling the upstream release over the customized version.

### Optional dashboard cards

Copy the JavaScript files under `lovelace/` to `config/www/hargassner/` and register each as a JavaScript module under `/local/hargassner/`. Use the settings card and quick-controls YAML examples above. The `list` action of `hargassner_control.portal_parameter` provides device and parameter identifiers.

The integration uses Hargassner Connect's cloud service. Available controls depend on model, firmware and account permissions. Installer settings affect boiler operation; use appropriate values for your installation. This independent community fork is based on [knirzinger/hargassner-ha](https://github.com/knirzinger/hargassner-ha), with credit to Ronald Knirzinger and contributors.

### Support

For a bug report, include the boiler model, firmware, Home Assistant version, and relevant redacted errors. Keep account credentials, device IDs and personal installation data private.

### Marketplace installation

The badge above opens this repository in Home Assistant 2026.11 or later. Add it as a custom repository if needed; manual installation remains available. See the [Marketplace documentation](https://www.home-assistant.io/integrations/marketplace/).

---

Les logos et marques appartiennent à leurs titulaires respectifs et servent à identifier les produits compatibles. / Logos and trademarks belong to their respective owners and identify compatible products.
