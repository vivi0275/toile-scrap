# Sources — Évaluation de conformité

> Ce fichier doit être revu à chaque ajout de source et signé par le référent (légal ou fondateur).
> Dernière mise à jour : 2026-05-11

---

## OpenStreetMap / Overpass API

| Champ | Valeur |
|---|---|
| **Licence** | ODbL 1.0 (Open Database Licence) |
| **Lien TOS** | https://www.openstreetmap.org/copyright (consulté le 2026-05-11) |
| **Scraping automatisé autorisé** | Oui — API publique conçue pour ça |
| **Redistribution des données** | Oui, sous réserve de mention ODbL et attribution OSM |
| **Démarchage commercial** | Non réglementé par la licence ; relève du droit commun RGPD |
| **Statut** | ✅ Activée |

**Notes** : Self-hosting de l'instance Overpass recommandé en production pour ne pas surcharger les serveurs publics. Respecter les [politiques d'utilisation Overpass](https://wiki.openstreetmap.org/wiki/Overpass_API#Public_Overpass_API_instances).

---

## API SIRENE (INSEE)

| Champ | Valeur |
|---|---|
| **Licence** | Licence Ouverte Etalab v2 |
| **Lien TOS** | https://api.insee.fr/catalogue/ (consulté le 2026-05-11) |
| **Scraping automatisé autorisé** | Oui — API officielle avec clé gratuite |
| **Redistribution des données** | Oui, sous licence Etalab |
| **Données personnelles incluses** | Oui pour les EI (entrepreneurs individuels) : nom, prénom apparaissent dans la dénomination |
| **Base légale RGPD** | Intérêt légitime (art. 6.1.f) — base documentée dans `docs/rgpd_notes.md` |
| **Statut** | ✅ Activée (clé API requise dans `.env`) |

**Notes** : Ne fournit pas de téléphone ni de site web. Utilisée principalement pour l'enrichissement SIREN/NAF et la normalisation de raison sociale.

---

## Google Places API

| Champ | Valeur |
|---|---|
| **Licence** | Google Maps Platform Terms of Service |
| **Lien TOS** | https://cloud.google.com/maps-platform/terms (consulté le 2026-05-11) |
| **Scraping automatisé autorisé** | Via API officielle uniquement — pas de scraping HTML |
| **Redistribution des données** | ❌ Interdit sans accord explicite Google |
| **Stockage durable** | ❌ Interdit — données Places ne peuvent pas être mises en cache > 30j |
| **Démarchage commercial** | Non réglementé par Google TOS mais soumis RGPD |
| **Coût** | ~17 € / 1 000 requêtes Place Details |
| **Statut** | 🔴 Désactivée (`GOOGLE_PLACES_ENABLED=false`) — décision business requise |

**Points bloquants avant activation** :
1. Décision explicite du fondateur sur le budget (~340 €/jour pour 20 000 requêtes).
2. Vérification légale : les données stockées en base respectent-elles la durée de cache Google ?
3. Ajouter clause dans la politique de confidentialité mentionnant Google Places.

---

## Pages Jaunes / Annuaires tiers

| Champ | Valeur |
|---|---|
| **Licence** | Propriétaire |
| **Scraping automatisé autorisé** | ❌ TOS interdisent explicitement le scraping automatisé |
| **Statut** | 🔴 Non activée — partenariat data ou revendeur officiel requis |

**Ne jamais scraper Pages Jaunes, Yelp, ou annuaires similaires sans accord écrit.** Risque juridique direct (atteinte aux bases de données, art. L341-1 CPI) et bannissement IP.

---

## Facebook Graph API / Instagram

| Champ | Valeur |
|---|---|
| **Usage** | Enrichissement (vérification présence sociale), pas discovery initiale |
| **Accès** | API Graph officielle — validation Meta requise |
| **Scraping direct** | ❌ Interdit |
| **Statut** | 🔴 Non activée — validation Meta en attente |

---

## Données ouvertes locales (mairies, CCI)

| Champ | Valeur |
|---|---|
| **Licence** | Variable selon la collectivité — généralement Licence Ouverte Etalab |
| **Statut** | 🟡 À évaluer au cas par cas avant chaque activation |

Exemples de sources à explorer : data.toulouse-metropole.fr, data.grandlyon.com, opendata.bordeaux-metropole.fr.

---

*Référent compliance : [À désigner — fondateur ou DPO]*
*Prochaine revue : 2026-08-11*
