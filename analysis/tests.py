from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse


class AnalysisTests(TestCase):
    def test_dashboard_loads(self):
        self.assertContains(self.client.get(reverse("analysis:dashboard")), "CardioLens")

    def test_analysis_requires_file(self):
        self.assertEqual(self.client.post(reverse("analysis:analyze")).status_code, 400)

    def test_demo_analysis(self):
        rows = ["time,lead_ii"]
        sampling_rate = 100
        for i in range(1000):
            phase = i % sampling_rate
            value = 1.0 if phase == 20 else (-0.25 if phase in (18, 22) else 0.02)
            rows.append(f"{i / sampling_rate:.2f},{value}")
        signal = SimpleUploadedFile("sample.csv", "\n".join(rows).encode())
        response = self.client.post(reverse("analysis:analyze"), {
            "ecg_file": signal, "age": "58"
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "provisional")
        self.assertGreater(response.json()["features"]["beat_count"], 2)

    def test_clinician_feedback_is_saved(self):
        response = self.client.post(
            reverse("analysis:feedback"),
            data='{"review_status":"corrected","predicted_label":"PVC","corrected_label":"Atrial fibrillation"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["saved"])
