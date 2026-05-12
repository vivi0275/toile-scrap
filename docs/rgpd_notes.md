# Notes RGPD — Agent Détection

> Document interne. À tenir à jour par le DPO ou le référent légal.

---

## Base légale du traitement

**Article 6.1.f RGPD — Intérêt légitime**

Finalité : identifier des entreprises locales sans site web afin de leur proposer une mise en relation avec des développeurs freelances, dans le but de les aider à développer leur présence en ligne.

**Mise en balance** :
- *Intérêt légitime du responsable de traitement* : prospection commerciale B2B, développement d'activité.
- *Intérêts des personnes concernées* : les données collectées sont publiques (annuaires professionnels, registres officiels). Les entrepreneurs en EI ont un intérêt à être contactés pour améliorer leur visibilité.
- *Garanties* : mécanisme d'opposition immédiat, délai de conservation limité, démarchage uniquement sur emails génériques.

**Catégories de personnes concernées** :
- Dirigeants de sociétés (données professionnelles)
- Entrepreneurs individuels (données mixtes pro/perso)

---

## Durée de conservation

| Catégorie | Durée | Justification |
|---|---|---|
| Prospects non contactés | 24 mois | Délai raisonnable pour prospection B2B |
| Prospects contactés sans réponse | 3 ans | Prescription action commerciale |
| Opt-out | Indéfiniment | Prévention de la réinsertion |
| Audit log | 5 ans | Traçabilité et preuve de conformité |

---

## Obligations d'information (art. 13-14 RGPD)

Avant tout premier contact commercial, le prospect doit recevoir les informations suivantes :

> *"Vos coordonnées professionnelles ont été collectées via [source : OSM / SIRENE / annuaire public] dans le cadre d'une prospection commerciale. Vous pouvez vous opposer à ce traitement ou demander la suppression de vos données en répondant à cet email ou en contactant [email contact RGPD]. Base légale : intérêt légitime (art. 6.1.f RGPD)."*

---

## Droits des personnes

| Droit | Implémentation technique |
|---|---|
| Accès (art. 15) | Endpoint admin `/admin/prospects/{id}` |
| Rectification (art. 16) | Endpoint admin PATCH |
| Effacement (art. 17) | `compliance/opt_out.py::delete_prospect_on_request()` |
| Opposition (art. 21) | Table `opt_out` — vérifiée à chaque insertion |
| Portabilité (art. 20) | Export JSON via endpoint admin |

---

## Ce que l'outil NE fait PAS (garanties techniques)

- ❌ Ne collecte pas d'emails nominatifs (`jean.dupont@…`)
- ❌ Ne génère pas / ne devine pas d'emails (`{prenom}.{nom}@{domaine}`)
- ❌ Ne scrape pas les sites qui désactivent les bots via `robots.txt`
- ❌ Ne stocke pas les données Google Places au-delà de ce qu'autorisent les TOS
- ❌ Ne contacte pas un prospect présent dans `opt_out`

---

## Registre des traitements (extrait)

| Champ | Valeur |
|---|---|
| Nom du traitement | Prospection entreprises locales sans site web |
| Responsable de traitement | [Nom de la société] |
| DPO | [À désigner] |
| Finalité | Mise en relation commerciale B2B |
| Catégories de données | Dénomination, adresse, téléphone, statut site web |
| Destinataires | Équipe commerciale interne, développeurs partenaires (sur prospect accepté) |
| Transferts hors UE | Non |
| Hébergement | UE (Scaleway / OVH / Clever Cloud recommandé) |
| Mesures de sécurité | Chiffrement en transit (TLS), accès restreint à la base, logs d'accès |

---

*Dernière mise à jour : 2026-05-11*
