import json
import os
from functools import lru_cache

import numpy as np
import pandas as pd
import tensorflow as tf
from sklearn.feature_extraction.text import TfidfVectorizer


HIGH_RISK_SYMPTOMS = {
    "chest_pain": 2.5,
    "breathlessness": 2.3,
    "fast_heart_rate": 1.8,
    "altered_sensorium": 2.7,
    "slurred_speech": 2.7,
    "weakness_of_one_body_side": 2.8,
    "coma": 3.0,
    "stomach_bleeding": 2.6,
    "blood_in_sputum": 2.5,
    "high_fever": 1.6,
    "dehydration": 1.4,
    "yellowing_of_eyes": 1.5,
    "swelling_of_stomach": 1.4,
}

TRIAGE_WEIGHTS = tf.constant([[0.45], [0.90], [0.75], [1.30], [1.25], [1.15], [1.05]], dtype=tf.float32)
TRIAGE_BIAS = tf.constant([-1.4], dtype=tf.float32)


def _project_path(*parts):
    return os.path.join(os.path.dirname(__file__), *parts)


@lru_cache(maxsize=1)
def _load_training_data():
    training_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Training.csv"))
    df = pd.read_csv(training_path)
    symptom_columns = [col for col in df.columns if col != "prognosis"]
    return df, symptom_columns


@lru_cache(maxsize=1)
def _load_knowledge_entries():
    kb_path = _project_path("data", "medical_knowledge_base.json")
    with open(kb_path, "r", encoding="utf-8") as fp:
        return json.load(fp)


def _normalize_disease_name(name):
    return (name or "").strip().lower()


@lru_cache(maxsize=1)
def _build_disease_profiles():
    df, symptom_columns = _load_training_data()
    manual_entries = { _normalize_disease_name(entry["disease"]): entry for entry in _load_knowledge_entries() }

    documents = []
    disease_map = {}

    for disease, group in df.groupby("prognosis"):
        prevalence = group[symptom_columns].mean().sort_values(ascending=False)
        top_symptoms = [symptom for symptom, value in prevalence.items() if value > 0][:8]
        entry = manual_entries.get(_normalize_disease_name(disease), {})
        overview = entry.get(
            "overview",
            f"{disease} is a condition that should be clinically evaluated, especially when symptoms are persistent or worsening.",
        )
        precautions = entry.get(
            "precautions",
            [
                "Monitor symptoms closely and avoid delaying medical review if symptoms get worse.",
                "Maintain hydration, rest, and follow clinician guidance.",
                "Seek urgent care if breathing trouble, severe pain, confusion, or bleeding appears.",
            ],
        )
        red_flags = entry.get(
            "red_flags",
            ["Breathing trouble", "Severe pain", "Confusion", "Bleeding"],
        )

        text = " ".join(
            [
                disease,
                overview,
                "Common symptoms: " + ", ".join(sym.replace("_", " ") for sym in top_symptoms),
                "Precautions: " + " ".join(precautions),
                "Red flags: " + ", ".join(red_flags),
            ]
        )

        profile = {
            "disease": disease,
            "overview": overview,
            "top_symptoms": top_symptoms,
            "precautions": precautions,
            "red_flags": red_flags,
            "document": text,
        }
        disease_map[disease] = profile
        documents.append(text)

    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    matrix = vectorizer.fit_transform(documents)
    return disease_map, vectorizer, matrix


def _retrieve_context(question, predicted_disease, symptoms, top_k=3):
    disease_map, vectorizer, matrix = _build_disease_profiles()
    query = " ".join(
        [
            predicted_disease or "",
            " ".join(symptoms or []),
            question or "",
        ]
    ).strip()
    if not query:
        query = predicted_disease or "medical summary"

    scores = (vectorizer.transform([query]) * matrix.T).toarray()[0]
    ranked_indexes = np.argsort(scores)[::-1][:top_k]
    profiles = list(disease_map.values())
    return [profiles[index] for index in ranked_indexes if scores[index] > 0]


def _triage_case(symptoms, vitals, confidence):
    symptoms = symptoms or []
    vitals = vitals or {}

    symptom_count = float(len(symptoms))
    high_risk_score = float(sum(HIGH_RISK_SYMPTOMS.get(symptom, 0.0) for symptom in symptoms))
    fever_flag = 1.0 if float(vitals.get("temperature", 98.6)) >= 100.4 else 0.0
    tachycardia_flag = 1.0 if float(vitals.get("pulse", 75)) >= 110 else 0.0
    respiratory_flag = 1.0 if any(sym in symptoms for sym in ["breathlessness", "chest_pain", "blood_in_sputum"]) else 0.0
    neuro_flag = 1.0 if any(sym in symptoms for sym in ["altered_sensorium", "slurred_speech", "weakness_of_one_body_side", "coma"]) else 0.0
    low_confidence_flag = 1.0 if float(confidence or 0.0) < 0.60 else 0.0

    features = tf.constant(
        [[symptom_count / 10.0, high_risk_score / 6.0, fever_flag, tachycardia_flag, respiratory_flag, neuro_flag, low_confidence_flag]],
        dtype=tf.float32,
    )
    severity_score = float(tf.math.sigmoid(tf.matmul(features, TRIAGE_WEIGHTS) + TRIAGE_BIAS).numpy()[0][0])

    if neuro_flag or "coma" in symptoms or severity_score >= 0.82:
        level = "Emergency"
        guidance = "Seek urgent in-person medical care or emergency services now."
    elif respiratory_flag or fever_flag or severity_score >= 0.62:
        level = "Priority"
        guidance = "Same-day clinical review is recommended."
    else:
        level = "Monitor"
        guidance = "Monitor symptoms closely and arrange routine medical review if symptoms persist."

    return {
        "level": level,
        "score": round(severity_score, 3),
        "guidance": guidance,
        "contributors": [
            symptom.replace("_", " ")
            for symptom in symptoms
            if symptom in HIGH_RISK_SYMPTOMS
        ][:5],
    }


def _build_explanation(predicted_disease, confidence, symptoms, profile):
    overlapping = [symptom.replace("_", " ") for symptom in symptoms if symptom in profile.get("top_symptoms", [])]
    supporting_text = ", ".join(overlapping[:5]) if overlapping else "the selected symptom pattern"
    confidence_pct = round(float(confidence or 0.0) * 100, 1)
    return (
        f"The model currently leans toward {predicted_disease} with {confidence_pct}% confidence. "
        f"This aligns most strongly with {supporting_text}. "
        f"Top symptoms commonly associated with this condition in the training data include "
        f"{', '.join(sym.replace('_', ' ') for sym in profile.get('top_symptoms', [])[:5])}."
    )


def _build_report_summary(patient_name, predicted_disease, symptoms, vitals, triage):
    name = patient_name or "Patient"
    symptom_text = ", ".join(sym.replace("_", " ") for sym in symptoms[:8]) or "no symptoms recorded"
    return (
        f"{name} presented with {symptom_text}. The AI screening workflow suggests {predicted_disease} "
        f"and assigned a {triage['level'].lower()} triage recommendation. Recorded vitals were temperature "
        f"{vitals.get('temperature', 'N/A')} F, pulse {vitals.get('pulse', 'N/A')} BPM, and humidity "
        f"{vitals.get('humidity', 'N/A')} percent. This summary is for decision support and should be validated by a clinician."
    )


def _build_precautions(profile, triage):
    precautions = list(profile.get("precautions", []))
    if triage["level"] in {"Emergency", "Priority"}:
        precautions.insert(0, triage["guidance"])
    return precautions[:4]


def _build_chat_answer(question, triage, explanation, report_summary, precautions, retrieved_profiles):
    question = (question or "").strip()
    q_lower = question.lower()

    if not question:
        return (
            f"Triage: {triage['level']}. {triage['guidance']} "
            f"{explanation} "
            f"Suggested precautions: {'; '.join(precautions[:3])}."
        )

    if any(token in q_lower for token in ["triage", "urgent", "emergency", "serious"]):
        return f"Triage status is {triage['level']}. {triage['guidance']}"

    if any(token in q_lower for token in ["summary", "report", "note"]):
        return report_summary

    if any(token in q_lower for token in ["precaution", "care", "avoid", "next step"]):
        return "Recommended precautions: " + "; ".join(precautions)

    if any(token in q_lower for token in ["why", "explain", "prediction", "result"]):
        return explanation

    context_bits = []
    for profile in retrieved_profiles[:2]:
        context_bits.append(
            f"{profile['disease']}: {profile['overview']}"
        )

    context_text = " ".join(context_bits)
    return (
        f"{explanation} {context_text} "
        f"Triage remains {triage['level']}, and the safest next step is: {triage['guidance']}"
    )


class MedicalAssistantService:
    def build_case_response(self, patient_name, symptoms, predicted_disease, confidence, vitals, question=""):
        disease_map, _, _ = _build_disease_profiles()
        profile = disease_map.get(predicted_disease)
        if profile is None:
            profile = {
                "disease": predicted_disease or "Unspecified condition",
                "overview": "This prediction should be interpreted as screening support only.",
                "top_symptoms": symptoms or [],
                "precautions": [
                    "Track symptom progression and consult a qualified clinician.",
                    "Escalate care for severe pain, breathing trouble, confusion, or bleeding.",
                ],
                "red_flags": ["Breathing trouble", "Severe pain", "Confusion", "Bleeding"],
            }

        triage = _triage_case(symptoms, vitals, confidence)
        explanation = _build_explanation(predicted_disease, confidence, symptoms, profile)
        report_summary = _build_report_summary(patient_name, predicted_disease, symptoms, vitals, triage)
        precautions = _build_precautions(profile, triage)
        retrieved_profiles = _retrieve_context(question, predicted_disease, symptoms)
        answer = _build_chat_answer(question, triage, explanation, report_summary, precautions, retrieved_profiles)

        return {
            "triage": triage,
            "prediction_explanation": explanation,
            "report_summary": report_summary,
            "precautions": precautions,
            "chatbot_response": answer,
            "knowledge_hits": [
                {
                    "disease": profile["disease"],
                    "overview": profile["overview"],
                    "top_symptoms": [sym.replace("_", " ") for sym in profile.get("top_symptoms", [])[:5]],
                }
                for profile in retrieved_profiles
            ],
            "disclaimer": "AI output is for screening support only and is not a medical diagnosis.",
        }


@lru_cache(maxsize=1)
def get_medical_assistant():
    return MedicalAssistantService()
