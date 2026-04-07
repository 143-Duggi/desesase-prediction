#!/usr/bin/env python3
"""
Test script for the hybrid logging system with blockchain verification.

This script tests:
1. Database logging functionality
2. Merkle tree calculation
3. Batch creation and submission
4. Blockchain integration (if configured)

Run with: python test_hybrid_logging.py
"""

import os
import sys
import django

# Add the project directory to the Python path
project_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(project_dir)

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hospitalmanagement.settings')
django.setup()

from hospital.logging_service import HybridLogger
from hospital.blockchain_service import BlockchainService, BlockchainConfigManager
from hospital.models import ActivityLog, LogBatch, BlockchainConfig
from django.contrib.auth.models import User
from datetime import datetime
import json


def test_logging_service():
    """Test the hybrid logging service"""
    print("🧪 Testing Hybrid Logging Service...")
    
    logger = HybridLogger()
    
    # Create a test user if doesn't exist
    test_user, created = User.objects.get_or_create(
        username='test_user',
        defaults={
            'first_name': 'Test',
            'last_name': 'User',
            'email': 'test@example.com'
        }
    )
    
    print(f"📋 Test user: {test_user.username} {'(created)' if created else '(existing)'}")
    
    # Test logging various activities
    test_activities = [
        {
            'log_type': 'USER_ACTION',
            'action_category': 'AUTHENTICATION',
            'action_description': 'User login',
            'metadata': {
                'role': 'admin',
                'login_time': datetime.now().isoformat(),
                'test': True
            }
        },
        {
            'log_type': 'ADMIN_ACTION',
            'action_category': 'DOCTOR_MANAGEMENT',
            'action_description': 'Doctor approved',
            'target_model': 'Doctor',
            'target_id': 123,
            'metadata': {
                'doctor_name': 'Dr. Test Smith',
                'approved_at': datetime.now().isoformat(),
                'test': True
            }
        },
        {
            'log_type': 'SYSTEM_ACTION',
            'action_category': 'MEDICAL_ANALYSIS',
            'action_description': 'Medical image classification',
            'metadata': {
                'classification_result': {'bone': 'fracture_detected'},
                'image_dimensions': '52x52',
                'test': True
            }
        },
        {
            'log_type': 'ADMIN_ACTION',
            'action_category': 'PATIENT_MANAGEMENT',
            'action_description': 'Patient discharge',
            'target_model': 'Patient',
            'target_id': 456,
            'metadata': {
                'discharge_date': datetime.now().isoformat(),
                'test': True
            }
        },
        {
            'log_type': 'ADMIN_ACTION',
            'action_category': 'APPOINTMENT_MANAGEMENT',
            'action_description': 'Appointment approved',
            'target_model': 'Appointment',
            'target_id': 789,
            'metadata': {
                'doctor_id': 123,
                'patient_id': 456,
                'test': True
            }
        }
    ]
    
    print(f"📝 Logging {len(test_activities)} test activities...")
    
    for i, activity in enumerate(test_activities, 1):
        log_entry = logger.log_activity(
            user=test_user,
            log_type=activity['log_type'],
            action_category=activity['action_category'],
            action_description=activity['action_description'],
            target_model=activity.get('target_model'),
            target_id=activity.get('target_id'),
            metadata=activity.get('metadata', {})
        )
        print(f"   ✅ {i}. {activity['action_description']} - Log ID: {log_entry.log_id}")
    
    # Check if logs were created
    total_logs = ActivityLog.objects.filter(metadata__test=True).count()
    print(f"📊 Total test logs in database: {total_logs}")
    
    # Try to create a batch manually for testing
    try:
        # Create enough logs to trigger batch creation (batch size is 10)
        for i in range(6, 12):  # Add 6 more logs to reach batch size
            logger.log_activity(
                user=test_user,
                log_type='TEST_ACTION',
                action_category='BATCH_TEST',
                action_description=f'Batch test log {i}',
                metadata={'test': True, 'batch_test': True}
            )
        
        # Now try to create a batch
        test_batch = logger.create_batch_if_needed()
        if test_batch:
            print(f"📦 Created test batch: {test_batch.batch_id}")
        else:
            print("   ⚠️  No batch created - might need more logs")
    except Exception as e:
        print(f"   ⚠️  Could not create test batch: {str(e)}")
    
    # Check for batches
    batches = LogBatch.objects.all().order_by('-created_at')[:3]
    print(f"📦 Recent log batches: {len(batches)}")
    
    for batch in batches:
        print(f"   📦 Batch {batch.batch_id}: {batch.get_log_count()} logs, "
              f"Merkle root: {batch.merkle_root[:16]}...")
        
        if batch.blockchain_tx_hash:
            print(f"      🔗 Blockchain TX: {batch.blockchain_tx_hash}")
        else:
            print(f"      ⏳ Not yet submitted to blockchain")
    
    return total_logs >= 5  # Success if we created at least 5 logs


def test_blockchain_service():
    """Test blockchain service if configured"""
    print("\n🔗 Testing Blockchain Service...")
    
    try:
        # Check if blockchain is configured
        config = BlockchainConfig.objects.filter(is_active=True).first()
        
        if not config:
            print("   ⚠️  No active blockchain configuration found")
            print("   💡 To test blockchain features:")
            print("      1. Go to /hospital-admin/blockchain-setup/")
            print("      2. Configure Polygon Amoy testnet")
            print("      3. Deploy the smart contract")
            print("      4. Run this test again")
            return False
        
        print(f"   📋 Using config: {config.network_name}")
        print(f"   🌐 RPC URL: {config.rpc_url}")
        print(f"   📝 Contract: {config.contract_address[:16]}..." if config.contract_address else "   ⚠️  No contract address")
        
        # Test connection
        service = BlockchainService()
        network_info = service.get_network_info()
        
        if network_info.get('is_connected'):
            print(f"   ✅ Connected to {network_info['network']}")
            print(f"   🏗️  Latest block: {network_info['latest_block']}")
            print(f"   ⛽ Gas price: {network_info['gas_price']} wei")
            
            # Test log count
            if config.contract_address:
                try:
                    log_count = service.get_log_count()
                    print(f"   📊 Logs on blockchain: {log_count}")
                    return True
                except Exception as e:
                    print(f"   ❌ Contract interaction failed: {str(e)}")
                    return False
            else:
                print("   ⚠️  Contract not deployed - cannot test contract functions")
                return False
        else:
            print(f"   ❌ Connection failed: {network_info.get('error', 'Unknown error')}")
            return False
            
    except Exception as e:
        print(f"   ❌ Blockchain service error: {str(e)}")
        return False


def test_merkle_tree():
    """Test Merkle tree calculation"""
    print("\n🌳 Testing Merkle Tree Calculation...")
    
    logger = HybridLogger()
    
    # Create test log hashes
    test_hashes = [
        "hash1_test_log_entry_12345",
        "hash2_test_log_entry_67890", 
        "hash3_test_log_entry_abcde",
        "hash4_test_log_entry_fghij"
    ]
    
    merkle_root = logger.calculate_merkle_root(test_hashes)
    print(f"   📝 Test hashes: {len(test_hashes)} entries")
    print(f"   🌳 Merkle root: {merkle_root}")
    
    # Test with different number of hashes
    single_hash = logger.calculate_merkle_root(["single_hash"])
    print(f"   🌿 Single hash root: {single_hash}")
    
    empty_root = logger.calculate_merkle_root([])
    print(f"   🍃 Empty root: {empty_root}")
    
    return len(merkle_root) > 0


def test_batch_verification():
    """Test batch verification"""
    print("\n🔍 Testing Batch Verification...")
    
    logger = HybridLogger()
    
    # Get recent batches
    batches = LogBatch.objects.all().order_by('-created_at')[:5]
    
    if not batches:
        print("   ⚠️  No batches found to verify")
        return False
    
    print(f"   📦 Testing {len(batches)} recent batches...")
    
    verified_count = 0
    for batch in batches:
        is_valid = logger.verify_batch_integrity(batch)
        status = "✅ Valid" if is_valid else "❌ Invalid"
        print(f"   📦 Batch {batch.batch_id}: {status}")
        
        if is_valid:
            verified_count += 1
    
    print(f"   📊 Verification result: {verified_count}/{len(batches)} batches valid")
    return verified_count > 0


def main():
    """Run all tests"""
    print("🧪 Hospital Management - Hybrid Logging System Test")
    print("=" * 60)
    
    results = {}
    
    # Test 1: Logging Service
    results['logging'] = test_logging_service()
    
    # Test 2: Merkle Tree
    results['merkle'] = test_merkle_tree()
    
    # Test 3: Batch Verification
    results['verification'] = test_batch_verification()
    
    # Test 4: Blockchain Service
    results['blockchain'] = test_blockchain_service()
    
    # Summary
    print("\n📋 Test Summary")
    print("=" * 60)
    
    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{test_name.title():<15} {status}")
    
    passed = sum(results.values())
    total = len(results)
    
    print(f"\n🎯 Overall Result: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Your hybrid logging system is working correctly.")
    elif passed >= total // 2:
        print("⚠️  Most tests passed. Check the failed tests above.")
    else:
        print("❌ Multiple tests failed. Please check your configuration.")
    
    # Instructions
    print("\n💡 Next Steps:")
    if not results['blockchain']:
        print("   1. Configure blockchain connection: /hospital-admin/blockchain-setup/")
        print("   2. Deploy the smart contract using Remix IDE")
        print("   3. Update the contract address in admin")
    
    print("   4. Access admin interface: /hospital-admin/verify-logs/")
    print("   5. Monitor logs in: /hospital-admin/hospital/activitylog/")
    print("   6. View log batches: /hospital-admin/hospital/logbatch/")
    
    return passed == total


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)