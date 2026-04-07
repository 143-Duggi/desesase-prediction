from collections import defaultdict

from django.utils import timezone

from ..logging_service import HybridLogger
from ..models import ActivityLog, Doctor, DoctorPerformanceRecord


def _normalize_text(value):
    return (value or "").strip().lower()


def _calculate_accuracy(records):
    eligible = [record for record in records if record.diagnosis_matches_ai is not None]
    if not eligible:
        return None
    matches = len([record for record in eligible if record.diagnosis_matches_ai])
    return round((matches / len(eligible)) * 100, 1)


def _get_recent_prediction_for_patient(patient):
    if not patient or not patient.user_id:
        return ""
    log = ActivityLog.objects.filter(
        user_id=patient.user_id,
        log_type='PATIENT_ACTION',
        action_category='PREDICTION',
    ).order_by('-timestamp').first()
    if not log:
        return ""
    return (log.metadata or {}).get('predicted_disease', '')


def record_doctor_performance(appointment, doctor, patient, doctor_diagnosis, treatment_minutes, request=None):
    ai_prediction = _get_recent_prediction_for_patient(patient)
    normalized_doctor = _normalize_text(doctor_diagnosis)
    normalized_ai = _normalize_text(ai_prediction)
    diagnosis_matches_ai = None
    if normalized_doctor and normalized_ai:
        diagnosis_matches_ai = normalized_doctor == normalized_ai

    record, _ = DoctorPerformanceRecord.objects.update_or_create(
        appointment=appointment,
        defaults={
            'doctor': doctor,
            'patient': patient,
            'appointment_date': appointment.appointmentDate,
            'treatment_minutes': treatment_minutes,
            'doctor_diagnosis': doctor_diagnosis.strip(),
            'ai_prediction': ai_prediction,
            'diagnosis_matches_ai': diagnosis_matches_ai,
            'patient_symptoms': patient.symptoms if patient else "",
        },
    )

    HybridLogger.log_activity(
        user=request.user if request and getattr(request, 'user', None) and request.user.is_authenticated else None,
        log_type='DOCTOR_ACTION',
        action_category='UPDATE',
        action_description='Doctor performance updated after appointment completion',
        request=request,
        target_model='DoctorPerformanceRecord',
        target_id=record.id,
        metadata={
            'doctor_id': doctor.id,
            'appointment_id': appointment.id,
            'patient_id': patient.id if patient else None,
            'doctor_diagnosis': record.doctor_diagnosis,
            'ai_prediction': record.ai_prediction,
            'diagnosis_matches_ai': record.diagnosis_matches_ai,
            'treatment_minutes': record.treatment_minutes,
        }
    )
    return record


def build_admin_doctor_performance_snapshot(limit=8):
    today = timezone.localdate()
    records = list(
        DoctorPerformanceRecord.objects.select_related('doctor__user', 'patient__user').order_by('-completed_at')
    )
    doctors = list(Doctor.objects.select_related('user').filter(status=True))

    by_doctor = defaultdict(list)
    for record in records:
        by_doctor[record.doctor_id].append(record)

    doctor_rows = []
    for doctor in doctors:
        doctor_records = by_doctor.get(doctor.id, [])
        per_day = defaultdict(int)
        for record in doctor_records:
            per_day[record.appointment_date] += 1
        avg_patients_per_day = round(sum(per_day.values()) / len(per_day), 1) if per_day else 0.0
        handled_today = len([record for record in doctor_records if record.appointment_date == today])
        avg_treatment_time = round(sum(record.treatment_minutes for record in doctor_records) / len(doctor_records), 1) if doctor_records else 0.0

        doctor_rows.append({
            'doctor_id': doctor.id,
            'doctor_name': doctor.get_name,
            'department': doctor.department,
            'patients_today': handled_today,
            'patients_per_day': avg_patients_per_day,
            'diagnosis_accuracy': _calculate_accuracy(doctor_records),
            'avg_treatment_time': avg_treatment_time,
            'completed_cases': len(doctor_records),
        })

    doctor_rows.sort(
        key=lambda item: (
            item['patients_today'],
            item['diagnosis_accuracy'] if item['diagnosis_accuracy'] is not None else -1,
            item['completed_cases'],
        ),
        reverse=True
    )
    total_cases = len(records)
    overall_avg_time = round(sum(record.treatment_minutes for record in records) / total_cases, 1) if records else 0.0
    accuracy_values = [
        item['diagnosis_accuracy']
        for item in doctor_rows
        if item['diagnosis_accuracy'] is not None
    ]
    return {
        'summary': {
            'completed_today': len([record for record in records if record.appointment_date == today]),
            'avg_accuracy': round(sum(accuracy_values) / len(accuracy_values), 1) if accuracy_values else None,
            'avg_treatment_time': overall_avg_time,
        },
        'doctors': doctor_rows[:limit],
        'model_notes': 'Metrics are computed from completed appointments, treatment minutes, and recent AI prediction alignment.',
    }


def build_doctor_performance_snapshot(doctor_user_id):
    today = timezone.localdate()
    doctor = Doctor.objects.select_related('user').filter(user_id=doctor_user_id).first()
    if not doctor:
        return {
            'patients_today': 0,
            'accuracy': 0.0,
            'avg_treatment_time': 0.0,
            'completed_cases': 0,
        }

    records = list(DoctorPerformanceRecord.objects.filter(doctor=doctor).order_by('-completed_at'))
    return {
        'patients_today': len([record for record in records if record.appointment_date == today]),
        'accuracy': _calculate_accuracy(records),
        'avg_treatment_time': round(sum(record.treatment_minutes for record in records) / len(records), 1) if records else 0.0,
        'completed_cases': len(records),
    }
