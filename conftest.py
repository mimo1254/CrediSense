"""Configuration pytest.

Limite les threads OpenBLAS/OMP AVANT tout import de numpy. Sans ça, l'import de
`shap` échoue sur certaines machines avec « OpenBLAS: Memory allocation failed ».
Ces lignes doivent s'exécuter avant le premier import numpy pour prendre effet.
"""
import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
