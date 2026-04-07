from django import forms
from django.contrib.auth.models import User
from . import models



#for admin signup
class AdminSigupForm(forms.ModelForm):
    class Meta:
        model=User
        fields=['first_name','last_name','username','password']
        widgets = {
        'password': forms.PasswordInput()
        }


#for student related form
class DoctorUserForm(forms.ModelForm):
    class Meta:
        model=User
        fields=['first_name','last_name','username','password']
        widgets = {
        'password': forms.PasswordInput()
        }
class DoctorForm(forms.ModelForm):
    class Meta:
        model=models.Doctor
        fields=['address','mobile','department','status','profile_pic']



#for teacher related form
class PatientUserForm(forms.ModelForm):
    class Meta:
        model=User
        fields=['first_name','last_name','username','password']
        widgets = {
        'password': forms.PasswordInput()
        }
class PatientForm(forms.ModelForm):
    #this is the extrafield for linking patient and their assigend doctor
    #this will show dropdown __str__ method doctor model is shown on html so override it
    #to_field_name this will fetch corresponding value  user_id present in Doctor model and return it
    assignedDoctorId=forms.ModelChoiceField(queryset=models.Doctor.objects.all().filter(status=True),empty_label="Name and Department", to_field_name="user_id")
    class Meta:
        model=models.Patient
        fields=['address','mobile','status','symptoms','profile_pic']



class AppointmentForm(forms.ModelForm):
    doctorId=forms.ModelChoiceField(queryset=models.Doctor.objects.all().filter(status=True),empty_label="Doctor Name and Department", to_field_name="user_id")
    patientId=forms.ModelChoiceField(queryset=models.Patient.objects.all().filter(status=True),empty_label="Patient Name and Symptoms", to_field_name="user_id")

    class Meta:
        model=models.Appointment
        fields=['description','status']


class PatientAppointmentForm(forms.ModelForm):
    doctorId=forms.ModelChoiceField(queryset=models.Doctor.objects.all().filter(status=True),empty_label="Doctor Name and Department", to_field_name="user_id")

    class Meta:
        model=models.Appointment
        fields=['description','status']


class BedBookingForm(forms.Form):
    bed = forms.ModelChoiceField(
        queryset=models.Bed.objects.none(),
        empty_label="Select an available bed"
    )
    requested_days = forms.IntegerField(
        min_value=1,
        max_value=60,
        initial=3,
        help_text="Choose how many days you want to reserve the bed."
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['bed'].queryset = models.Bed.objects.filter(status='AVAILABLE').order_by('bed_number')


class AdminBedBookingForm(BedBookingForm):
    patient = forms.ModelChoiceField(
        queryset=models.Patient.objects.none(),
        empty_label="Select an admitted or pending patient"
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['patient'].queryset = models.Patient.objects.select_related('user').order_by('user__first_name', 'user__last_name')


#for contact us page
class ContactusForm(forms.Form):
    Name = forms.CharField(max_length=30)
    Email = forms.EmailField()
    Message = forms.CharField(max_length=500,widget=forms.Textarea(attrs={'rows': 3, 'cols': 30}))


#for blockchain configuration
class BlockchainConfigForm(forms.ModelForm):
    private_key = forms.CharField(
        widget=forms.PasswordInput(),
        required=False,
        help_text="Leave blank to keep existing private key"
    )
    
    class Meta:
        model = models.BlockchainConfig
        fields = ['network_name', 'rpc_url', 'contract_address', 'gas_limit', 'gas_price_gwei', 'is_active']
        widgets = {
            'network_name': forms.TextInput(attrs={'class': 'form-control'}),
            'rpc_url': forms.URLInput(attrs={'class': 'form-control'}),
            'contract_address': forms.TextInput(attrs={'class': 'form-control'}),
            'gas_limit': forms.NumberInput(attrs={'class': 'form-control'}),
            'gas_price_gwei': forms.NumberInput(attrs={'class': 'form-control'}),
        }


class SupportTicketForm(forms.ModelForm):
    class Meta:
        model = models.SupportTicket
        fields = ['title', 'description', 'priority']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Issue title'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Describe the issue in detail'}),
            'priority': forms.Select(attrs={'class': 'form-select'}),
        }


class EmergencyContactForm(forms.ModelForm):
    class Meta:
        model = models.EmergencyContact
        fields = ['name', 'relation', 'phone', 'is_primary']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Contact name'}),
            'relation': forms.Select(attrs={'class': 'form-select'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Phone number'}),
            'is_primary': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class EmergencyStatusUpdateForm(forms.ModelForm):
    class Meta:
        model = models.EmergencyAlert
        fields = ['status', 'notes']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Share a live update for the patient'}),
        }



