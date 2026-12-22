# Guide Cloudflare Pages — Mboapay (anti-blocage)

Guide pas à pas, en français simple, pour Mahmoud.
Objectif : avoir le site Mboapay sur **plusieurs hébergeurs en même temps**,
pour que si un réseau mobile ou un hébergeur bloque, les clients arrivent
quand même. Aujourd'hui le site vit sur Vercel : https://mboapay.vercel.app/
On ajoute Cloudflare Pages en plus. On ne supprime rien.

> Règles de ce guide : aucun compte n'est créé pour toi, aucun domaine
> n'est acheté ni inventé. Là où tu vois `<VOTRE_DOMAINE>`, c'est le domaine
> que **tu** choisiras et achèteras le jour venu. Les identifiants actuels
> (pixel Meta, vérifications Google/Facebook, WhatsApp, groupe) ne changent
> pas. Aucun taux n'est affiché sur le site public, comme aujourd'hui.

## 0. Ce qui a été préparé dans le dépôt

| Fichier | À quoi il sert |
|---|---|
| `_headers` | Sécurité (HSTS, nosniff, anti-iframe…) + cache : HTML 5 min avec `stale-while-revalidate` 24 h, images/SVG 7 jours `immutable`. Lu par Cloudflare Pages, ignoré par Vercel et GitHub Pages. |
| `_redirects` | Normalise les variantes d'URL (slash final, `/index`, `/home`) en un seul saut, **sans boucle**. Voir l'avertissement URLs `.html` ci-dessous. |
| `404.html` | Page « introuvable » bilingue FR/EN, charte Mboapay, bouton WhatsApp direct, pixel présent, zéro police externe. `noindex` : elle ne doit pas être dans le sitemap. |
| `.cfignore` / `.assetsignore` | Exclure les sources internes (`apercu-*.html`, `scene-*.html`, `app-mobile/`, `.github/`, `*.md`). **Jamais** `logo-mboapay.png` : aucune règle `*.png`/`*.jpg`/`*.svg`. Attention : Pages en connexion Git peut ignorer `.cfignore` ; vérifier la liste des fichiers déployés après le 1er déploiement. `.assetsignore` couvre le cas Workers. |
| Ce guide | La procédure complète. |

### ⚠️ Avertissement important : les URLs `.html`

Aujourd'hui les URLs indexées et le sitemap sont en `.html`
(ex. `https://mboapay.vercel.app/nigeria.html`), et les balises canonical /
hreflang / og:url / JSON-LD disent aussi `.html`.

Cloudflare Pages, lui, redirige **automatiquement** `/nigeria.html` vers
`/nigeria` (redirection 308, permanente). Il n'y a pas de réglage Pages pour
éteindre ce comportement.

Donc, à retenir :

1. **Ne jamais** ajouter dans `_redirects` une règle `/nigeria /nigeria.html 301` :
   Pages renverrait `/nigeria.html` vers `/nigeria`, et le navigateur tournerait
   en boucle (`ERR_TOO_MANY_REDIRECTS`). Le `_redirects` livré évite ce piège.
2. Les URLs `.html` ne sont pas cassées : elles répondent et arrivent sur la
   bonne page, en un saut. Google traite le 308 comme un 301.
3. Mais tant que canonical/sitemap disent `.html` alors que Pages sert
   `/nigeria`, les signaux SEO se contredisent. Il faudra choisir, **le jour
   de la bascule domaine** (section 6, préparée mais **non activée**) :
   - **Option A (recommandée)** : passer en URLs propres sans `.html`
     partout (canonical, hreflang, og, JSON-LD, sitemap, liens internes,
     audit) en même temps que le domaine. C'est le comportement naturel
     de Pages.
   - **Option B** : garder `.html` avec une fonction Pages
     (`functions/_middleware.js`) qui sert le fichier sans redirection.
     Plus fragile : les fonctions ont un quota journalier en gratuit et
     les en-têtes `_headers` ne s'appliquent pas à leurs réponses.
     À ne faire que si tu tiens absolument aux URLs `.html`.
4. Avant toute bascule, tester sur l'adresse `*.pages.dev` (section 2,
   étape « vérifier ») : c'est gratuit et ça ne touche pas au site actuel.

## 1. Connecter GitHub → Cloudflare Pages (aucun build)

Le site est du HTML statique à la racine du dépôt. Il n'y a **rien à
construire** : pas de commande de build, répertoire de sortie = racine.

1. Va sur https://dash.cloudflare.com et connecte-toi (ou crée ton compte
   toi-même si tu n'en as pas — personne ne le fera à ta place).
2. Menu **Workers & Pages** → **Create** → onglet **Pages** →
   **Connect to Git**.
3. Autorise Cloudflare sur GitHub, en limitant l'accès au seul dépôt
   `amamoudou96-lab/groupe-whatsapp-import` si GitHub te propose le choix.
4. Sélectionne le dépôt `groupe-whatsapp-import`.
5. Réglages de build, exactement :
   - **Production branch** : `main`
   - **Framework preset** : `None`
   - **Build command** : **laisser vide** (aucun build)
   - **Build output directory** : `.` (un point = la racine du dépôt)
   - **Root directory** (dans les réglages avancés, si proposé) : laisser vide / `.`
6. **Save and Deploy**. Au bout d'une minute environ, Cloudflare donne une
   adresse du type `https://<nom-du-projet>.pages.dev`.
7. Note cette adresse : c'est ton **miroir de secours** immédiat, même sans
   domaine. Tu peux la tester et la partager en cas de blocage Vercel.

À partir de là, chaque fusion sur `main` redéploie Pages automatiquement,
comme Vercel. Les branches donnent des adresses de prévisualisation.

### Vérifier le déploiement `*.pages.dev`

Depuis un téléphone et un ordinateur, ouvrir et cocher :

- [ ] `https://<nom-du-projet>.pages.dev/` s'affiche, logo visible.
- [ ] Une page pays, ex. `/nigeria` et `/nigeria.html` : les deux arrivent
      sur la page Nigeria (la 2e redirige, c'est normal, voir §0).
- [ ] `/nigeria/` (slash final) arrive aussi, sans boucle.
- [ ] Une adresse inventée, ex. `/page-qui-nexiste-pas` : la page 404
      Mboapay s'affiche, bouton WhatsApp cliquable.
- [ ] Le bouton WhatsApp ouvre bien `wa.me/2347074092831`.
- [ ] Dans le déploiement (onglet du projet), la liste des fichiers ne
      contient pas de sources internes (`apercu-*`, `scene-*`). Si le guide
      `.md` ou `.github/` y sont, ce n'est pas grave (aucun secret dedans),
      mais le noter : `.cfignore` n'a alors pas été honoré par Pages.
- [ ] En-têtes : `curl -I https://<nom-du-projet>.pages.dev/` doit montrer
      `strict-transport-security`, `x-content-type-options: nosniff`,
      `x-frame-options: DENY` et le `cache-control` HTML.

Tant que ces cases ne sont pas cochées, ne pas brancher de domaine.

## 2. GitHub Pages en secours supplémentaire

GitHub Pages peut servir le même dépôt, gratuitement, comme 3e miroir.
Limites à connaître : `_headers` et `_redirects` y sont **ignorés**
(pas d'en-têtes de sécurité ni de cache personnalisé), et les fichiers
commençant par `_` ne sont pas servis comme pages. La `404.html`, elle,
fonctionne.

1. Sur GitHub, dépôt `groupe-whatsapp-import` → **Settings** → **Pages**.
2. **Source** : `Deploy from a branch`, branche `main`, dossier `/ (root)`.
3. **Save**. L'adresse sera du type
   `https://amamoudou96-lab.github.io/groupe-whatsapp-import/`.
4. Tester comme au §1. Attention : les liens absolus commençant par `/`
   (logo, favicon de la 404) pointent à la racine du domaine GitHub,
   pas dans le sous-dossier du projet : sur ce miroir, le logo de la 404
   peut manquer. C'est un secours, pas l'adresse principale.
5. Ne pas mettre cette adresse en canonical ni dans le sitemap : le
   canonical reste l'adresse principale du moment.

## 3. Le jour où tu achètes un domaine : le brancher

Remplacer `<VOTRE_DOMAINE>` par ton domaine réel, le jour venu seulement.

### 3.1 Ajouter le domaine à Cloudflare (zone DNS)

1. Dans Cloudflare : **Add a site** → saisir `<VOTRE_DOMAINE>` → plan gratuit.
2. Cloudflare donne 2 serveurs de noms (nameservers). Les recopier chez le
   vendeur du domaine, à la place des anciens. Propagation : de quelques
   minutes à 24 h.
3. Attendre le statut **Active** de la zone avant de continuer.

### 3.2 Pointer le domaine vers Pages (proxy orange)

Deux façons, la première est la plus simple :

- **Façon simple (recommandée)** : projet Pages → **Custom domains** →
  **Set up a custom domain** → saisir `<VOTRE_DOMAINE>`, puis refaire pour
  `www.<VOTRE_DOMAINE>`. Cloudflare crée les enregistrements DNS tout seul
  et le certificat HTTPS automatiquement.
- **Façon manuelle** : dans **DNS → Records** de la zone :
  - `CNAME` `@` → `<nom-du-projet>.pages.dev`, **Proxy status : Proxied
    (nuage orange)**. (Cloudflare gère l'apex en CNAME aplati / ALIAS :
    c'est normal, pas besoin d'une IP.)
  - `CNAME` `www` → `<nom-du-projet>.pages.dev`, **Proxied (orange)** aussi.
  - Le nuage **orange** = le trafic passe par Cloudflare (cache, HTTPS,
    protection). Le nuage gris = DNS seulement, sans ces avantages :
    pour ce site, on veut **orange**.

Ensuite, décider la forme principale : avec ou sans `www`. Recommandation :
**sans www** (`https://<VOTRE_DOMAINE>/`), et rediriger `www` vers elle
(règle de redirection Cloudflare : **Rules → Redirect Rules**,
`www.<VOTRE_DOMAINE>/*` → `https://<VOTRE_DOMAINE>/$1`, 301).
Ne pas faire l'inverse en même temps : une seule forme principale.

### 3.3 Réglages SSL/TLS et performance (zone du domaine)

Dans la zone `<VOTRE_DOMAINE>` sur Cloudflare :

- **SSL/TLS → Overview** : mode **Full (strict)**.
  (Pages fournit un certificat valide côté origine, donc Full strict est
  le bon mode. Ne pas utiliser « Flexible » : il crée des boucles HTTPS
  et laisse le dernier tronçon en clair.)
- **SSL/TLS → Edge Certificates** :
  - **Always Use HTTPS** : **ON** (redirige http → https).
  - **Automatic HTTPS Rewrites** : **ON** (corrige les liens http restants
    dans les pages).
  - **Minimum TLS Version** : TLS 1.2 (bon compromis vieux téléphones /
    sécurité).
  - HSTS : les en-têtes du site envoient déjà HSTS avec `preload`
    (voir `_headers`). N'activer le HSTS de la zone et surtout ne
    soumettre le domaine à la liste preload des navigateurs
    (hstspreload.org) **que** quand le domaine est définitif et que
    tous les sous-domaines sont en HTTPS : en sortir prend des mois.
- **Speed → Optimization** (ou **Network** selon l'interface) :
  - **HTTP/2** : activé (par défaut).
  - **HTTP/3 (QUIC)** : **ON** — aide sur les réseaux mobiles instables,
    car il reprend mieux après une coupure.
  - **Brotli** : **ON** — compression plus légère que gzip, pages plus
    rapides en 3G.
  - **Early Hints** : peut rester ON si proposé.
- **Caching → Configuration** : ne pas créer de règle « cache everything »
  sur le HTML sans réfléchir : le `_headers` du site gère déjà le cache
  (HTML 5 min + stale-while-revalidate). Un cache agressif devant Pages
  peut aussi gêner ses redirections. Laisser les réglages par défaut,
  sauf besoin précis et testé.

## 4. Vérifications Meta et Google sur la nouvelle adresse

Les identifiants ne changent pas ; on **ajoute** la nouvelle adresse à côté
de l'ancienne, on ne remplace rien avant la bascule complète.

### 4.1 Meta Business Suite / Pixel

1. Le pixel du site reste **1828137934892724** : il est dans les pages,
   y compris la 404. Rien à recoller.
2. Dans **Meta Business Suite → Paramètres → Sécurité de la marque →
   Domaines** : ajouter `<VOTRE_DOMAINE>` et le vérifier. Deux méthodes :
   balise meta `facebook-domain-verification` dans la page d'accueil
   (celle du site actuel doit rester tant que l'ancienne adresse vit ;
   en ajouter une 2e pour le nouveau domaine si Meta en donne une
   différente) ou enregistrement DNS TXT dans la zone Cloudflare.
   La méthode DNS TXT est propre : elle ne touche pas au code.
3. Dans **Gestionnaire d'événements**, vérifier que les événements
   `PageView` et `Lead` arrivent depuis la nouvelle adresse
   (onglet « Tester les événements » avec l'URL `*.pages.dev` d'abord,
   puis le domaine). Un clic WhatsApp = un `Lead`, comme aujourd'hui.
4. Si des publicités pointent vers l'ancienne adresse, ne changer les
   URLs des annonces qu'après la bascule vérifiée (§6), une campagne à
   la fois, en gardant l'ancienne adresse fonctionnelle (301, §7).

### 4.2 Google Search Console

1. Ajouter une **propriété Domaine** pour `<VOTRE_DOMAINE>` : vérification
   par enregistrement DNS TXT dans Cloudflare (recommandé, couvre www
   et tous les sous-domaines).
2. Garder aussi l'ancienne propriété `mboapay.vercel.app` : elle servira
   à surveiller la migration et à déclarer le changement d'adresse.
3. Après la bascule (§6) seulement : soumettre le nouveau `sitemap.xml`
   dans la nouvelle propriété, et utiliser **Paramètres → Changement
   d'adresse** dans l'ancienne propriété si Google le propose pour ce
   type de propriété. Surveiller **Pages → Indexation** pendant 2–4
   semaines : les anciennes URLs doivent passer en « Page avec
   redirection », les nouvelles en « Indexée ».
4. La balise `google-site-verification` actuelle reste dans les pages
   tant que l'ancienne propriété est utile. Ne pas la retirer dans la
   même PR que la bascule.


## 5. Avant la bascule : liste de contrôle

- [ ] Miroir `*.pages.dev` vérifié (§1), 404 et WhatsApp OK.
- [ ] Domaine acheté par toi, zone Cloudflare **Active**, proxy orange.
- [ ] SSL **Full (strict)**, Always HTTPS ON, HTTPS Rewrites ON,
      HTTP/2 + HTTP/3 ON, Brotli ON.
- [ ] Domaine vérifié dans Meta Business Suite et Search Console (§4).
- [ ] Décision URLs prise : option A (propres, sans `.html`) ou B (§0).
- [ ] Sauvegarde : le dépôt GitHub est la source ; noter le commit de
      `main` avant bascule pour pouvoir revenir en arrière.
- [ ] Choisir un moment calme (pas en pleine campagne publicitaire).

## 6. Migration de domaine — préparée, NON activée

Cette section décrit le travail à faire **le jour de la bascule**, dans une
PR séparée, relue avant fusion. Rien de tout cela n'est fait dans la PR
qui ajoute ce guide : aujourd'hui, l'adresse principale reste
`https://mboapay.vercel.app/` et tous les signaux pointent là.

Le jour venu, dans une seule PR « migration domaine », remplacer partout
`https://mboapay.vercel.app/` par `https://<VOTRE_DOMAINE>/` — et, si
l'option A (§0) est choisie, retirer aussi le `.html` des URLs de pages
(la racine reste `/`, `en.html` devient `/en`, etc.) :

1. **Canonical** de chaque page (`<link rel="canonical">`).
2. **hreflang** `fr` / `en` / `x-default` de chaque page (réciprocité
   FR ↔ EN à revérifier page par page).
3. **Open Graph / Twitter** : `og:url`, `og:image`, `twitter:image`
   (l'image reste `logo-mboapay-og.png` ou équivalent, sur le nouveau
   domaine).
4. **JSON-LD** : champ `url` (et `logo`/`image` s'ils portent l'ancien
   domaine) dans chaque bloc structuré.
5. **sitemap.xml** : toutes les `<loc>` et les alternates hreflang.
   La `404.html` n'y entre **jamais**.
6. **robots.txt** : ligne `Sitemap: https://<VOTRE_DOMAINE>/sitemap.xml`.
   Garder les `Disallow: /apercu-` et `/scene-` actuels.
7. **Liens internes** entre pages (menus, pied de page, boutons pays) :
   passer à la forme choisie (option A : sans `.html`).
8. **Audit** : `.github/scripts/audit_site.py`, constante `BASE_URL`
   → `https://<VOTRE_DOMAINE>/`, et adapter l'URL attendue par page si
   l'option A est choisie (sans `.html`). L'audit doit repasser au vert
   avant fusion : 26 pages, 0 erreur.
9. **Ne pas toucher** : pixel `1828137934892724`, balises de vérification
   Google/Facebook existantes, numéro WhatsApp, lien du groupe, textes
   métier, aucun taux public.
10. Après fusion et déploiement : retester §1 sur le domaine, soumettre
    le sitemap (§4.2), vérifier `PageView`/`Lead` (§4.1), puis seulement
    mettre à jour les URLs des publicités et des profils (Facebook,
    WhatsApp, etc.).

Ordre important : d'abord le domaine répond en HTTPS sur Pages, ensuite
la PR de migration, ensuite les redirections de l'ancien (§7). Jamais
l'inverse, sinon les canonicals pointent vers une adresse morte.

## 7. Plan de redirection 301 : Vercel → domaine

But : tout lien ancien `mboapay.vercel.app/...` doit arriver sur la même
page du nouveau domaine, en **un seul saut 301**, pour garder le
référencement et les liens partagés (WhatsApp, Facebook…).

1. Garder le projet Vercel **en vie** après la bascule : c'est lui qui
   portera les redirections. Ne pas le supprimer.
2. Dans le dépôt, le jour venu, ajouter un `vercel.json` (il n'existe pas
   aujourd'hui ; ne pas le créer avant, il changerait le comportement
   actuel) avec des redirections permanentes, par exemple si l'option A
   est choisie :

   ```json
   {
     "redirects": [
       { "source": "/", "destination": "https://<VOTRE_DOMAINE>/", "permanent": true },
       { "source": "/:page.html", "destination": "https://<VOTRE_DOMAINE>/:page", "permanent": true },
       { "source": "/:page", "destination": "https://<VOTRE_DOMAINE>/:page", "permanent": true }
     ]
   }
   ```

   Si l'option B (garder `.html`) est choisie, destinations en
   `https://<VOTRE_DOMAINE>/:page.html` à la place. Tester chaque forme
   avant fusion : accueil, une page FR, une page EN, une image
   (`/logo-mboapay.png` doit aussi rediriger ou rester servie — décider
   et vérifier, les anciennes aperçus Facebook peuvent la demander).
3. Attention aux boucles : la destination ne doit jamais revenir vers
   `mboapay.vercel.app`. Vérifier avec
   `curl -sI https://mboapay.vercel.app/nigeria.html` : un seul
   `301` vers le domaine, puis `200`.
4. Garder ces redirections **au moins 12 mois** (idéalement toujours :
   le projet Vercel gratuit ne coûte rien à laisser en place).
5. Même logique pour le miroir `*.pages.dev` et GitHub Pages : ils
   restent des secours, mais leurs URLs ne doivent pas être partagées
   comme adresse principale après la bascule. Si Cloudflare le propose
   (règle de redirection sur la zone), rediriger `www` et le
   `*.pages.dev` vers le domaine — seulement si ça ne casse pas le
   secours en cas de panne DNS du domaine : en cas de doute, laisser
   le `*.pages.dev` répondre, il sert justement de plan B.

## 8. Diagnostic : « le site ne s'ouvre pas » sur mobile

À faire dans l'ordre, noter les résultats (heure, opérateur, ville,
capture d'écran) avant de conclure. Ne pas accuser le téléphone sans
avoir vérifié, et ne pas accuser le site sans avoir testé ailleurs.

### 8.1 Questions simples d'abord

1. Quelle adresse exacte ? (`mboapay.vercel.app`, `*.pages.dev`, domaine)
2. Quel opérateur et quel pays ? Airtel, MTN, Glo, Orange… et 3G/4G/Wi-Fi ?
3. Quel message exact à l'écran ? (timeout, « connexion impossible »,
   page blanche, erreur de certificat, 404…)
4. D'autres sites s'ouvrent-ils sur ce même téléphone/réseau ?
   WhatsApp fonctionne-t-il ?
5. Le même lien s'ouvre-t-il sur un autre opérateur ou en Wi-Fi ?
   → Si oui seulement sur un opérateur : probable blocage/filtrage ou
   souci DNS de cet opérateur, pas du site. Donner au client l'adresse
   miroir (`*.pages.dev` ou domaine) en attendant.

### 8.2 Tests techniques (depuis un ordinateur)

```bash
# 1. DNS : le nom se résout-il ? (comparer 2 resolveurs)
nslookup mboapay.vercel.app
nslookup mboapay.vercel.app 1.1.1.1
nslookup mboapay.vercel.app 8.8.8.8
# Sur le domaine Cloudflare, vérifier aussi que le proxy orange répond :
nslookup <VOTRE_DOMAINE> 1.1.1.1

# 2. HTTPS + en-tetes + temps de reponse, sans suivre les redirections
curl -sI --max-time 15 https://mboapay.vercel.app/
curl -sI --max-time 15 https://<nom-du-projet>.pages.dev/

# 3. Suivre la chaine complete (compter les sauts, detecter les boucles)
curl -sSL -o /dev/null --max-time 30 \
  -w "%{http_code} redirections=%{num_redirects} temps=%{time_total}s\n" \
  https://mboapay.vercel.app/nigeria.html

# 4. Detail TLS (certificat, protocole) si erreur de certificat signalee
curl -vI --max-time 15 https://<VOTRE_DOMAINE>/ 2>&1 | head -n 40

# 5. Apercu Facebook/WhatsApp : le robot Meta voit-il la page ?
curl -sI --max-time 15 -A "facebookexternalhit/1.1" https://mboapay.vercel.app/
# Attendu : 200 (ou 301 vers le domaine apres bascule), pas de 403.
# Si l'apercu du lien est casse alors que la page s'ouvre :
# tester dans Meta Sharing Debugger et forcer un nouveau scrape.
```

Lecture des résultats :

- **DNS échoue sur un opérateur, marche sur 1.1.1.1/8.8.8.8** → souci
  DNS/filtrage opérateur. Contournement client : autre réseau, ou
  adresse miroir. Noter opérateur + heure pour le suivi.
- **Timeout partout, tous opérateurs** → hébergeur ou déploiement en
  cause : vérifier le statut Vercel/Cloudflare et le dernier déploiement
  du dépôt, puis redéployer ou basculer le partage vers le miroir qui répond.
- **Timeout sur un seul opérateur (Airtel/MTN/Glo/Orange), OK ailleurs**
  → probable filtrage de l'adresse IP/du domaine par cet opérateur ou
  congestion. Le miroir sur un autre hébergeur (Pages vs Vercel) est la
  réponse immédiate ; c'est exactement pour ça qu'on en a plusieurs.
- **Erreur de certificat** → vérifier le mode SSL Cloudflare (Full strict,
  §3.3), la date/heure du téléphone, et que le domaine est bien en proxy
  orange. Ne jamais dire au client d'« accepter quand même » le certificat.
- **403 pour `facebookexternalhit` mais 200 pour un navigateur** → une
  règle de protection bloque le robot Meta : vérifier les règles
  Cloudflare (Bot Fight / WAF) de la zone et autoriser ce user-agent
  sur les pages publiques, sinon les aperçus de liens cassent.
- **Boucle de redirections** → revenir au §0 : ne pas lutter contre les
  URLs propres de Pages, vérifier `_redirects` et le plan 301 (§7).
- **Page blanche, HTML reçu** → regarder la console du navigateur et le
  dernier commit déployé ; tester l'adresse miroir pour comparer.

Dans tous les cas : donner au client, tout de suite, le lien WhatsApp
direct `https://wa.me/2347074092831` — l'échange ne doit jamais attendre
que le site revienne.

## 9. Surveillance (monitoring uptime) — proposition, rien d'activé

Choisir **un** service, gratuit pour commencer, qui teste les adresses
toutes les 1 à 5 minutes et alerte par e-mail/Telegram/WhatsApp :

| Option | Pour | Contre |
|---|---|---|
| **Better Stack** (uptime) | Interface claire, pages de statut, alertes rapides | Gratuit limité en nombre de moniteurs |
| **UptimeRobot** | Très simple, gratuit généreux, connu | Intervalle gratuit plus lent (5 min) |
| **Cloudflare Health Checks** | Intégré à la zone, teste depuis le réseau Cloudflare | Demande la zone/domaine actif, réglages plus techniques |

Moniteurs à créer (le jour du choix) :

1. `https://mboapay.vercel.app/` — mot-clé attendu dans la page : `Mboapay`
2. `https://<nom-du-projet>.pages.dev/` — même mot-clé
3. `https://<VOTRE_DOMAINE>/` — après bascule seulement
4. Une page pays, ex. `/nigeria.html` (ou `/nigeria` après option A)

Réglages conseillés : alerte après **2 échecs de suite** (éviter les
fausses alertes d'une coupure d'une minute), notification à Mahmoud
uniquement au début, et noter chaque alerte réelle avec opérateur/heure
pour repérer un blocage récurrent (§8). Aucun de ces comptes n'est créé
par ce guide : c'est à toi de choisir et de t'inscrire.

## 10. Résumé en une page

1. Connecter le dépôt à Cloudflare Pages : branche `main`, aucun build,
   sortie `.` → adresse `*.pages.dev` = miroir immédiat.
2. Optionnel : GitHub Pages en 3e miroir (sans `_headers`/`_redirects`).
3. Ne jamais ajouter de règle `/page → /page.html` sur Pages : boucle.
4. Le jour du domaine : zone Cloudflare, proxy orange, Full (strict),
   Always HTTPS, HTTPS Rewrites, HTTP/2+3, Brotli.
5. Vérifier le domaine dans Meta Business Suite et Search Console,
   sans changer pixel ni vérifications existantes.
6. Bascule en une PR : canonical/hreflang/og/JSON-LD/sitemap/robots/
   liens internes/audit `BASE_URL`, audit vert, puis 301 Vercel → domaine
   gardés au moins 12 mois.
7. En cas de blocage mobile : diagnostic §8, miroir en attendant,
   WhatsApp direct toujours donné au client.
8. Monitoring : choisir Better Stack, UptimeRobot ou Cloudflare Health
   Checks, alertes après 2 échecs.
