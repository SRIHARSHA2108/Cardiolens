import argparse
import json
from pathlib import Path

from .models import build_cnn_lstm, require_tensorflow


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--epochs", type=int, default=40)
    args = parser.parse_args()

    import numpy as np
    from sklearn.metrics import confusion_matrix, precision_recall_fscore_support, roc_auc_score
    from sklearn.model_selection import StratifiedGroupKFold

    tf = require_tensorflow()
    data = np.load(args.dataset, allow_pickle=False)
    signals, labels, groups = data["signals"], data["labels"], data["patient_ids"]
    class_names = data["class_names"].tolist()
    if signals.ndim != 3 or len(labels) != len(signals) or len(groups) != len(signals):
        raise ValueError("Expected aligned signals (N,S,1), labels (N), and patient_ids (N).")
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    splitter = StratifiedGroupKFold(args.folds, shuffle=True, random_state=42)
    fold_results = []

    for fold, (train_idx, valid_idx) in enumerate(splitter.split(signals, labels, groups), 1):
        tf.keras.backend.clear_session()
        model = build_cnn_lstm(signals.shape[1:], len(class_names))
        counts = np.bincount(labels[train_idx], minlength=len(class_names))
        class_weight = {i: len(train_idx) / (len(class_names) * max(1, count)) for i, count in enumerate(counts)}
        model.compile(
            optimizer=tf.keras.optimizers.Adam(1e-3),
            loss="sparse_categorical_crossentropy",
            metrics=["accuracy"],
        )
        callbacks = [
            tf.keras.callbacks.EarlyStopping(patience=7, restore_best_weights=True, monitor="val_loss"),
            tf.keras.callbacks.ReduceLROnPlateau(patience=3, factor=.5),
            tf.keras.callbacks.ModelCheckpoint(output / f"fold_{fold}.keras", save_best_only=True),
        ]
        model.fit(
            signals[train_idx], labels[train_idx],
            validation_data=(signals[valid_idx], labels[valid_idx]),
            epochs=args.epochs, batch_size=128, class_weight=class_weight,
            callbacks=callbacks, verbose=2,
        )
        probabilities = model.predict(signals[valid_idx], verbose=0)
        predictions = probabilities.argmax(axis=1)
        precision, recall, f1, support = precision_recall_fscore_support(
            labels[valid_idx], predictions, labels=range(len(class_names)), zero_division=0
        )
        try:
            auc = roc_auc_score(labels[valid_idx], probabilities, multi_class="ovr")
        except ValueError:
            auc = None
        fold_results.append({
            "fold": fold,
            "train_patients": len(set(groups[train_idx].tolist())),
            "validation_patients": len(set(groups[valid_idx].tolist())),
            "patient_overlap": len(set(groups[train_idx]) & set(groups[valid_idx])),
            "precision": precision.tolist(), "recall": recall.tolist(),
            "f1": f1.tolist(), "support": support.tolist(), "roc_auc_ovr": auc,
            "confusion_matrix": confusion_matrix(
                labels[valid_idx], predictions, labels=range(len(class_names))
            ).tolist(),
        })

    with (output / "validation.json").open("w") as handle:
        json.dump({"class_names": class_names, "folds": fold_results}, handle, indent=2)
    model.save(output / "final.keras")
    with (output / "model_card.json").open("w") as handle:
        json.dump({
            "model": "1D-CNN + BiLSTM", "validated": False,
            "warning": "Final checkpoint must undergo held-out external clinical validation.",
            "dataset": str(args.dataset), "patient_separated_folds": args.folds,
        }, handle, indent=2)


if __name__ == "__main__":
    main()
