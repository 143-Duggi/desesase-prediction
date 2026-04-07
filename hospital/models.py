from django.db import models
from django.contrib.auth.models import User
departments=[('Cardiologist','Cardiologist'),
('Dermatologists','Dermatologists'),
('Emergency Medicine Specialists','Emergency Medicine Specialists'),
('Allergists/Immunologists','Allergists/Immunologists'),
('Anesthesiologists','Anesthesiologists'),
('Colon and Rectal Surgeons','Colon and Rectal Surgeons')
]
class Doctor(models.Model):
    user=models.OneToOneField(User,on_delete=models.CASCADE)
    profile_pic= models.ImageField(upload_to='profile_pic/DoctorProfilePic/',null=True,blank=True)
    address = models.CharField(max_length=40)
    mobile = models.CharField(max_length=20,null=True)
    department= models.CharField(max_length=50,choices=departments,default='Cardiologist')
    status=models.BooleanField(default=False)
    @property
    def get_name(self):
        return self.user.first_name+" "+self.user.last_name
    @property
    def get_id(self):
        return self.user.id
    def __str__(self):
        return "{} ({})".format(self.user.first_name,self.department)



class Patient(models.Model):
    user=models.OneToOneField(User,on_delete=models.CASCADE)
    profile_pic= models.ImageField(upload_to='profile_pic/PatientProfilePic/',null=True,blank=True)
    address = models.CharField(max_length=40)
    mobile = models.CharField(max_length=20,null=False)
    symptoms = models.CharField(max_length=100,null=False)
    assignedDoctorId = models.PositiveIntegerField(null=True)
    admitDate=models.DateField(auto_now=True)
    status=models.BooleanField(default=False)
    @property
    def get_name(self):
        return self.user.first_name+" "+self.user.last_name
    @property
    def get_id(self):
        return self.user.id
    def __str__(self):
        return self.user.first_name+" ("+self.symptoms+")"


class Bed(models.Model):
    BED_STATUS = [
        ('AVAILABLE', 'Available'),
        ('BOOKED', 'Booked'),
    ]

    bed_number = models.CharField(max_length=20, unique=True)
    ward_name = models.CharField(max_length=50, default='General Ward')
    status = models.CharField(max_length=15, choices=BED_STATUS, default='AVAILABLE')
    current_patient = models.ForeignKey('Patient', null=True, blank=True, on_delete=models.SET_NULL, related_name='bed_assignments')
    booked_from = models.DateField(null=True, blank=True)
    booked_until = models.DateField(null=True, blank=True)
    requested_days = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['bed_number']

    def __str__(self):
        return f"{self.bed_number} ({self.get_status_display()})"


class Appointment(models.Model):
    patientId=models.PositiveIntegerField(null=True)
    doctorId=models.PositiveIntegerField(null=True)
    patientName=models.CharField(max_length=40,null=True)
    doctorName=models.CharField(max_length=40,null=True)
    appointmentDate=models.DateField(auto_now=True)
    description=models.TextField(max_length=500)
    diagnosis=models.CharField(max_length=120, blank=True)
    prescription=models.TextField(blank=True)
    consultation_notes=models.TextField(blank=True)
    status=models.BooleanField(default=False)


class DoctorPerformanceRecord(models.Model):
    appointment = models.OneToOneField('Appointment', on_delete=models.CASCADE, related_name='performance_record')
    doctor = models.ForeignKey('Doctor', on_delete=models.CASCADE, related_name='performance_records')
    patient = models.ForeignKey('Patient', null=True, blank=True, on_delete=models.SET_NULL, related_name='performance_records')
    appointment_date = models.DateField()
    completed_at = models.DateTimeField(auto_now_add=True)
    treatment_minutes = models.PositiveIntegerField()
    doctor_diagnosis = models.CharField(max_length=120)
    ai_prediction = models.CharField(max_length=120, blank=True)
    diagnosis_matches_ai = models.BooleanField(null=True, blank=True)
    patient_symptoms = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['-completed_at']
        indexes = [
            models.Index(fields=['doctor', 'appointment_date']),
            models.Index(fields=['completed_at']),
            models.Index(fields=['diagnosis_matches_ai']),
        ]

    def __str__(self):
        return f"{self.doctor.get_name} - {self.appointment.patientName}"



class PatientDischargeDetails(models.Model):
    patientId=models.PositiveIntegerField(null=True)
    patientName=models.CharField(max_length=40)
    assignedDoctorName=models.CharField(max_length=40)
    address = models.CharField(max_length=40)
    mobile = models.CharField(max_length=20,null=True)
    symptoms = models.CharField(max_length=100,null=True)

    admitDate=models.DateField(null=False)
    releaseDate=models.DateField(null=False)
    daySpent=models.PositiveIntegerField(null=False)

    roomCharge=models.PositiveIntegerField(null=False)
    medicineCost=models.PositiveIntegerField(null=False)
    doctorFee=models.PositiveIntegerField(null=False)
    OtherCharge=models.PositiveIntegerField(null=False)
    total=models.PositiveIntegerField(null=False)


class UserOTP(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='otp')
    secret = models.CharField(max_length=64)
    enabled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"UserOTP(user={self.user.username}, enabled={self.enabled})"


# Hybrid Logging Models
class ActivityLog(models.Model):
    LOG_TYPES = [
        ('ADMIN_LOGIN', 'Admin Login'),
        ('ADMIN_ACTION', 'Admin Action'),
        ('DOCTOR_ACTION', 'Doctor Action'),
        ('PATIENT_ACTION', 'Patient Action'),
        ('SYSTEM_ACTION', 'System Action'),
    ]
    
    ACTION_CATEGORIES = [
        ('LOGIN', 'Login'),
        ('LOGOUT', 'Logout'),
        ('CREATE', 'Create'),
        ('UPDATE', 'Update'),
        ('DELETE', 'Delete'),
        ('VIEW', 'View'),
        ('APPROVE', 'Approve'),
        ('REJECT', 'Reject'),
        ('DISCHARGE', 'Discharge'),
        ('APPOINTMENT', 'Appointment'),
        ('PREDICTION', 'Disease Prediction'),
        ('IMAGE_ANALYSIS', 'Medical Image Analysis'),
    ]
    
    log_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    log_type = models.CharField(max_length=20, choices=LOG_TYPES)
    action_category = models.CharField(max_length=20, choices=ACTION_CATEGORIES)
    action_description = models.TextField()
    target_model = models.CharField(max_length=50, null=True, blank=True)  # Model affected
    target_id = models.PositiveIntegerField(null=True, blank=True)  # ID of affected object
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    session_key = models.CharField(max_length=40, null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    metadata = models.JSONField(default=dict, blank=True)  # Additional context data
    
    # Integrity fields
    log_hash = models.CharField(max_length=64, null=True, blank=True)  # SHA256 of log content
    is_verified = models.BooleanField(default=False)
    blockchain_tx_hash = models.CharField(max_length=66, null=True, blank=True)  # Ethereum tx hash
    merkle_root = models.CharField(max_length=64, null=True, blank=True)
    batch = models.ForeignKey('LogBatch', on_delete=models.SET_NULL, null=True, blank=True, related_name='logs')
    
    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['user', 'timestamp']),
            models.Index(fields=['log_type', 'timestamp']),
            models.Index(fields=['action_category', 'timestamp']),
            models.Index(fields=['is_verified']),
        ]
    
    def __str__(self):
        username = self.user.username if self.user else 'Anonymous'
        return f"{self.log_type} - {username} - {self.action_description[:50]}"


class LogBatch(models.Model):
    """Represents a batch of logs that have been hashed and submitted to blockchain"""
    batch_id = models.AutoField(primary_key=True)
    start_log_id = models.PositiveIntegerField()
    end_log_id = models.PositiveIntegerField()
    merkle_root = models.CharField(max_length=64)
    blockchain_tx_hash = models.CharField(max_length=66, null=True, blank=True)
    block_number = models.PositiveIntegerField(null=True, blank=True)
    gas_used = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    verification_status = models.CharField(
        max_length=20,
        choices=[
            ('PENDING', 'Pending'),
            ('CONFIRMED', 'Confirmed'),
            ('FAILED', 'Failed'),
            ('INSUFFICIENT_FUNDS', 'Insufficient Funds'),
            ('NETWORK_ERROR', 'Network Error'),
            ('CONTRACT_ERROR', 'Contract Error'),
        ],
        default='PENDING'
    )
    error_message = models.TextField(null=True, blank=True, help_text="Error details if submission failed")
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"LogBatch {self.batch_id} (Logs {self.start_log_id}-{self.end_log_id})"
    
    def get_log_count(self):
        """Return the number of logs in this batch"""
        return self.end_log_id - self.start_log_id + 1


class BlockchainConfig(models.Model):
    """Configuration for blockchain integration"""
    network_name = models.CharField(max_length=50, default='Polygon Amoy')
    rpc_url = models.URLField()
    contract_address = models.CharField(max_length=42)  # Ethereum address
    private_key_encrypted = models.TextField()  # Encrypted private key
    gas_limit = models.PositiveIntegerField(default=100000)
    gas_price_gwei = models.PositiveIntegerField(default=20)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Blockchain Configuration'
        verbose_name_plural = 'Blockchain Configurations'
    
    def __str__(self):
        return f"{self.network_name} Config"


class SupportTicket(models.Model):
    STATUS_CHOICES = [
        ('Open', 'Open'),
        ('In Progress', 'In Progress'),
        ('Closed', 'Closed'),
    ]

    PRIORITY_CHOICES = [
        ('Low', 'Low'),
        ('Medium', 'Medium'),
        ('High', 'High'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='support_tickets')
    title = models.CharField(max_length=200)
    description = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Open')
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='Medium')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.status})"


class EmergencyContact(models.Model):
    RELATION_CHOICES = [
        ('Family', 'Family'),
        ('Friend', 'Friend'),
        ('Caregiver', 'Caregiver'),
        ('Other', 'Other'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='emergency_contacts')
    name = models.CharField(max_length=120)
    relation = models.CharField(max_length=20, choices=RELATION_CHOICES, default='Family')
    phone = models.CharField(max_length=20)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_primary', 'name']

    def __str__(self):
        return f"{self.name} - {self.phone}"


class EmergencyAlert(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Doctor Assigned', 'Doctor Assigned'),
        ('Ambulance On The Way', 'Ambulance On The Way'),
        ('Resolved', 'Resolved'),
    ]

    TRIGGER_CHOICES = [
        ('Manual SOS', 'Manual SOS'),
        ('AI Vital Monitor', 'AI Vital Monitor'),
        ('Voice Trigger', 'Voice Trigger'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='emergency_alerts')
    assigned_doctor = models.ForeignKey(
        'Doctor',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='emergency_alerts',
    )
    location = models.CharField(max_length=255, default='Auto-detected')
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    nearest_hospital = models.CharField(max_length=150, blank=True)
    distance_km = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    emergency_contact_name = models.CharField(max_length=120, blank=True)
    emergency_contact_phone = models.CharField(max_length=20, blank=True)
    trigger_source = models.CharField(max_length=30, choices=TRIGGER_CHOICES, default='Manual SOS')
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Pending')
    notes = models.TextField(blank=True)
    vitals_snapshot = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"EmergencyAlert #{self.pk} - {self.user.username} ({self.status})"

