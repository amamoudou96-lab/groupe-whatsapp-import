# Générateur statique Python — étude et proposition (P3, 22 déc. 2026)

**Statut : étude seulement. Rien n'est implémenté, aucun fichier du site n'est
généré par un script à ce jour.** Ce document sert à décider, plus tard et
avec validation, si on remplace l'édition manuelle des 27 pages par un
générateur. Il ne casse rien et ne change ni les URLs, ni le contenu métier,
ni les identifiants (pixel, WhatsApp, groupe, vérifications).

## 1. Constat mesuré (22 déc. 2026)

- 27 pages publiées (26 indexables FR/EN + 404), ~1 013 Ko de HTML au total.
- ~502 Ko sont des blocs `<style>` dupliqués dans chaque page (choix assumé
  pour la connexion lente : zéro requête CSS externe, zéro police externe).
- Les 22 pages pays partagent désormais **un seul bloc CSS principal
  identique** (uniformisation P3 : `.badge-drapeau`, `.taux-ligne`,
  `.barre-action.masquee`). Avant P3 il y avait 3 variantes (FR, EN, Nigeria).
- Chaque modification transversale (pixel, pop-up, bouton flottant, titres)
  doit aujourd'hui être appliquée 26 ou 27 fois, avec risque d'oubli ou de
  divergence — c'est exactement ce qui avait produit les 3 variantes CSS et
  le lien « Voir tous les pays » blanc sur crème des pages EN (corrigé en P3).
- L'audit `.github/scripts/audit_site.py` détecte déjà les divergences
  (CSS pays unique, synchro og/twitter/JSON-LD, Lead unique, longueurs
  SEO), mais il corrige rien : il signale après coup.

## 2. Proposition : un générateur Python sans dépendance

Principe : les pages restent des fichiers HTML statiques à la racine,
servis tels quels par Vercel / Cloudflare Pages. Le générateur ne tourne
que chez nous (ou en CI), jamais chez le visiteur. Aucun framework, aucun
`pip install` : bibliothèque standard Python 3 seulement, comme l'audit.

### 2.1 Sources (nouveaux fichiers, hors site publié)

```text
generateur/
  donnees.py        # destinations, expéditeurs, moyens de réception, textes FR/EN
  gabarits/
    page_pays.html  # gabarit unique des 22 pages pays
    accueil.html    # index.html + en.html
    mentions.html   # mentions légales FR/EN (contenu figé, relu à la main)
    404.html
    sitemap.xml
  generer.py        # rend les 27 pages + sitemap.xml à la racine
```

- `donnees.py` contiendrait, par destination : slug, noms FR/EN, monnaie,
  moyens de réception, titre et description SEO (50-60 / 140-160, vérifiés
  à la génération), et les 5 pays expéditeurs CEMAC + 11 destinations
  (+ Mali « bientôt », sans page) à un seul endroit.
- Les identifiants (pixel `1828137934892724`, WhatsApp, lien du groupe,
  balises de vérification Google/Facebook) seraient des constantes uniques
  injectées partout : impossible d'en oublier un sur une page.
- Le CSS commun, le script Lead/pop-up et le bouton flottant vivraient en
  un exemplaire dans les gabarits, toujours **en ligne dans chaque page**
  (même poids, même comportement connexion lente qu'aujourd'hui).

### 2.2 Garde-fous

1. **Diff vide avant bascule** : première génération comparée page par page
   au site actuel ; on n'accepte la bascule que si le diff est vide ou
   limité à des changements listés et validés un par un.
2. **Audit inchangé en CI** : `audit_site.py` continue de tourner sur les
   fichiers générés ; le générateur échoue si un titre/description sort des
   longueurs ou si un identifiant manque.
3. **Fichiers générés versionnés** : les HTML restent dans le dépôt (le
   déploiement ne dépend pas du générateur). Un en-tête de commentaire
   « généré par generateur/generer.py — ne pas éditer à la main » en tête
   de chaque page éviterait les retouches perdues.
4. **Mentions légales et contenu métier** : repris tels quels dans les
   données, jamais réécrits par le générateur ; tout changement de texte
   reste une décision humaine relue dans le diff.

### 2.3 Bénéfices attendus

- Une modification transversale = 1 édition au lieu de 27.
- Ajout d'une destination = 1 entrée de données (titres, hreflang, sitemap,
  maillage « Autres destinations », `_headers`, `_redirects` à générer
  aussi dans un second temps).
- Divergences FR/EN/Nigeria structurellement impossibles.

### 2.4 Coûts et risques

- Travail initial : extraire les gabarits sans changer un pixel (le diff
  vide est le critère, il faudra itérer).
- Risque de « boîte noire » : si le générateur casse, il faut pouvoir
  revenir à l'édition manuelle — possible tant que les HTML générés sont
  versionnés et lisibles.
- Les pages accueil FR/EN sont les plus spécifiques (hero, accordéons) :
  les gabariser demande le plus de soin ; on peut commencer par les
  22 pages pays + sitemap, et laisser accueil/mentions/404 en manuel.

## 3. Plan de migration proposé (si validé, étape par étape)

1. Pages pays seulement : gabarit + données, génération, diff vide prouvé,
   audit vert, PR séparée.
2. Sitemap généré depuis les mêmes données (lastmod = date de génération).
3. Accueil FR/EN, puis mentions/404, chacun en PR séparée avec diff relu.
4. `_headers` / `_redirects` générés depuis la liste des slugs.
5. CI : régénérer et vérifier `git diff --exit-code` pour empêcher toute
   retouche manuelle d'un fichier généré.

## 4. Décision à prendre

- Option A : rester en édition manuelle + audit durci (état P3). Suffisant
  tant que les changements transversaux restent rares.
- Option B : générateur pages pays d'abord (étape 1 ci-dessus), le reste
  plus tard.
- Option C : générateur complet d'un coup — déconseillé, diff trop gros à
  relire.

Aucune option n'est appliquée sans le choix explicite de Mahmoud.
