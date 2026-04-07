import json
import os
from functools import lru_cache
from itertools import combinations
from urllib import error, parse, request


def _data_path(*parts):
    return os.path.join(os.path.dirname(__file__), "data", *parts)


def _normalize(value):
    return (value or "").strip().lower()


@lru_cache(maxsize=1)
def _load_drug_reference():
    with open(_data_path("drug_reference.json"), "r", encoding="utf-8") as fp:
        payload = json.load(fp)

    medicines = payload.get("medicines", [])
    by_id = {item["id"]: item for item in medicines}
    return medicines, by_id


def _score_medicine(medicine, query, diagnosis):
    query = _normalize(query)
    diagnosis = _normalize(diagnosis)
    haystack = " ".join(
        [
            medicine.get("name", ""),
            medicine.get("generic_name", ""),
            " ".join(medicine.get("indications", [])),
            " ".join(medicine.get("keywords", [])),
        ]
    ).lower()

    score = 0
    if query:
        for token in query.split():
            if token and token in haystack:
                score += 3
        if query in haystack:
            score += 4

    if diagnosis:
        for token in diagnosis.split():
            if token and token in haystack:
                score += 2

    return score


def _build_dosage_guidance(medicine, patient_weight_kg):
    dose = medicine.get("dosage", {})
    adult = dose.get("adult")
    pediatric = dose.get("weight_based_mg_per_kg")
    max_daily = dose.get("max_daily_mg")

    guidance = []
    if adult:
        guidance.append(adult)

    if patient_weight_kg and pediatric:
        single_dose = round(float(patient_weight_kg) * float(pediatric))
        if max_daily:
            guidance.append(
                f"Weight-based estimate: {single_dose} mg per dose at {pediatric} mg/kg "
                f"(max {max_daily} mg/day)."
            )
        else:
            guidance.append(
                f"Weight-based estimate: {single_dose} mg per dose at {pediatric} mg/kg."
            )
    elif pediatric:
        guidance.append(f"Weight-based pediatric guidance available at {pediatric} mg/kg.")

    return " ".join(guidance).strip()


def _interaction_warnings(selected_ids):
    medicines, by_id = _load_drug_reference()
    warnings = []
    seen = set()

    for left_id, right_id in combinations(selected_ids, 2):
        left = by_id.get(left_id)
        right = by_id.get(right_id)
        if not left or not right:
            continue

        for interaction in left.get("interactions", []):
            if interaction.get("with") == right_id:
                key = tuple(sorted((left_id, right_id)))
                if key in seen:
                    continue
                seen.add(key)
                warnings.append(
                    {
                        "severity": interaction.get("severity", "moderate"),
                        "title": f"{left['name']} + {right['name']}",
                        "message": interaction.get("message", "Review this combination before prescribing."),
                    }
                )

        for interaction in right.get("interactions", []):
            if interaction.get("with") == left_id:
                key = tuple(sorted((left_id, right_id)))
                if key in seen:
                    continue
                seen.add(key)
                warnings.append(
                    {
                        "severity": interaction.get("severity", "moderate"),
                        "title": f"{left['name']} + {right['name']}",
                        "message": interaction.get("message", "Review this combination before prescribing."),
                    }
                )

    return warnings


def _allergy_warnings(selected_medicines, allergies):
    warnings = []
    allergy_tokens = {_normalize(item) for item in allergies if _normalize(item)}
    if not allergy_tokens:
        return warnings

    for medicine in selected_medicines:
        medicine_allergens = {_normalize(item) for item in medicine.get("allergy_alerts", [])}
        overlaps = sorted(allergy_tokens.intersection(medicine_allergens))
        if overlaps:
            warnings.append(
                {
                    "severity": "high",
                    "title": f"Allergy check for {medicine['name']}",
                    "message": f"Potential match with recorded allergy terms: {', '.join(overlaps)}.",
                }
            )
    return warnings


def _local_search(query, diagnosis, selected_ids, patient_weight_kg, allergies):
    medicines, by_id = _load_drug_reference()
    ranked = sorted(
        medicines,
        key=lambda medicine: (_score_medicine(medicine, query, diagnosis), medicine.get("name", "")),
        reverse=True,
    )
    selected = [by_id[drug_id] for drug_id in selected_ids if drug_id in by_id]
    warnings = _interaction_warnings(selected_ids) + _allergy_warnings(selected, allergies)

    suggestions = []
    for medicine in ranked[:6]:
        suggestions.append(
            {
                "id": medicine["id"],
                "name": medicine["name"],
                "generic_name": medicine.get("generic_name", ""),
                "indications": medicine.get("indications", []),
                "strengths": medicine.get("strengths", []),
                "reason": medicine.get("suggestion_note", ""),
                "dosage_guidance": _build_dosage_guidance(medicine, patient_weight_kg),
                "cautions": medicine.get("cautions", []),
            }
        )

    selected_details = [
        {
            "id": medicine["id"],
            "name": medicine["name"],
            "generic_name": medicine.get("generic_name", ""),
            "dosage_guidance": _build_dosage_guidance(medicine, patient_weight_kg),
        }
        for medicine in selected
    ]

    return {
        "source": "local-reference",
        "suggestions": suggestions,
        "selected_medicines": selected_details,
        "warnings": warnings,
    }


def _external_search(query, diagnosis):
    api_url = os.environ.get("DRUG_DATABASE_API_URL", "").strip()
    if not api_url:
        return None

    params = {"query": query or diagnosis or ""}
    headers = {"Accept": "application/json"}
    api_key = os.environ.get("DRUG_DATABASE_API_KEY", "").strip()
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    full_url = f"{api_url}?{parse.urlencode(params)}"
    req = request.Request(full_url, headers=headers)

    try:
        with request.urlopen(req, timeout=3) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (error.URLError, error.HTTPError, TimeoutError, json.JSONDecodeError):
        return None

    items = payload.get("results") or payload.get("medicines") or []
    suggestions = []
    for item in items[:6]:
        suggestions.append(
            {
                "id": item.get("id") or _normalize(item.get("name")),
                "name": item.get("name", "Unknown medicine"),
                "generic_name": item.get("generic_name", ""),
                "indications": item.get("indications", []),
                "strengths": item.get("strengths", []),
                "reason": item.get("reason", "Fetched from configured drug database API."),
                "dosage_guidance": item.get("dosage_guidance", ""),
                "cautions": item.get("cautions", []),
            }
        )

    if not suggestions:
        return None

    return {
        "source": "external-api",
        "suggestions": suggestions,
        "selected_medicines": [],
        "warnings": [],
    }


class PrescriptionSupportService:
    def build_support(self, query="", diagnosis="", selected_medicine_ids=None, patient_weight_kg=None, allergies=None):
        selected_medicine_ids = selected_medicine_ids or []
        allergies = allergies or []

        external = _external_search(query, diagnosis)
        local = _local_search(query, diagnosis, selected_medicine_ids, patient_weight_kg, allergies)
        if external:
            external["warnings"] = local["warnings"]
            external["selected_medicines"] = local["selected_medicines"]
            return external
        return local


@lru_cache(maxsize=1)
def get_prescription_support_service():
    return PrescriptionSupportService()
