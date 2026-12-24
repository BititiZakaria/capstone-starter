import os
import sys

# pyrefly: ignore[missing-import]
import mlflow
from sklearn.datasets import load_iris
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split


def train_and_log(model_name: str, clf, Xtr, Xte, ytr, yte) -> float:
    with mlflow.start_run(run_name=model_name):
        clf.fit(Xtr, ytr)
        preds = clf.predict(Xte)
        acc = float(clf.score(Xte, yte))
        f1 = float(f1_score(yte, preds, average="macro"))
        mlflow.log_param("model", model_name)
        mlflow.log_param("test_size", 0.2)
        mlflow.log_metric("accuracy", acc)
        mlflow.log_metric("f1_macro", f1)
        print(f"[{model_name}] accuracy={acc:.4f} f1_macro={f1:.4f}")
        return acc


def main() -> int:
    tracking_uri = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
    min_accuracy = float(os.getenv("MIN_ACCURACY", "0.85"))

    X, y = load_iris(return_X_y=True)
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=0)

    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment("capstone")

    acc_logreg = train_and_log(
        "logreg", LogisticRegression(max_iter=200, C=1.0), Xtr, Xte, ytr, yte
    )
    acc_rf = train_and_log(
        "random_forest",
        RandomForestClassifier(n_estimators=50, max_depth=4, random_state=0),
        Xtr,
        Xte,
        ytr,
        yte,
    )

    best_acc = max(acc_logreg, acc_rf)
    if best_acc < min_accuracy:
        print(f"QUALITY GATE FAILED: best_acc={best_acc:.4f} < {min_accuracy:.4f}")
        return 1
    print(f"QUALITY GATE PASSED: best_acc={best_acc:.4f} >= {min_accuracy:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
