# CardioLens ML pipeline

This package contains the trainable model path. It is deliberately separate
from Django inference so an unvalidated checkpoint cannot silently become a
clinical result.

## Expected beat dataset

Provide a compressed NumPy file with:

- `signals`: `(n_beats, samples, 1)` float array
- `labels`: `(n_beats,)` integer class IDs
- `patient_ids`: `(n_beats,)` patient identifiers
- `class_names`: ordered string class names

Patient identifiers are mandatory: folds are separated with `StratifiedGroupKFold`
to prevent beats from the same patient leaking across train and validation.

## Training

```bash
python -m pip install -r requirements-ml.txt
python -m ml.train_beat_model --dataset data/beats.npz --output artifacts/beat_model
python -m ml.train_risk_model --dataset data/risk_windows.npz --output artifacts/risk_model
python -m ml.export_tflite --model artifacts/beat_model/final.keras
```

Artifacts include fold metrics, confusion matrices, ROC data, checkpoints and a
model card. They should be reviewed before `validated` is set in deployment.
