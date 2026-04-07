# Common Logout Implementation

## Overview
A unified logout functionality has been implemented for all user types (Admin, Doctor, Patient) in the Hospital Management System.

## Features

### 1. Single Logout Endpoint
- **URL**: `/logout/`
- **URL Name**: `logout`
- **Method**: Any (GET/POST)
- **Access**: Available to all authenticated users

### 2. Common Functionality
- **User Type Detection**: Automatically detects whether the user is an Admin, Doctor, or Patient
- **Activity Logging**: Logs logout activities using the HybridLogger system
- **Session Management**: Properly clears Django sessions
- **Redirect**: Redirects all users to the home page after logout
- **User Feedback**: Shows success message after logout

### 3. Security Features
- **IP Address Logging**: Records the IP address of the logout request
- **Error Handling**: Continues with logout even if logging fails
- **Session Cleanup**: Properly clears all session data

## Implementation Details

### View Function
```python
def common_logout_view(request):
    """
    Common logout view for all user types (admin, doctor, patient)
    Logs the logout activity and redirects to home page
    """
    if request.user.is_authenticated:
        user = request.user
        username = user.username
        
        # Determine user type for logging
        user_type = "Unknown"
        if is_admin(user):
            user_type = "Admin"
        elif is_doctor(user):
            user_type = "Doctor"
        elif is_patient(user):
            user_type = "Patient"
        
        # Log the logout activity
        try:
            logger.log_activity(
                user=user,
                action="LOGOUT",
                details=f"{user_type} user '{username}' logged out successfully",
                ip_address=request.META.get('REMOTE_ADDR', 'Unknown')
            )
        except Exception as e:
            # Continue with logout even if logging fails
            print(f"Warning: Failed to log logout activity: {e}")
        
        # Perform logout
        logout(request)
        
        # Add success message for user feedback
        from django.contrib import messages
        messages.success(request, f'You have been successfully logged out.')
    
    # Redirect to home page
    return redirect('/')
```

### URL Configuration
```python
path('logout/', views.common_logout_view, name='logout'),
```

## Template Usage

### Correct Usage (Recommended)
```html
<a href="{% url 'logout' %}" class="logout-btn">
    <i class="fas fa-sign-out-alt"></i>
    Logout
</a>
```

### Templates Updated
The following templates have been updated to use the proper Django URL tag:
- `templates/hospital/admin_base.html`
- `templates/hospital/doctor_base.html`
- `templates/hospital/patient_base.html`
- `templates/hospital/doctor_wait_for_approval.html`
- `templates/hospital/patient_wait_for_approval.html`

## Benefits

1. **Consistency**: Single logout implementation for all user types
2. **Maintainability**: Centralized logout logic makes it easier to update
3. **Security**: Proper session cleanup and activity logging
4. **User Experience**: Consistent behavior across all user interfaces
5. **Audit Trail**: All logout activities are logged for security purposes

## Testing

To test the logout functionality:
1. Login as any user type (Admin, Doctor, or Patient)
2. Click the logout button/link
3. Verify you are redirected to the home page
4. Verify the logout activity is logged in the system
5. Attempt to access protected pages to confirm session is cleared

## Backward Compatibility

The implementation maintains backward compatibility with existing templates that may use hardcoded `/logout` URLs, but it's recommended to update them to use the Django URL tag for better maintainability.