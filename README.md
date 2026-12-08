# atelier-3d

Scènes 3D écrites en Python pour Blender 5.3.1, rendues en parallèle par GitHub Actions (jusqu'à 20 machines),
puis converties en images WebP pour des animations au défilement sur des sites web.

- `scenes/` : une scène par site, construite entièrement par script.
- `assets/polyhaven/` : textures, ciel et meubles de [Poly Haven](https://polyhaven.com), licence CC0.
- `outils/webp.py` : conversion des images rendues en deux jeux WebP (1600 et 960 px).
- `.github/workflows/rendu.yml` : lancement manuel ; les images arrivent sur la branche `rendus`.
