from datetime import date


def _clean(value, fallback="Not available"):
    if value in (None, "", [], (), {}):
        return fallback
    return value


def generate_medical_report(patient_data):
    patient_name = _clean(patient_data.get("patient_name"))
    current_status = "Admitted" if patient_data.get("is_admitted") else "Under observation"
    if patient_data.get("last_discharge_date"):
        current_status = "Recently discharged"

    summary_lines = [
        f"{patient_name} is currently marked as {current_status.lower()}.",
        f"Primary symptoms recorded: {_clean(patient_data.get('symptoms'))}.",
        f"Assigned doctor: {_clean(patient_data.get('doctor_name'))} ({_clean(patient_data.get('doctor_department'))}).",
    ]

    if patient_data.get("current_bed"):
        summary_lines.append(
            f"Current bed reservation: {patient_data['current_bed']} from {_clean(patient_data.get('bed_from'))} to {_clean(patient_data.get('bed_until'))}."
        )

    if patient_data.get("next_appointment"):
        summary_lines.append(f"Next scheduled appointment is on {_clean(patient_data.get('next_appointment'))}.")

    if patient_data.get("last_discharge_date"):
        summary_lines.append(
            f"Most recent discharge was on {_clean(patient_data.get('last_discharge_date'))} after {_clean(patient_data.get('last_stay_days'))} day(s) of stay."
        )

    sections = [
        {
            "title": "Patient Overview",
            "items": [
                ("Patient Name", patient_name),
                ("Current Status", current_status),
                ("Symptoms", _clean(patient_data.get("symptoms"))),
                ("Admit Date", _clean(patient_data.get("admit_date"))),
            ],
        },
        {
            "title": "Care Team",
            "items": [
                ("Assigned Doctor", _clean(patient_data.get("doctor_name"))),
                ("Department", _clean(patient_data.get("doctor_department"))),
                ("Doctor Contact", _clean(patient_data.get("doctor_mobile"))),
                ("Doctor Address", _clean(patient_data.get("doctor_address"))),
            ],
        },
        {
            "title": "Bed And Visit Details",
            "items": [
                ("Current Bed", _clean(patient_data.get("current_bed"))),
                ("Booked From", _clean(patient_data.get("bed_from"))),
                ("Booked Until", _clean(patient_data.get("bed_until"))),
                ("Upcoming Appointment", _clean(patient_data.get("next_appointment"))),
                ("Total Approved Appointments", _clean(patient_data.get("appointment_count"), 0)),
            ],
        },
        {
            "title": "Discharge Snapshot",
            "items": [
                ("Last Discharge Date", _clean(patient_data.get("last_discharge_date"))),
                ("Days Stayed", _clean(patient_data.get("last_stay_days"))),
                ("Recent Bill Total", _clean(patient_data.get("last_bill_total"))),
            ],
        },
    ]

    recommendations = [
        "Continue scheduled follow-up with the assigned doctor.",
        "Keep symptoms updated in the portal before appointments.",
        "Review bed booking duration and notify the hospital desk for any extension needs.",
    ]

    if patient_data.get("last_discharge_date"):
        recommendations.insert(0, "Carry the discharge summary and medication plan for the next follow-up visit.")

    return {
        "title": "Smart Medical Report",
        "generated_on": date.today().isoformat(),
        "patient_name": patient_name,
        "summary": " ".join(summary_lines),
        "sections": sections,
        "recommendations": recommendations,
    }
