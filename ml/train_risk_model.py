import argparse
import json
from pathlib import Path
from .models import build_risk_lstm, require_tensorflow


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", required=True, help="NPZ with windows, outcomes, patient_ids")
    parser.add_argument("--output", required=True)
    parser.add_argument("--epochs", type=int, default=50)
    args = parser.parse_args()
    import numpy as np
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import GroupShuffleSplit

    tf = require_tensorflow()
    data = np.load(args.dataset)
    windows, outcomes, groups = data["windows"], data["outcomes"], data["patient_ids"]
    train, test = next(GroupShuffleSplit(test_size=.2, random_state=42).split(windows, outcomes, groups))
    model = build_risk_lstm(windows.shape[-1], windows.shape[1])
    model.compile(optimizer="adam", loss="binary_crossentropy", metrics=[tf.keras.metrics.AUC(name="auc")])
    model.fit(windows[train], outcomes[train], validation_split=.2, epochs=args.epochs,
              callbacks=[tf.keras.callbacks.EarlyStopping(patience=7, restore_best_weights=True)], verbose=2)
    prediction = model.predict(windows[test], verbose=0).ravel()
    output = Path(args.output); output.mkdir(parents=True, exist_ok=True)
    model.save(output / "risk.keras")
    (output / "validation.json").write_text(json.dumps({
        "patient_overlap": len(set(groups[train]) & set(groups[test])),
        "held_out_patients": len(set(groups[test])), "roc_auc": roc_auc_score(outcomes[test], prediction),
        "validated": False,
    }, indent=2))


if __name__ == "__main__":
    main()
