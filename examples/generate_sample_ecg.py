"""Generate a small, synthetic ECG-shaped CSV for trying the upload flow."""

import csv
import math
from pathlib import Path


OUTPUT = Path(__file__).with_name("sample_ecg.csv")
SAMPLE_RATE = 100
SECONDS = 10


def synthetic_sample(index):
    phase = (index % SAMPLE_RATE) / SAMPLE_RATE
    pulse = lambda center, width, height: height * math.exp(-((phase - center) / width) ** 2)
    return (
        0.02 * math.sin(index / 45)
        + pulse(0.12, 0.035, -0.13)
        + pulse(0.20, 0.055, 0.22)
        + pulse(0.365, 0.012, -0.18)
        + pulse(0.39, 0.009, 1.28)
        + pulse(0.415, 0.015, -0.34)
        + pulse(0.64, 0.085, 0.32)
    )


with OUTPUT.open("w", newline="") as stream:
    writer = csv.writer(stream)
    writer.writerow(("time", "lead_ii"))
    for i in range(SAMPLE_RATE * SECONDS):
        writer.writerow((f"{i / SAMPLE_RATE:.2f}", f"{synthetic_sample(i):.6f}"))

print(f"Created {OUTPUT}")
