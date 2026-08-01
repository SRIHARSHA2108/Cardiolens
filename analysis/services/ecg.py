import csv
import io
import math
import statistics


class SignalError(ValueError):
    pass


def parse_signal(upload, default_sampling_rate=360):
    """Read a one- or two-column text/CSV signal without loading unbounded data."""
    raw = upload.read(5 * 1024 * 1024 + 1)
    if len(raw) > 5 * 1024 * 1024:
        raise SignalError("Signal file exceeds 5 MB.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise SignalError("Signal file must contain UTF-8 text values.") from exc

    rows = list(csv.reader(io.StringIO(text)))
    values, times = [], []
    for row in rows:
        numeric = []
        for cell in row:
            try:
                numeric.append(float(cell.strip()))
            except (ValueError, TypeError):
                pass
        if not numeric:
            continue
        values.append(numeric[-1])
        if len(numeric) > 1:
            times.append(numeric[0])
        if len(values) >= 200_000:
            break
    if len(values) < 40:
        raise SignalError("At least 40 numeric ECG samples are required.")

    sampling_rate = default_sampling_rate
    if len(times) == len(values) and len(times) > 2:
        deltas = [b - a for a, b in zip(times, times[1:]) if b > a]
        if deltas:
            median_delta = statistics.median(deltas)
            candidate = round(1 / median_delta) if median_delta else default_sampling_rate
            if 25 <= candidate <= 5000:
                sampling_rate = candidate
    return values, sampling_rate


def _moving_average(values, window):
    window = max(1, int(window))
    result, total, queue = [], 0.0, []
    for value in values:
        queue.append(value)
        total += value
        if len(queue) > window:
            total -= queue.pop(0)
        result.append(total / len(queue))
    return result


def bandpass_filter(signal, sampling_rate):
    """Dependency-free 0.5–40 Hz approximation for prototype preprocessing."""
    baseline = _moving_average(signal, max(3, sampling_rate * 2))
    high_passed = [sample - base for sample, base in zip(signal, baseline)]
    smoothed = _moving_average(high_passed, max(1, sampling_rate / 80))
    peak = max((abs(v) for v in smoothed), default=1) or 1
    return [v / peak for v in smoothed]


def detect_r_peaks(signal, sampling_rate):
    """Pan–Tompkins-inspired derivative, squaring and adaptive integration."""
    derivative = [0.0] + [signal[i] - signal[i - 1] for i in range(1, len(signal))]
    energy = [value * value for value in derivative]
    integrated = _moving_average(energy, max(3, sampling_rate * 0.12))
    threshold = statistics.mean(integrated) + 0.55 * statistics.pstdev(integrated)
    refractory = max(1, int(sampling_rate * 0.22))
    candidates = []
    for i in range(1, len(integrated) - 1):
        if integrated[i] >= threshold and integrated[i] >= integrated[i - 1] and integrated[i] > integrated[i + 1]:
            if not candidates or i - candidates[-1] >= refractory:
                candidates.append(i)
            elif integrated[i] > integrated[candidates[-1]]:
                candidates[-1] = i

    search = max(1, int(sampling_rate * 0.10))
    peaks = []
    for candidate in candidates:
        left, right = max(0, candidate - search), min(len(signal), candidate + search)
        peak = max(range(left, right), key=lambda j: abs(signal[j]))
        if not peaks or peak - peaks[-1] >= refractory:
            peaks.append(peak)
    return peaks


def segment_beats(signal, peaks, sampling_rate):
    before, after = int(0.25 * sampling_rate), int(0.45 * sampling_rate)
    return [signal[p - before:p + after] for p in peaks if p >= before and p + after < len(signal)]


def extract_features(signal, peaks, beats, sampling_rate):
    rr = [(b - a) / sampling_rate for a, b in zip(peaks, peaks[1:])]
    heart_rate = round(60 / statistics.median(rr)) if rr else 0
    sdnn = statistics.pstdev(rr) * 1000 if len(rr) > 1 else 0
    diffs = [b - a for a, b in zip(rr, rr[1:])]
    rmssd = math.sqrt(sum(d * d for d in diffs) / len(diffs)) * 1000 if diffs else 0
    irregularity = statistics.pstdev(rr) / statistics.mean(rr) if len(rr) > 1 and statistics.mean(rr) else 0
    beat_amplitudes = [max(beat) - min(beat) for beat in beats] if beats else []
    morphology_variation = (
        statistics.pstdev(beat_amplitudes) / statistics.mean(beat_amplitudes)
        if len(beat_amplitudes) > 1 and statistics.mean(beat_amplitudes) else 0
    )
    # Frequency band energy from a small direct DFT; avoids a hard scientific dependency.
    stride = max(1, len(signal) // 2048)
    sampled = signal[::stride][:2048]
    effective_rate = sampling_rate / stride
    band_energy = {"low": 0.0, "mid": 0.0, "high": 0.0}
    for k in range(1, min(len(sampled) // 2, 160)):
        frequency = k * effective_rate / len(sampled)
        if frequency > 40:
            break
        real = sum(v * math.cos(2 * math.pi * k * n / len(sampled)) for n, v in enumerate(sampled))
        imag = -sum(v * math.sin(2 * math.pi * k * n / len(sampled)) for n, v in enumerate(sampled))
        power = (real * real + imag * imag) / max(1, len(sampled))
        band = "low" if frequency < 5 else "mid" if frequency < 15 else "high"
        band_energy[band] += power
    total = sum(band_energy.values()) or 1
    return {
        "heart_rate": heart_rate,
        "rr_mean_ms": round(statistics.mean(rr) * 1000, 1) if rr else 0,
        "sdnn_ms": round(sdnn, 1),
        "rmssd_ms": round(rmssd, 1),
        "rr_irregularity": round(irregularity, 3),
        "morphology_variation": round(morphology_variation, 3),
        "frequency_energy": {key: round(value / total, 3) for key, value in band_energy.items()},
        "beat_count": len(peaks),
    }


def provisional_classification(features):
    """Explainable baseline to replace with a validated trained model."""
    hr = features["heart_rate"]
    irregular = features["rr_irregularity"]
    morphology = features["morphology_variation"]
    if hr and hr < 50:
        label, abnormal = "Bradycardia pattern", 68
    elif hr > 100:
        label, abnormal = "Tachycardia pattern", 72
    elif irregular > 0.18:
        label, abnormal = "Irregular rhythm — review for AF", 76
    elif morphology > 0.30:
        label, abnormal = "Morphology variation — review for ectopy", 69
    else:
        label, abnormal = "Sinus rhythm pattern", 18
    return label, [
        {"name": label, "value": 100 - abnormal if abnormal < 50 else abnormal},
        {"name": "Atrial fibrillation", "value": min(85, round(irregular * 220))},
        {"name": "Premature ventricular beats", "value": min(85, round(morphology * 180))},
        {"name": "Other rhythm", "value": 8},
    ]


def calculate_risk(features, age, context=None):
    context = context or {}
    hr = features["heart_rate"]
    score = 8 + max(age - 40, 0) * 0.35
    factors = []
    if age >= 60:
        factors.append({"factor": "Age", "detail": f"{age} years", "impact": "moderate"})
    score += min(features["rr_irregularity"] * 110, 28)
    if features["rr_irregularity"] > 0.12:
        factors.append({"factor": "RR irregularity", "detail": f'{features["rr_irregularity"]:.2f}', "impact": "high"})
    score += min(features["morphology_variation"] * 60, 18)
    if features["morphology_variation"] > 0.20:
        factors.append({"factor": "Beat-shape variation", "detail": f'{features["morphology_variation"]:.2f}', "impact": "moderate"})
    score += 12 if hr and (hr < 50 or hr > 100) else 0
    if hr and (hr < 50 or hr > 100):
        factors.append({"factor": "Resting heart rate", "detail": f"{hr} bpm", "impact": "high"})
    systolic = context.get("systolic_bp", 0)
    if systolic >= 140:
        score += 10
        factors.append({"factor": "Systolic blood pressure", "detail": f"{systolic} mmHg", "impact": "high"})
    elif systolic >= 130:
        score += 5
        factors.append({"factor": "Systolic blood pressure", "detail": f"{systolic} mmHg", "impact": "moderate"})
    for key, label, points in (
        ("prior_history", "Prior cardiac history", 15),
        ("diabetes", "Diabetes", 8),
        ("smoker", "Current smoking", 8),
        ("family_history", "Family cardiac history", 6),
    ):
        if context.get(key):
            score += points
            factors.append({"factor": label, "detail": "Reported", "impact": "high" if points >= 8 else "moderate"})
    hrv_change = context.get("hrv_change", 0)
    if hrv_change <= -20:
        score += 9
        factors.append({"factor": "7-day HRV trend", "detail": f"{hrv_change}% change", "impact": "high"})

    red_flags = context.get("red_flags", [])
    urgent = bool(red_flags)
    if urgent:
        factors.insert(0, {"factor": "Reported warning symptom", "detail": ", ".join(red_flags), "impact": "urgent"})
        score += 25
    score = max(1, min(95, round(score)))
    level = "High" if score >= 67 else "Medium" if score >= 34 else "Low"
    urgency = (
        "Urgent clinical assessment is recommended because warning symptoms were reported."
        if urgent else
        "Timely clinician review is recommended." if level == "High" else
        "Discuss these findings with a clinician." if level == "Medium" else
        "Continue routine monitoring and follow the clinician's advice."
    )
    if not factors:
        factors.append({"factor": "No elevated inputs identified", "detail": "From supplied data", "impact": "low"})
    return score, level, factors[:5], urgency


def analyze_signal(upload, age, context=None):
    signal, sampling_rate = parse_signal(upload)
    filtered = bandpass_filter(signal, sampling_rate)
    peaks = detect_r_peaks(filtered, sampling_rate)
    if len(peaks) < 2:
        raise SignalError("Not enough heartbeats were detected. Check signal quality or sampling rate.")
    beats = segment_beats(filtered, peaks, sampling_rate)
    features = extract_features(filtered, peaks, beats, sampling_rate)
    label, probabilities = provisional_classification(features)
    risk, risk_level, risk_factors, urgency = calculate_risk(features, age, context)
    preview_stride = max(1, len(filtered) // 700)
    return {
        "sampling_rate": sampling_rate,
        "signal": [round(value, 4) for value in filtered[::preview_stride][:700]],
        "r_peaks": peaks,
        "features": features,
        "classification": label,
        "probabilities": probabilities,
        "risk": risk,
        "risk_level": risk_level,
        "risk_factors": risk_factors,
        "urgency": urgency,
    }
