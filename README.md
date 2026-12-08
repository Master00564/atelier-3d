# atelier-3d

Scènes 3D écrites en Python pour Blender 5.3.1, rendues avec Cycles par GitHub Actions (jusqu'à 20 machines en parallèle),
puis assemblées pour des sites web : jeux d'images WebP, vidéo plein écran (ordinateur et téléphone), boucles courtes.

- `jobs/<nom>.json` : un travail de rendu ; l'envoyer lance `.github/workflows/rendu.yml`.
- `scenes/<nom>.py` : la scène, construite entièrement par script avec `lib/b3d.py`.
- `outils/` : découpage en lots, rendu d'un lot, assemblage (WebP, MP4, images d'attente, planche, `manifest.json`).
- Branche `rendus` : un dossier par travail.

Textures, ciels et meubles : [Poly Haven](https://polyhaven.com), licence CC0, téléchargés au moment du rendu.
