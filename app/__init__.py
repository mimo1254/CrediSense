"""Package applicatif CrediSense.

Limite les threads OpenBLAS/OMP dès l'import du package (avant numpy) pour éviter
l'erreur d'allocation mémoire OpenBLAS rencontrée à l'import de shap.
"""
import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
