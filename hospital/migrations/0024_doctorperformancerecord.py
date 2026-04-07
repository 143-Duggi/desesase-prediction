from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('hospital', '0023_bed'),
    ]

    operations = [
        migrations.CreateModel(
            name='DoctorPerformanceRecord',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('appointment_date', models.DateField()),
                ('completed_at', models.DateTimeField(auto_now_add=True)),
                ('treatment_minutes', models.PositiveIntegerField()),
                ('doctor_diagnosis', models.CharField(max_length=120)),
                ('ai_prediction', models.CharField(blank=True, max_length=120)),
                ('diagnosis_matches_ai', models.BooleanField(blank=True, null=True)),
                ('patient_symptoms', models.CharField(blank=True, max_length=255)),
                ('appointment', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='performance_record', to='hospital.appointment')),
                ('doctor', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='performance_records', to='hospital.doctor')),
                ('patient', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='performance_records', to='hospital.patient')),
            ],
            options={
                'ordering': ['-completed_at'],
            },
        ),
        migrations.AddIndex(
            model_name='doctorperformancerecord',
            index=models.Index(fields=['doctor', 'appointment_date'], name='hospital_do_doctor__3ccbb4_idx'),
        ),
        migrations.AddIndex(
            model_name='doctorperformancerecord',
            index=models.Index(fields=['completed_at'], name='hospital_do_complete_865163_idx'),
        ),
        migrations.AddIndex(
            model_name='doctorperformancerecord',
            index=models.Index(fields=['diagnosis_matches_ai'], name='hospital_do_diagnos_bcbb2a_idx'),
        ),
    ]
