#!/usr/bin/env python
"""
Test script to verify the common logout functionality works correctly
"""

import os
import django
from django.test import TestCase, Client
from django.contrib.auth.models import User, Group
from django.urls import reverse

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hospitalmanagement.settings')
django.setup()

class CommonLogoutTest(TestCase):
    def setUp(self):
        """Set up test users for each role"""
        # Create groups
        self.admin_group, _ = Group.objects.get_or_create(name='ADMIN')
        self.doctor_group, _ = Group.objects.get_or_create(name='DOCTOR')
        self.patient_group, _ = Group.objects.get_or_create(name='PATIENT')
        
        # Create test users
        self.admin_user = User.objects.create_user(
            username='testadmin',
            password='testpass123'
        )
        self.admin_user.groups.add(self.admin_group)
        
        self.doctor_user = User.objects.create_user(
            username='testdoctor',
            password='testpass123'
        )
        self.doctor_user.groups.add(self.doctor_group)
        
        self.patient_user = User.objects.create_user(
            username='testpatient',
            password='testpass123'
        )
        self.patient_user.groups.add(self.patient_group)
        
        self.client = Client()
    
    def test_admin_logout(self):
        """Test logout functionality for admin user"""
        # Login as admin
        login_success = self.client.login(username='testadmin', password='testpass123')
        self.assertTrue(login_success)
        
        # Verify user is logged in
        response = self.client.get('/admin-dashboard')
        self.assertEqual(response.status_code, 200)
        
        # Test logout
        response = self.client.get('/logout/')
        self.assertEqual(response.status_code, 302)  # Should redirect
        self.assertEqual(response.url, '/')  # Should redirect to home
        
        # Verify user is logged out
        response = self.client.get('/admin-dashboard')
        self.assertEqual(response.status_code, 302)  # Should redirect to login
    
    def test_doctor_logout(self):
        """Test logout functionality for doctor user"""
        # Login as doctor
        login_success = self.client.login(username='testdoctor', password='testpass123')
        self.assertTrue(login_success)
        
        # Test logout
        response = self.client.get('/logout/')
        self.assertEqual(response.status_code, 302)  # Should redirect
        self.assertEqual(response.url, '/')  # Should redirect to home
    
    def test_patient_logout(self):
        """Test logout functionality for patient user"""
        # Login as patient
        login_success = self.client.login(username='testpatient', password='testpass123')
        self.assertTrue(login_success)
        
        # Test logout
        response = self.client.get('/logout/')
        self.assertEqual(response.status_code, 302)  # Should redirect
        self.assertEqual(response.url, '/')  # Should redirect to home
    
    def test_logout_url_name(self):
        """Test that the logout URL name resolves correctly"""
        from django.urls import reverse
        logout_url = reverse('logout')
        self.assertEqual(logout_url, '/logout/')
    
    def test_unauthenticated_logout(self):
        """Test logout behavior when user is not authenticated"""
        response = self.client.get('/logout/')
        self.assertEqual(response.status_code, 302)  # Should redirect
        self.assertEqual(response.url, '/')  # Should redirect to home


if __name__ == '__main__':
    import unittest
    
    # Run the tests
    suite = unittest.TestLoader().loadTestsFromTestCase(CommonLogoutTest)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Print results
    if result.wasSuccessful():
        print("\n✅ All logout tests passed!")
    else:
        print(f"\n❌ {len(result.failures)} test(s) failed")
        for failure in result.failures:
            print(f"FAILED: {failure[0]}")
            print(failure[1])