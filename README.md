# CardioLens

CardioLens is a responsive Django research prototype that turns an uploaded ECG
signal into a reviewable rhythm summary. It provides separate clinician and
patient wording, ECG and trend visualizations, provisional risk contributors,
print-to-PDF reporting, and a clinician feedback queue.

> **Medical safety:** CardioLens is not a diagnostic device and is not clinically
> validated. Its current web result comes from an explainable signal-processing
> baseline, not a trained medical model. Chest pain, fainting, severe
> breathlessness, or another emergency requires urgent medical care.

## Screenshots

| Desktop (1440 px) | Tablet (768 px) | Mobile |
| --- | --- | --- |
| [![Desktop dashboard](docs/screenshots/dashboard-desktop.png)](docs/screenshots/dashboard-desktop.png) | [![Tablet dashboard](docs/screenshots/dashboard-tablet.png)](docs/screenshots/dashboard-tablet.png) | [![Mobile dashboard](docs/screenshots/dashboard-mobile.png)](docs/screenshots/dashboard-mobile.png) |

The layout adapts from a two-column clinical workspace on large screens to a
single-column flow on tablets and phones. Navigation remains available on small
screens, cards and dialogs cannot overflow the viewport, metric tiles collapse
from four columns to two and then one, and canvases redraw when the viewport or
device orientation changes.

## Features

- Responsive UI for desktop, laptop, tablet, phone, and narrow 280 px screens
- Clinician and plain-language patient views
- CSV, TXT, and DAT upload with size and content validation
- Baseline-wander filtering and Pan–Tompkins-inspired R-peak detection
- Beat segmentation, heart rate, RR/HRV, morphology, and frequency features
- Explainable provisional rhythm and early-risk rules
- Clinical-context and warning-symptom inputs
- Clinician confirmation/correction queue for later dataset curation
- Print-friendly clinical summary
- Keyboard focus states, skip navigation, reduced-motion support, and touch-sized controls

## Quick start

CardioLens requires Python 3.9 or newer. A virtual environment is recommended.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open <http://127.0.0.1:8000/>.

## Try an example ECG

A ready-to-upload synthetic signal is included at
[`examples/sample_ecg.csv`](examples/sample_ecg.csv). In the dashboard:

1. Select **Analyze a new ECG**.
2. Choose `examples/sample_ecg.csv`.
3. Keep the example age or add optional health context.
4. Select **Run prototype analysis**.
5. Review the trace, extracted features, provisional result, and risk contributors.

The example is artificial and is intended only to demonstrate the upload flow.
Regenerate it at any time with:

```bash
python examples/generate_sample_ecg.py
```

### Accepted file format

Files may contain one numeric signal column or a time-and-signal pair. A header
is optional, nonnumeric cells are ignored, at least 40 numeric samples are
required, and the maximum upload size is 5 MB.

```csv
time,lead_ii
0.00,0.012
0.01,0.018
0.02,0.031
```

When a valid time column is present, the sampling rate is inferred from its
median interval. Otherwise the processor uses a 360 Hz fallback.

## API example

The dashboard posts multipart form data to `/api/analyze/`. With the development
server running, the same flow can be tested from a terminal:

```bash
curl -s -c /tmp/cardiolens-cookies.txt http://127.0.0.1:8000/ > /dev/null
csrf_token=$(awk '/csrftoken/ {print $7}' /tmp/cardiolens-cookies.txt)
curl -b /tmp/cardiolens-cookies.txt \
  -H "X-CSRFToken: $csrf_token" \
  -F "ecg_file=@examples/sample_ecg.csv" \
  -F "age=52" \
  -F "systolic_bp=128" \
  -F "hrv_change=0" \
  http://127.0.0.1:8000/api/analyze/
```

The JSON response contains a normalized signal preview, detected features,
provisional rhythm probabilities, risk contributors, urgency wording, and a
signal fingerprint. Boolean context fields such as `diabetes`, `smoker`, or
`chest_pain` can be sent with the value `on`.

## How the prototype works

1. `analysis/views.py` validates the request and gathers the supplied context.
2. `analysis/services/ecg.py` parses, filters, normalizes, and analyzes the signal.
3. Explainable rules produce a provisional rhythm and risk result.
4. `static/analysis/app.js` updates the ECG canvas and dashboard without a reload.
5. Confirmed or corrected clinician reviews are stored as `ClinicianFeedback`
   records; they are never added automatically to a deployed model.

The optional `ml/` package contains a 1D-CNN + bidirectional LSTM beat
classifier, patient-separated validation utilities, temporal Grad-CAM, a
longitudinal risk LSTM, and TensorFlow Lite export. See [`ml/README.md`](ml/README.md)
for dataset shapes and training commands. ML artifacts deliberately remain
marked `validated: false` until appropriate external review is completed.

## Responsive behavior

| Viewport | Layout behavior |
| --- | --- |
| Above 1100 px | Two-column ECG/finding workspace and paired insight cards |
| 851–1100 px | Compact two-column workspace with simplified header |
| 641–850 px | Single-column cards and persistent scrollable navigation |
| 421–640 px | Two-column metrics, stacked form fields, scroll-safe dialogs |
| 280–420 px | Compact spacing, stacked steps and actions, one-column metrics at 320 px |

## Tests

```bash
python manage.py check
python manage.py test
```

The test suite checks dashboard rendering, required upload validation, analysis
of a generated ECG sample, and persistence of clinician feedback.

## Production notes

The checked-in settings are for local development. Before any deployment,
provide the secret key through a secure environment setting, disable `DEBUG`,
configure `ALLOWED_HOSTS`, use a production database and application server,
serve static assets appropriately, and complete security, privacy, bias,
calibration, dataset-governance, and clinical validation reviews.
