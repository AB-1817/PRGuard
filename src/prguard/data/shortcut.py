"""Can the label be guessed from surface features alone? It should not be."""

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from prguard.data.code import tokens
from prguard.schemas import FunctionSample


def shortcut_auc(samples: list[FunctionSample]) -> float:
    features = np.array(
        [[len(s.code), len(tokens(s.code)), s.code.count("#")] for s in samples], dtype=float
    )
    labels = np.array([s.label for s in samples])
    groups = [s.repo_group for s in samples]
    model = make_pipeline(StandardScaler(), LogisticRegression())
    scores = cross_val_predict(
        model, features, labels, groups=groups, cv=GroupKFold(5), method="predict_proba"
    )[:, 1]
    return float(roc_auc_score(labels, scores))
