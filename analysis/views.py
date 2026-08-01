import hashlib
import json
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST
from .services.ecg import SignalError, analyze_signal
from .models import ClinicianFeedback


def dashboard(request):
    return render(request, "analysis/dashboard.html")


@require_POST
def analyze(request):
    """Run dataset-independent processing and an explainable provisional baseline."""
    upload = request.FILES.get("ecg_file")
    if not upload:
        return JsonResponse({"error": "Please select an ECG file."}, status=400)
    if upload.size > 5 * 1024 * 1024:
        return JsonResponse({"error": "File must be smaller than 5 MB."}, status=400)
    if not upload.name.lower().endswith((".csv", ".txt", ".dat")):
        return JsonResponse({"error": "Use a CSV, TXT, or DAT signal file."}, status=400)

    try:
        age = max(1, min(int(request.POST.get("age", 52)), 110))
        fingerprint = hashlib.sha256(upload.read()).hexdigest()
        upload.seek(0)
        red_flags = [
            label for field, label in (
                ("chest_pain", "chest pain"), ("fainting", "fainting"),
                ("breathlessness", "severe breathlessness"),
            ) if request.POST.get(field) == "on"
        ]
        context = {
            "prior_history": request.POST.get("prior_history") == "on",
            "diabetes": request.POST.get("diabetes") == "on",
            "smoker": request.POST.get("smoker") == "on",
            "family_history": request.POST.get("family_history") == "on",
            "systolic_bp": max(0, min(int(request.POST.get("systolic_bp", 0) or 0), 260)),
            "hrv_change": max(-100, min(int(request.POST.get("hrv_change", 0) or 0), 100)),
            "red_flags": red_flags,
        }
        result = analyze_signal(upload, age, context)
    except (ValueError, SignalError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    features = result["features"]
    return JsonResponse({
        "status": "provisional",
        "filename": upload.name,
        "risk": result["risk"],
        "risk_level": result["risk_level"],
        "label": f'{result["risk_level"]} provisional risk',
        "rhythm": result["classification"],
        "heart_rate": features["heart_rate"],
        "confidence": max(item["value"] for item in result["probabilities"]),
        "probabilities": result["probabilities"],
        "features": features,
        "sampling_rate": result["sampling_rate"],
        "signal": result["signal"],
        "risk_factors": result["risk_factors"],
        "urgency": result["urgency"],
        "signal_fingerprint": fingerprint,
        "model_version": "signal-baseline-v1",
        "notice": "Signal-processing baseline only. This output is not produced by a trained or clinically validated model.",
    })


@require_POST
def feedback(request):
    try:
        payload = json.loads(request.body)
        status = payload.get("review_status")
        corrected = str(payload.get("corrected_label", "")).strip()
        if status not in {"confirmed", "corrected"}:
            raise ValueError("Select confirmed or corrected.")
        if status == "corrected" and not corrected:
            raise ValueError("A corrected rhythm label is required.")
        item = ClinicianFeedback.objects.create(
            reviewer=str(payload.get("reviewer", "Dr. Riya"))[:120],
            source_filename=str(payload.get("source_filename", ""))[:255],
            signal_fingerprint=str(payload.get("signal_fingerprint", ""))[:64],
            model_version=str(payload.get("model_version", "unknown"))[:80],
            predicted_label=str(payload.get("predicted_label", ""))[:120],
            review_status=status,
            corrected_label=corrected[:120],
            notes=str(payload.get("notes", ""))[:2000],
        )
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    return JsonResponse({"saved": True, "feedback_id": item.pk})
