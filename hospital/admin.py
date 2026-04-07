from django.contrib import admin
from django.urls import path
from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import JsonResponse
from django.utils.html import format_html
from datetime import datetime
from .models import (
    Doctor, Patient, Appointment, PatientDischargeDetails,
    ActivityLog, LogBatch, BlockchainConfig, Bed, SupportTicket,
    EmergencyAlert, EmergencyContact
)
from .blockchain_service import BlockchainService, BlockchainConfigManager
from .logging_service import HybridLogger
import json


class DoctorAdmin(admin.ModelAdmin):
    pass


class PatientAdmin(admin.ModelAdmin):
    pass


class AppointmentAdmin(admin.ModelAdmin):
    pass


class PatientDischargeDetailsAdmin(admin.ModelAdmin):
    pass


class BedAdmin(admin.ModelAdmin):
    list_display = ['bed_number', 'ward_name', 'status', 'current_patient', 'booked_until']
    list_filter = ['status', 'ward_name']
    search_fields = ['bed_number', 'ward_name', 'current_patient__user__first_name', 'current_patient__user__last_name']


class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ['log_id', 'user', 'action_description', 'timestamp', 'ip_address', 'batch_status']
    list_filter = ['log_type', 'timestamp', 'is_verified']
    search_fields = ['user__username', 'action_description', 'action_category']
    readonly_fields = ['log_id', 'user', 'timestamp', 'ip_address', 'metadata', 'log_hash', 'merkle_root']
    ordering = ['-timestamp']
    
    def batch_status(self, obj):
        if obj.blockchain_tx_hash:
            return format_html(
                '<span style="color: green;">✓ On Blockchain</span>'
            )
        else:
            return format_html(
                '<span style="color: orange;">⏳ Pending</span>'
            )
    
    batch_status.short_description = 'Blockchain Status'


class LogBatchAdmin(admin.ModelAdmin):
    list_display = ['batch_id', 'created_at', 'log_count', 'blockchain_status', 'view_details']
    list_filter = ['created_at', 'verification_status']
    readonly_fields = [
        'batch_id', 'merkle_root', 'created_at', 'blockchain_tx_hash', 
        'verification_status', 'verified_at', 'error_message'
    ]
    actions = ['retry_blockchain_submission']
    
    def log_count(self, obj):
        return obj.end_log_id - obj.start_log_id + 1
    
    log_count.short_description = 'Number of Logs'
    
    def blockchain_status(self, obj):
        if obj.verification_status == 'CONFIRMED':
            return format_html(
                '<span style="color: green;">✓ Confirmed</span>'
            )
        elif obj.verification_status == 'INSUFFICIENT_FUNDS':
            return format_html(
                '<span style="color: red;">💰 Insufficient MATIC</span><br>'
                '<small><a href="https://faucet.polygon.technology/" target="_blank">Get testnet MATIC →</a></small>'
            )
        elif obj.verification_status == 'NETWORK_ERROR':
            return format_html(
                '<span style="color: orange;">🌐 Network Error</span>'
            )
        elif obj.verification_status == 'CONTRACT_ERROR':
            return format_html(
                '<span style="color: red;">📄 Contract Error</span>'
            )
        elif obj.verification_status == 'FAILED':
            return format_html(
                '<span style="color: red;">❌ Failed</span>'
            )
        elif obj.blockchain_tx_hash:
            return format_html(
                '<span style="color: orange;">⏳ Pending Confirmation</span>'
            )
        else:
            return format_html(
                '<span style="color: gray;">⏸️ Pending Submission</span>'
            )
    
    blockchain_status.short_description = 'Blockchain Status'
    
    def view_details(self, obj):
        actions = []
        
        # View logs link
        actions.append(f'<a href="/admin/hospital/logbatch/{obj.batch_id}/change/">View Details</a>')
        
        # Retry button for failed submissions
        if obj.verification_status in ['INSUFFICIENT_FUNDS', 'NETWORK_ERROR', 'CONTRACT_ERROR', 'FAILED']:
            actions.append(f'<a href="/admin/hospital/logbatch/{obj.batch_id}/retry/" class="button" style="margin-left: 5px;">🔄 Retry</a>')
        
        # Blockchain explorer link for confirmed transactions
        if obj.blockchain_tx_hash and obj.verification_status == 'CONFIRMED':
            actions.append(f'<a href="https://amoy.polygonscan.com/tx/{obj.blockchain_tx_hash}" target="_blank" style="margin-left: 5px;">🔗 View on Blockchain</a>')
        
        return format_html(' | '.join(actions))
    
    view_details.short_description = 'Actions'
    
    def retry_blockchain_submission(self, request, queryset):
        """Admin action to retry failed blockchain submissions"""
        retried_count = 0
        for batch in queryset:
            if batch.verification_status in ['INSUFFICIENT_FUNDS', 'NETWORK_ERROR', 'CONTRACT_ERROR', 'FAILED']:
                try:
                    from .blockchain_service import BlockchainService, InsufficientFundsError, NetworkError, ContractError
                    service = BlockchainService()
                    tx_hash = service.submit_log_hash(batch.merkle_root)
                    
                    batch.blockchain_tx_hash = tx_hash
                    batch.verification_status = 'CONFIRMED'
                    batch.error_message = None
                    batch.save()
                    retried_count += 1
                    
                except InsufficientFundsError as e:
                    batch.verification_status = 'INSUFFICIENT_FUNDS'
                    batch.error_message = str(e)
                    batch.save()
                    
                except NetworkError as e:
                    batch.verification_status = 'NETWORK_ERROR'
                    batch.error_message = str(e)
                    batch.save()
                    
                except ContractError as e:
                    batch.verification_status = 'CONTRACT_ERROR'
                    batch.error_message = str(e)
                    batch.save()
                    
                except Exception as e:
                    batch.verification_status = 'FAILED'
                    batch.error_message = str(e)
                    batch.save()
        
        if retried_count > 0:
            self.message_user(request, f'Successfully retried {retried_count} batch(es).')
        else:
            self.message_user(request, 'No batches were retried. Check that they are in a retryable state.')
    
    retry_blockchain_submission.short_description = "Retry blockchain submission for selected batches"


class BlockchainConfigAdmin(admin.ModelAdmin):
    list_display = ['network_name', 'is_active', 'contract_address', 'test_connection_button']
    list_filter = ['is_active', 'network_name']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Network Configuration', {
            'fields': ('network_name', 'rpc_url', 'chain_id', 'is_active')
        }),
        ('Contract Configuration', {
            'fields': ('contract_address', 'gas_limit')
        }),
        ('Security', {
            'fields': ('private_key_encrypted',),
            'description': 'Private key is encrypted when stored'
        }),
        ('Connection Test', {
            'fields': ('test_connection_result',),
            'classes': ('collapse',)
        })
    )
    
    def test_connection_button(self, obj):
        return format_html(
            '<a class="button" href="{}">Test Connection</a>',
            f'/admin/hospital/blockchainconfig/{obj.id}/test-connection/'
        )
    
    test_connection_button.short_description = 'Connection Test'
    test_connection_button.allow_tags = True
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                '<int:config_id>/test-connection/',
                self.admin_site.admin_view(self.test_connection_view),
                name='test-blockchain-connection'
            ),
        ]
        return custom_urls + urls
    
    def test_connection_view(self, request, config_id):
        config = BlockchainConfig.objects.get(id=config_id)
        result = BlockchainConfigManager.test_connection(config)
        
        if result['success']:
            messages.success(request, f"Connection successful: {result['network_info']}")
        else:
            messages.error(request, f"Connection failed: {result['error']}")
        
        return redirect(f'/admin/hospital/blockchainconfig/{config_id}/change/')


class SupportTicketAdmin(admin.ModelAdmin):
    list_display = ['title', 'user', 'priority', 'status', 'created_at']
    list_filter = ['status', 'priority', 'created_at']
    search_fields = ['title', 'description', 'user__username']


class EmergencyContactAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'relation', 'phone', 'is_primary']
    list_filter = ['relation', 'is_primary']
    search_fields = ['name', 'phone', 'user__username']


class EmergencyAlertAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'status', 'trigger_source', 'nearest_hospital', 'created_at']
    list_filter = ['status', 'trigger_source', 'created_at']
    search_fields = ['user__username', 'location', 'nearest_hospital', 'emergency_contact_name']
    readonly_fields = ['created_at', 'updated_at', 'vitals_snapshot']


class HospitalAdminSite(admin.AdminSite):
    site_header = "Hospital Management System"
    site_title = "Hospital Admin"
    index_title = "Welcome to Hospital Administration"
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('verify-logs/', self.admin_view(self.verify_logs_view), name='verify-logs'),
            path('verify-logs-ajax/', self.admin_view(self.verify_logs_ajax), name='verify-logs-ajax'),
            path('blockchain-setup/', self.admin_view(self.blockchain_setup_view), name='blockchain-setup'),
        ]
        return custom_urls + urls
    
    def verify_logs_view(self, request):
        """Admin view for log verification"""
        context = {
            'title': 'Verify Blockchain Logs',
            'has_permission': True,
        }
        
        # Get recent log batches
        recent_batches = LogBatch.objects.order_by('-created_at')[:10]
        context['recent_batches'] = recent_batches
        
        # Get blockchain status
        try:
            service = BlockchainService()
            network_info = service.get_network_info()
            context['blockchain_connected'] = network_info.get('is_connected', False)
            context['network_info'] = network_info
        except Exception as e:
            context['blockchain_connected'] = False
            context['blockchain_error'] = str(e)
        
        # Get verification stats
        total_logs = ActivityLog.objects.count()
        blockchain_logs = LogBatch.objects.filter(verification_status='CONFIRMED').count()
        pending_logs = LogBatch.objects.filter(
            blockchain_tx_hash__isnull=False,
            verification_status='PENDING'
        ).count()
        
        context.update({
            'total_logs': total_logs,
            'blockchain_logs': blockchain_logs,
            'pending_logs': pending_logs,
            'verification_percentage': (blockchain_logs / max(total_logs, 1)) * 100
        })
        
        return render(request, 'admin/hospital/verify_logs.html', context)
    
    def verify_logs_ajax(self, request):
        """AJAX endpoint for log verification"""
        if request.method == 'POST':
            try:
                batch_id = request.POST.get('batch_id')
                action = request.POST.get('action')
                
                if action == 'verify_batch':
                    batch = LogBatch.objects.get(id=batch_id)
                    service = BlockchainService()
                    
                    if batch.blockchain_tx_hash:
                        # Verify existing transaction
                        verification = service.verify_transaction(batch.blockchain_tx_hash)
                        
                        if verification.get('confirmed'):
                            batch.verification_status = 'CONFIRMED'
                            batch.verified_at = datetime.now()
                            batch.save()
                            
                            return JsonResponse({
                                'success': True,
                                'message': 'Batch verified on blockchain',
                                'verification': verification
                            })
                        else:
                            return JsonResponse({
                                'success': False,
                                'message': 'Transaction not confirmed yet',
                                'verification': verification
                            })
                    else:
                        return JsonResponse({
                            'success': False,
                            'message': 'Batch not submitted to blockchain'
                        })
                
                elif action == 'submit_batch':
                    batch = LogBatch.objects.get(id=batch_id)
                    service = BlockchainService()
                    
                    if not batch.blockchain_tx_hash:
                        tx_hash = service.submit_log_hash(batch.merkle_root)
                        batch.blockchain_tx_hash = tx_hash
                        batch.save()
                        
                        return JsonResponse({
                            'success': True,
                            'message': 'Batch submitted to blockchain',
                            'tx_hash': tx_hash
                        })
                    else:
                        return JsonResponse({
                            'success': False,
                            'message': 'Batch already submitted'
                        })
                
                elif action == 'verify_all_pending':
                    logger = HybridLogger()
                    result = logger.verify_all_batches()
                    
                    return JsonResponse({
                        'success': True,
                        'message': f'Verified {result["verified_count"]} batches',
                        'result': result
                    })
                
            except Exception as e:
                return JsonResponse({
                    'success': False,
                    'message': str(e)
                })
        
        return JsonResponse({'success': False, 'message': 'Invalid request'})
    
    def blockchain_setup_view(self, request):
        """Blockchain configuration setup"""
        if request.method == 'POST':
            try:
                network_name = request.POST.get('network_name')
                rpc_url = request.POST.get('rpc_url')
                private_key = request.POST.get('private_key')
                contract_address = request.POST.get('contract_address')
                
                config = BlockchainConfigManager.create_config(
                    network_name=network_name,
                    rpc_url=rpc_url,
                    private_key=private_key,
                    contract_address=contract_address
                )
                
                messages.success(request, 'Blockchain configuration created successfully')
                return redirect('/admin/hospital/blockchainconfig/')
                
            except Exception as e:
                messages.error(request, f'Error creating configuration: {str(e)}')
        
        context = {
            'title': 'Blockchain Setup',
            'has_permission': True,
        }
        
        return render(request, 'admin/hospital/blockchain_setup.html', context)


# Create custom admin site instance
admin_site = HospitalAdminSite(name='hospital_admin')

# Register models with custom admin site
admin_site.register(Doctor, DoctorAdmin)
admin_site.register(Patient, PatientAdmin)
admin_site.register(Appointment, AppointmentAdmin)
admin_site.register(PatientDischargeDetails, PatientDischargeDetailsAdmin)
admin_site.register(Bed, BedAdmin)
admin_site.register(ActivityLog, ActivityLogAdmin)
admin_site.register(LogBatch, LogBatchAdmin)
admin_site.register(BlockchainConfig, BlockchainConfigAdmin)
admin_site.register(SupportTicket, SupportTicketAdmin)
admin_site.register(EmergencyContact, EmergencyContactAdmin)
admin_site.register(EmergencyAlert, EmergencyAlertAdmin)

# Also register with default admin site for backward compatibility
admin.site.register(Doctor, DoctorAdmin)
admin.site.register(Patient, PatientAdmin)
admin.site.register(Appointment, AppointmentAdmin)
admin.site.register(PatientDischargeDetails, PatientDischargeDetailsAdmin)
admin.site.register(Bed, BedAdmin)
admin.site.register(ActivityLog, ActivityLogAdmin)
admin.site.register(LogBatch, LogBatchAdmin)
admin.site.register(BlockchainConfig, BlockchainConfigAdmin)
admin.site.register(SupportTicket, SupportTicketAdmin)
admin.site.register(EmergencyContact, EmergencyContactAdmin)
admin.site.register(EmergencyAlert, EmergencyAlertAdmin)
