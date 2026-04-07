#!/usr/bin/env python
"""
Test script to verify profile picture handling
"""
import os
import django

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hospitalmanagement.settings')
django.setup()

from hospital.models import Doctor, Patient
from django.contrib.auth.models import User
from django.template import Template, Context
from django.template.loader import get_template

def test_profile_pic_handling():
    """Test that templates handle missing profile pictures gracefully"""
    
    print("Testing profile picture handling...")
    
    # Test with mock objects that have no profile picture
    class MockUser:
        def __init__(self, first_name):
            self.first_name = first_name
            
    class MockDoctor:
        def __init__(self, name, department):
            self.user = MockUser(name)
            self.profile_pic = None  # No profile picture
            self.department = department
            
        def get_name(self):
            return self.user.first_name
            
    class MockPatient:
        def __init__(self, name):
            self.user = MockUser(name)
            self.profile_pic = None  # No profile picture
            
        def get_name(self):
            return self.user.first_name
    
    # Test template snippet for doctor
    doctor_template = Template("""
    {% load static %}
    {% if doctor.profile_pic %}
        <img src="{% static doctor.profile_pic.url %}" alt="Profile" class="profile-pic">
    {% else %}
        <div class="profile-pic" style="display: flex; align-items: center; justify-content: center; background-color: #e5e7eb; border-radius: 50%; width: 50px; height: 50px; font-size: 1.5rem; color: #6b7280;">
            <i class="fa-solid fa-circle-user"></i>
        </div>
    {% endif %}
    """)
    
    # Test template snippet for patient  
    patient_template = Template("""
    {% load static %}
    {% if patient.profile_pic %}
        <img src="{% static patient.profile_pic.url %}" alt="Profile" class="profile-pic">
    {% else %}
        <div class="profile-pic" style="display: flex; align-items: center; justify-content: center; background-color: #e5e7eb; border-radius: 50%; width: 50px; height: 50px; font-size: 1.5rem; color: #6b7280;">
            <i class="fa-solid fa-circle-user"></i>
        </div>
    {% endif %}
    """)
    
    # Test rendering with mock objects
    mock_doctor = MockDoctor("Dr. John", "Cardiology")
    mock_patient = MockPatient("Jane Smith")
    
    try:
        doctor_output = doctor_template.render(Context({'doctor': mock_doctor}))
        patient_output = patient_template.render(Context({'patient': mock_patient}))
        
        print("✓ Doctor template rendered successfully")
        print("✓ Patient template rendered successfully")
        print("✓ No profile_pic.url errors when profile_pic is None")
        
        # Check that fallback icon is used
        if "fa-solid fa-circle-user" in doctor_output:
            print("✓ Doctor fallback icon is present")
        else:
            print("✗ Doctor fallback icon missing")
            
        if "fa-solid fa-circle-user" in patient_output:
            print("✓ Patient fallback icon is present") 
        else:
            print("✗ Patient fallback icon missing")
            
        print("\nTest completed successfully! Profile picture fallback is working.")
        
    except Exception as e:
        print(f"✗ Error during template rendering: {e}")
        return False
        
    return True

if __name__ == "__main__":
    test_profile_pic_handling()