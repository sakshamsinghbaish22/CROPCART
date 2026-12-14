from dataclasses import dataclass
from decimal import Decimal
from io import BytesIO
from typing import List

import numpy as np
from PIL import Image, ImageStat

SUPPORTED_CV_CROPS = {
    "tomato": "Tomatoes",
    "tomatoes": "Tomatoes",
    "potato": "Potatoes",
    "potatoes": "Potatoes",
    "onion": "Onions",
    "onions": "Onions",
    "apple": "Apples",
    "apples": "Apples",
    "banana": "Bananas",
    "bananas": "Bananas",
    "mango": "Mangoes",
    "mangoes": "Mangoes",
}

MANDATORY_FOOD_SAFETY_DISCLAIMER = (
    "Prototype CV Heuristic Notice (cropcart-cv-proto-v1): Grade is estimated from visible surface color, "
    "brightness uniformity, sharpness, and dark-spot pixel ratios. A photograph alone cannot establish "
    "pesticide residue, internal condition, contamination, or food safety. Please review and confirm manually."
)


@dataclass
class QualityHeuristicOutput:
    crop_label: str
    suggested_grade: str
    visual_observations: List[str]
    detected_defects: List[str]
    confidence_score: Decimal
    model_version: str
    assessment_mode: str
    disclaimer: str


def analyze_produce_image(image_bytes: bytes, crop_type: str) -> QualityHeuristicOutput:
    crop_key = crop_type.strip().lower()
    crop_label = SUPPORTED_CV_CROPS.get(crop_key, crop_type.strip().title() or "Produce")
    is_supported_crop = crop_key in SUPPORTED_CV_CROPS

    img = Image.open(BytesIO(image_bytes)).convert("RGB")
    width, height = img.size

    # Downscale consistently for fast, deterministic visual feature analysis
    resized = img.resize((224, 224))
    arr = np.asarray(resized, dtype=np.float32) / 255.0

    # 1. Surface brightness & dark-blemish ratio
    hsv = np.asarray(resized.convert("HSV"), dtype=np.float32)
    hue = hsv[:, :, 0] / 255.0
    sat = hsv[:, :, 1] / 255.0
    val = hsv[:, :, 2] / 255.0

    dark_spot_mask = (val < 0.22) | ((val < 0.35) & (sat < 0.28))
    dark_ratio = float(np.mean(dark_spot_mask))

    # 2. Sharpness / surface texture variance via finite gradient magnitude
    gray = np.mean(arr, axis=2)
    gx = np.abs(np.diff(gray, axis=1))
    gy = np.abs(np.diff(gray, axis=0))
    edge_strength = float((np.mean(gx) + np.mean(gy)) / 2.0)

    # 3. Color vibrancy & uniformity
    stat = ImageStat.Stat(resized)
    color_std = float(np.mean(stat.stddev)) / 255.0
    mean_sat = float(np.mean(sat))
    mean_val = float(np.mean(val))

    # Crop-specific expected hue checks (e.g., red/yellow/green produce vibrancy)
    red_or_warm_ratio = float(np.mean((hue < 0.16) | (hue > 0.85)))
    yellow_gold_ratio = float(np.mean((hue >= 0.08) & (hue <= 0.22)))

    observations: List[str] = []
    defects: List[str] = []

    if width >= 400 and height >= 400:
        observations.append(f"Image resolution ({width}×{height}px) is sufficient for surface inspection.")
    else:
        observations.append(f"Low image resolution ({width}×{height}px); closer daylight photo recommended.")

    if not is_supported_crop:
        observations.append(
            f"'{crop_label}' uses general produce surface heuristics (initial CV specialization covers Tomatoes, Potatoes, Onions, Apples, Bananas, Mangoes)."
        )

    observations.append(f"Average surface brightness {int(mean_val * 100)}% and color saturation {int(mean_sat * 100)}%.")

    if crop_label in {"Tomatoes", "Apples"} and red_or_warm_ratio > 0.35:
        observations.append("Strong warm/red skin coloration consistent with ripe harvest appearance.")
    elif crop_label in {"Bananas", "Mangoes"} and yellow_gold_ratio > 0.28:
        observations.append("Uniform golden-yellow surface tone observed.")

    if dark_ratio > 0.22:
        defects.append(f"Significant dark/shadowed surface regions detected ({int(dark_ratio * 100)}% area), suggesting possible bruising or blemishes.")
    elif dark_ratio > 0.11:
        defects.append(f"Minor surface spots or shaded regions detected ({int(dark_ratio * 100)}% area).")
    else:
        observations.append("Low dark-blemish pixel ratio (<11%), indicating clean visible skin.")

    if edge_strength < 0.025:
        defects.append("Low edge contrast / motion blur detected; grade certainty reduced.")

    # Heuristic scoring (explicitly bounded, never pretending 99% certainty)
    score = 0.82
    score -= min(0.45, dark_ratio * 1.35)
    if mean_val < 0.28 or mean_val > 0.94:
        score -= 0.10
        defects.append("Suboptimal lighting (under/over-exposed image).")
    if color_std > 0.28:
        score -= 0.08
    if edge_strength < 0.025:
        score -= 0.10
    if width < 300 or height < 300:
        score -= 0.08

    if score >= 0.66 and dark_ratio <= 0.12:
        suggested_grade = "A"
    elif score >= 0.46 and dark_ratio <= 0.25:
        suggested_grade = "B"
    else:
        suggested_grade = "C"

    bounded_confidence = Decimal(str(round(max(0.42, min(0.84, score)), 3)))

    return QualityHeuristicOutput(
        crop_label=crop_label,
        suggested_grade=suggested_grade,
        visual_observations=observations,
        detected_defects=defects,
        confidence_score=bounded_confidence,
        model_version="cropcart-cv-proto-v1",
        assessment_mode="prototype_cv_heuristic",
        disclaimer=MANDATORY_FOOD_SAFETY_DISCLAIMER,
    )
