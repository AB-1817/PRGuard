"""Copy finished runs into the local MLflow database (mlflow.db).

Training runs on Kaggle and writes plain JSON files; this logs them afterwards.

Usage: uv run --extra track python scripts/log_mlflow.py [--runs DIR]
View:  uv run --extra track mlflow ui --backend-store-uri sqlite:///mlflow.db
"""

import argparse
import json
from pathlib import Path

import mlflow

ROOT = Path(__file__).parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    mlflow.set_tracking_uri(f"sqlite:///{(ROOT / 'mlflow.db').as_posix()}")
    mlflow.set_experiment("detector")
    logged = {run.info.run_name for run in mlflow.search_runs(output_format="list")}

    for folder in sorted(args.runs.iterdir()):
        if not (folder / "metrics.json").exists() or folder.name in logged:
            continue
        config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        metrics = json.loads((folder / "metrics.json").read_text(encoding="utf-8"))
        history = json.loads((folder / "history.json").read_text(encoding="utf-8"))
        with mlflow.start_run(run_name=folder.name):
            mlflow.log_params(config)
            for epoch, (loss, score) in enumerate(
                zip(history["train_loss"], history["val_pr_auc"], strict=True), 1
            ):
                mlflow.log_metrics({"train_loss": loss, "val_pr_auc": score}, step=epoch)
            for subset, values in metrics["metrics"].items():
                mlflow.log_metrics(
                    {
                        f"{subset}.{key.replace('.', '_')}": value
                        for key, value in values.items()
                        if value is not None
                    }
                )
        print(f"logged {folder.name}")


if __name__ == "__main__":
    main()
