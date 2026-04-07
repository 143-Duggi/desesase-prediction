import math
from collections import defaultdict
from datetime import date, timedelta

import numpy as np
from sklearn.linear_model import LinearRegression, LogisticRegression

from .models import Appointment, Bed, PatientDischargeDetails


def _safe_number(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def _derive_bed_capacity(max_observed, current_occupied):
    actual_capacity = Bed.objects.count()
    if actual_capacity:
        return actual_capacity
    baseline = max(max_observed, current_occupied, 10)
    return max(20, int(math.ceil(baseline * 1.35)))


def _normalized_booking_end(bed):
    if not bed.booked_from:
        return None
    if not bed.booked_until:
        return bed.booked_from
    if bed.booked_until <= bed.booked_from:
        return bed.booked_from
    # `booked_until` is stored as the checkout date, so the occupied range ends the day before.
    return bed.booked_until - timedelta(days=1)


def _collect_bed_booking_signals(today):
    occupancy_by_day = defaultdict(int)
    committed_future = defaultdict(int)
    earliest_date = today
    current_occupied = 0

    booked_beds = list(Bed.objects.filter(status="BOOKED").order_by("booked_from", "bed_number"))
    for bed in booked_beds:
        if not bed.booked_from:
            current_occupied += 1
            occupancy_by_day[today] += 1
            continue

        end_date = _normalized_booking_end(bed)
        if end_date is None:
            continue

        earliest_date = min(earliest_date, bed.booked_from)
        day = bed.booked_from
        while day <= end_date:
            occupancy_by_day[day] += 1
            if day >= today:
                committed_future[day] += 1
            if day == today:
                current_occupied += 1
            day += timedelta(days=1)

    return occupancy_by_day, committed_future, earliest_date, current_occupied


def _series_features(values, day_index):
    lag1 = values[-1] if values else 0.0
    lag7 = values[-7] if len(values) >= 7 else lag1
    rolling3 = float(np.mean(values[-3:])) if values else 0.0
    rolling7 = float(np.mean(values[-7:])) if values else rolling3
    dow = day_index % 7
    return [
        float(day_index),
        math.sin(2 * math.pi * dow / 7.0),
        math.cos(2 * math.pi * dow / 7.0),
        lag1,
        lag7,
        rolling3,
        rolling7,
    ]


def build_bed_occupancy_forecast():
    discharges = list(PatientDischargeDetails.objects.all().order_by("admitDate", "releaseDate"))
    today = date.today()
    occupancy_by_day, committed_future, earliest_date, current_occupied = _collect_bed_booking_signals(today)

    for record in discharges:
        admit_date = record.admitDate
        release_date = record.releaseDate
        if not admit_date or not release_date:
            continue
        earliest_date = min(earliest_date, admit_date)
        day = admit_date
        historical_end = min(release_date, today - timedelta(days=1))
        while day <= historical_end:
            occupancy_by_day[day] += 1
            day += timedelta(days=1)

    if not occupancy_by_day:
        capacity = _derive_bed_capacity(current_occupied, current_occupied)
        forecast = []
        for offset in range(1, 8):
            future_date = today + timedelta(days=offset)
            predicted = float(committed_future.get(future_date, current_occupied))
            forecast.append({
                "date": future_date.isoformat(),
                "occupied_beds": int(predicted),
                "capacity": capacity,
                "occupancy_rate": round((predicted / capacity) * 100, 1) if capacity else 0.0,
                "status": "High" if capacity and (predicted / capacity) * 100 >= 85 else "Watch" if capacity and (predicted / capacity) * 100 >= 70 else "Stable",
            })
        return {
            "current_occupied": current_occupied,
            "capacity": capacity,
            "forecast": forecast,
            "model_notes": "Forecast is currently driven by active room bookings because historical stay data is limited.",
        }

    ordered_days = []
    values = []
    cursor = earliest_date
    while cursor <= today:
        ordered_days.append(cursor)
        values.append(float(occupancy_by_day.get(cursor, 0)))
        cursor += timedelta(days=1)

    features = []
    targets = []
    history = []
    for idx, value in enumerate(values):
        features.append(_series_features(history, idx))
        targets.append(value)
        history.append(value)

    if len(values) >= 10:
        model = LinearRegression()
        model.fit(features, targets)
    else:
        model = None

    predictions = []
    rolling_values = list(values)
    capacity = _derive_bed_capacity(int(max(values)), current_occupied)
    for step in range(1, 8):
        day_index = len(rolling_values)
        future_date = today + timedelta(days=step)
        feature_vector = _series_features(rolling_values, day_index)
        if model is not None:
            predicted = float(model.predict([feature_vector])[0])
        else:
            predicted = float(np.mean(rolling_values[-7:])) if rolling_values else float(current_occupied)

        predicted = max(0.0, min(predicted, float(capacity)))
        predicted = max(predicted, float(committed_future.get(future_date, 0)))
        if step in (1, 2) and current_occupied > predicted:
            predicted = float(current_occupied)

        rolling_values.append(predicted)
        occupancy_rate = round((predicted / capacity) * 100, 1) if capacity else 0.0
        status = "High" if occupancy_rate >= 85 else "Watch" if occupancy_rate >= 70 else "Stable"
        predictions.append({
            "date": future_date.isoformat(),
            "occupied_beds": int(round(predicted)),
            "capacity": capacity,
            "occupancy_rate": occupancy_rate,
            "status": status,
        })

    return {
        "current_occupied": current_occupied,
        "capacity": capacity,
        "forecast": predictions,
        "model_notes": "Forecast uses patient room bookings plus historical stay patterns with a regression model over daily occupancy signals.",
    }


def _days_between(later_date, earlier_date, default=60):
    if not later_date or not earlier_date:
        return default
    return max(1, (later_date - earlier_date).days)


def _build_readmission_training_rows(records):
    by_patient = defaultdict(list)
    for record in records:
        by_patient[record.patientId].append(record)

    training_rows = []
    for patient_id, patient_records in by_patient.items():
        patient_records.sort(key=lambda item: item.releaseDate)
        for idx, record in enumerate(patient_records):
            next_record = patient_records[idx + 1] if idx + 1 < len(patient_records) else None
            previous_record = patient_records[idx - 1] if idx > 0 else None
            appointments_count = Appointment.objects.filter(patientId=patient_id).count()

            days_since_previous = _days_between(
                record.releaseDate,
                previous_record.releaseDate if previous_record else None,
                default=90,
            )
            label = 0
            if next_record and next_record.admitDate:
                label = 1 if _days_between(next_record.admitDate, record.releaseDate, default=999) <= 30 else 0

            feature_row = [
                _safe_number(record.daySpent),
                _safe_number(record.total),
                _safe_number(record.medicineCost),
                _safe_number(record.doctorFee),
                _safe_number(record.roomCharge),
                float(idx),
                float(appointments_count),
                float(days_since_previous),
            ]
            training_rows.append((patient_id, record, feature_row, label))
    return training_rows


def _heuristic_risk_score(feature_row):
    day_spent, total_bill, medicine_cost, doctor_fee, room_charge, prior_admissions, appointments_count, days_since_previous = feature_row
    score = 0.18
    score += min(day_spent / 20.0, 0.18)
    score += min(total_bill / 150000.0, 0.18)
    score += min(medicine_cost / 40000.0, 0.10)
    score += min(prior_admissions * 0.09, 0.24)
    score += min(appointments_count * 0.03, 0.12)
    if days_since_previous < 45:
        score += 0.18
    elif days_since_previous < 90:
        score += 0.08
    return max(0.05, min(score, 0.95))


def _risk_band(score):
    if score >= 0.7:
        return "High"
    if score >= 0.45:
        return "Moderate"
    return "Low"


def _risk_reasons(record, feature_row, score):
    reasons = []
    if _safe_number(record.daySpent) >= 7:
        reasons.append("long recent stay")
    if feature_row[5] >= 1:
        reasons.append("repeat admissions history")
    if feature_row[6] >= 2:
        reasons.append("frequent follow-up utilization")
    if feature_row[7] < 45:
        reasons.append("short interval since prior discharge")
    if _safe_number(record.total) >= 50000:
        reasons.append("high treatment intensity")
    if not reasons and score >= 0.45:
        reasons.append("overall utilization pattern")
    return reasons[:3]


def build_readmission_risk_report(limit=8):
    records = list(PatientDischargeDetails.objects.all().order_by("-releaseDate"))
    if not records:
        return {
            "patients": [],
            "model_notes": "Readmission risk will appear after discharge records are available.",
        }

    training_rows = _build_readmission_training_rows(records)
    X = [row[2] for row in training_rows]
    y = [row[3] for row in training_rows]
    class_balance = len(set(y))

    model = None
    if len(X) >= 6 and class_balance > 1:
        model = LogisticRegression(max_iter=1000, class_weight="balanced")
        model.fit(X, y)

    latest_by_patient = {}
    for row in training_rows:
        patient_id, record, feature_row, _ = row
        current = latest_by_patient.get(patient_id)
        if current is None or record.releaseDate > current[1].releaseDate:
            latest_by_patient[patient_id] = row

    ranked_patients = []
    for patient_id, record, feature_row, _ in latest_by_patient.values():
        if model is not None:
            score = float(model.predict_proba([feature_row])[0][1])
        else:
            score = _heuristic_risk_score(feature_row)
        reasons = _risk_reasons(record, feature_row, score)
        ranked_patients.append({
            "patient_id": patient_id,
            "patient_name": record.patientName,
            "release_date": record.releaseDate.isoformat() if record.releaseDate else "",
            "days_stayed": int(_safe_number(record.daySpent)),
            "risk_score": round(score, 3),
            "risk_percent": round(score * 100, 1),
            "risk_band": _risk_band(score),
            "recommended_action": "Prioritize post-discharge outreach within 48 hours." if score >= 0.7 else "Schedule follow-up and medication check." if score >= 0.45 else "Routine follow-up is reasonable.",
            "reasons": reasons,
        })

    ranked_patients.sort(key=lambda item: item["risk_score"], reverse=True)
    return {
        "patients": ranked_patients[:limit],
        "model_notes": "Risk score uses discharge history, prior utilization, and billing/stay intensity patterns.",
    }


def build_predictive_analytics_snapshot():
    occupancy = build_bed_occupancy_forecast()
    readmission = build_readmission_risk_report()
    high_risk_count = len([row for row in readmission["patients"] if row["risk_band"] == "High"])
    return {
        "occupancy": occupancy,
        "readmission": readmission,
        "summary": {
            "forecast_peak": max((row["occupied_beds"] for row in occupancy["forecast"]), default=0),
            "current_occupied": occupancy["current_occupied"],
            "capacity": occupancy["capacity"],
            "high_risk_readmissions": high_risk_count,
        }
    }
