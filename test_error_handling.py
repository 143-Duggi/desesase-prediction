#!/usr/bin/env python3
"""
Test script for error handling in the hospital management system.
This will simulate insufficient funds and other blockchain errors to test our error handling.
"""

import os
import sys
import django
from django.conf import settings

# Add the project directory to Python path
project_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(project_dir)

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hospitalmanagement.settings')
django.setup()

from hospital.models import ActivityLog, LogBatch
from hospital.logging_service import HybridLogger
from hospital.blockchain_service import BlockchainService, InsufficientFundsError, NetworkError, ContractError
from django.contrib.auth.models import User
from django.utils import timezone
import time

def create_test_data():
    """Create some test log entries and batch them."""
    print("🔄 Creating test data...")
    
    # Get or create a test user
    user, created = User.objects.get_or_create(
        username='test_user',
        defaults={'email': 'test@example.com', 'first_name': 'Test', 'last_name': 'User'}
    )
    
    # Create some test log entries
    test_logs = [
        "User test_user logged in from IP 192.168.1.100",
        "Patient record accessed: ID 12345",
        "Prescription updated for patient John Doe",
        "Lab results uploaded for patient Jane Smith",
        "Doctor appointment scheduled for tomorrow"
    ]
    
    log_entries = []
    for i, log_text in enumerate(test_logs):
        log_entry = ActivityLog.objects.create(
            user=user,
            log_type='SYSTEM_ACTION',
            action_category='CREATE',
            action_description=log_text,
            ip_address='192.168.1.100',
            user_agent='Test Browser',
            timestamp=timezone.now()
        )
        
        # Calculate and set the log hash
        log_data = {
            'user_id': log_entry.user.id if log_entry.user else '',
            'log_type': log_entry.log_type,
            'action_category': log_entry.action_category,
            'action_description': log_entry.action_description,
            'timestamp': log_entry.timestamp.isoformat(),
            'target_model': log_entry.target_model or '',
            'target_id': log_entry.target_id or '',
        }
        
        from hospital.logging_service import HybridLogger
        log_entry.log_hash = HybridLogger.calculate_log_hash(log_data)
        log_entry.save()
        
        log_entries.append(log_entry)
    
    print(f"✅ Created {len(log_entries)} test log entries")
    return log_entries

def test_insufficient_funds_error():
    """Test insufficient funds error handling."""
    print("\n🧪 Testing insufficient funds error handling...")
    
    try:
        # Create test data
        log_entries = create_test_data()
        
        # Create a batch from the test logs
        batch = HybridLogger._create_batch(log_entries)
        print(f"✅ Created batch #{batch.batch_id}")
        
        # Now try to submit to blockchain (this should fail with insufficient funds)
        print("🔄 Attempting blockchain submission (expecting insufficient funds error)...")
        
        try:
            blockchain_service = BlockchainService()
            tx_hash = blockchain_service.submit_log_hash(batch.merkle_root)
            print(f"❌ Unexpected success! Transaction: {tx_hash}")
            batch.blockchain_tx_hash = tx_hash
            batch.verification_status = 'VERIFIED'
            batch.save()
            
        except InsufficientFundsError as e:
            print(f"✅ Caught InsufficientFundsError as expected: {str(e)}")
            batch.verification_status = 'INSUFFICIENT_FUNDS'
            batch.error_message = str(e)
            batch.save()
            
        except NetworkError as e:
            print(f"⚠️ Caught NetworkError: {str(e)}")
            batch.verification_status = 'NETWORK_ERROR'
            batch.error_message = str(e)
            batch.save()
            
        except ContractError as e:
            print(f"⚠️ Caught ContractError: {str(e)}")
            batch.verification_status = 'CONTRACT_ERROR'
            batch.error_message = str(e)
            batch.save()
            
        except Exception as e:
            print(f"❌ Caught unexpected error: {str(e)}")
            batch.verification_status = 'FAILED'
            batch.error_message = str(e)
            batch.save()
        
        # Display batch status
        batch.refresh_from_db()
        print(f"\n📊 Batch Status:")
        print(f"   Batch ID: #{batch.batch_id}")
        print(f"   Status: {batch.verification_status}")
        print(f"   Error Message: {batch.error_message}")
        print(f"   Merkle Root: {batch.merkle_root}")
        print(f"   TX Hash: {batch.blockchain_tx_hash or 'None'}")
        
        return batch
        
    except Exception as e:
        print(f"❌ Test failed with error: {str(e)}")
        import traceback
        traceback.print_exc()
        return None

def test_retry_functionality(batch):
    """Test the retry functionality."""
    if not batch:
        print("❌ No batch to retry")
        return
        
    print(f"\n🔄 Testing retry functionality for batch #{batch.batch_id}...")
    
    try:
        # Import the view function
        from hospital.views import admin_retry_batch_view
        from django.http import HttpRequest
        from django.contrib.auth.models import User
        from django.contrib.messages.storage.fallback import FallbackStorage
        
        # Create a mock request
        request = HttpRequest()
        request.method = 'POST'
        request.user = User.objects.get_or_create(username='admin_test', defaults={'is_staff': True, 'is_superuser': True})[0]
        
        # Add messages framework
        setattr(request, 'session', {})
        messages = FallbackStorage(request)
        setattr(request, '_messages', messages)
        
        # Call the retry view
        response = admin_retry_batch_view(request, batch.batch_id)
        
        print(f"✅ Retry view executed successfully")
        print(f"   Response status: {response.status_code}")
        
        # Check batch status after retry
        batch.refresh_from_db()
        print(f"   Updated Status: {batch.verification_status}")
        print(f"   Error Message: {batch.error_message}")
        
        # Check messages
        storage = messages._loaded_data[0]
        if storage:
            print(f"   Messages: {[str(msg) for msg in storage]}")
        
    except Exception as e:
        print(f"❌ Retry test failed: {str(e)}")
        import traceback
        traceback.print_exc()

def test_blockchain_connection():
    """Test basic blockchain connection."""
    print("\n🔗 Testing blockchain connection...")
    
    try:
        blockchain_service = BlockchainService()
        
        # Check if we can connect to the network
        if blockchain_service.w3.is_connected():
            print("✅ Connected to Polygon Amoy network")
            
            # Get current block number
            block_number = blockchain_service.w3.eth.block_number
            print(f"   Current block: {block_number}")
            
            # Get account
            account = blockchain_service._get_account()
            
            # Check account balance
            balance_wei = blockchain_service.w3.eth.get_balance(account.address)
            balance_matic = blockchain_service.w3.from_wei(balance_wei, 'ether')
            print(f"   Account: {account.address}")
            print(f"   Balance: {balance_matic} MATIC")
            
            if balance_matic < 0.01:
                print("⚠️ Low balance - insufficient funds error expected")
            else:
                print("✅ Sufficient balance for transactions")
                
            # Check contract
            contract_address = blockchain_service.contract.address
            print(f"   Contract: {contract_address}")
            
        else:
            print("❌ Failed to connect to blockchain")
            
    except Exception as e:
        print(f"❌ Blockchain connection test failed: {str(e)}")
        import traceback
        traceback.print_exc()

def main():
    """Run all tests."""
    print("🚀 Starting Error Handling Tests")
    print("=" * 50)
    
    # Test blockchain connection first
    test_blockchain_connection()
    
    # Test insufficient funds error handling
    batch = test_insufficient_funds_error()
    
    # Test retry functionality
    test_retry_functionality(batch)
    
    print("\n" + "=" * 50)
    print("🏁 Error handling tests completed!")
    
    if batch:
        print(f"\n💡 To test the admin interface:")
        print(f"   1. Go to http://localhost:8000/admin/hospital/logbatch/")
        print(f"   2. Look for batch #{batch.batch_id}")
        print(f"   3. Check the status and retry functionality")
        print(f"   4. Or visit the verification dashboard: http://localhost:8000/admin_verify/")

if __name__ == '__main__':
    main()