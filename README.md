# Hargassner Control — version personnalisée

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
