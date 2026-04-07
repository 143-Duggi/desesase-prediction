#!/usr/bin/env python3
"""
🔗 Blockchain Configuration Helper
Hospital Management System - Hybrid Logging

This script helps configure the blockchain connection for testing.
Run this after deploying the smart contract.
"""

import os
import sys
import django
from getpass import getpass

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hospitalmanagement.settings')
django.setup()

from hospital.models import BlockchainConfig
from hospital.blockchain_service import BlockchainService

def main():
    print("🔗 Hospital Management - Blockchain Configuration Helper")
    print("=" * 60)
    
    # Check if configuration already exists
    existing_config = BlockchainConfig.objects.filter(is_active=True).first()
    if existing_config:
        print(f"⚠️  Active configuration found: {existing_config.network_name}")
        choice = input("Do you want to update it? (y/N): ").strip().lower()
        if choice != 'y':
            print("Configuration unchanged.")
            return
            
    print("\n📝 Enter blockchain configuration:")
    print("(Press Enter for defaults shown in brackets)")
    
    # Collect configuration
    network_name = input("Network Name [Polygon Amoy]: ").strip() or "Polygon Amoy"
    rpc_url = input("RPC URL [https://rpc-amoy.polygon.technology/]: ").strip() or "https://rpc-amoy.polygon.technology/"
    chain_id = input("Chain ID [80002]: ").strip() or "80002"
    
    # Contract address is required
    contract_address = input("Contract Address (REQUIRED): ").strip()
    if not contract_address:
        print("❌ Contract address is required!")
        return
        
    # Private key with security warning
    print("\n🔒 Private Key Configuration:")
    print("⚠️  WARNING: This will be encrypted and stored in the database")
    print("💡 TIP: Use a dedicated wallet for automation, not your main wallet")
    private_key = getpass("Private Key (hidden input): ").strip()
    if not private_key:
        print("❌ Private key is required!")
        return
        
    # Optional settings
    gas_limit = input("Gas Limit [500000]: ").strip() or "500000"
    gas_price = input("Gas Price in Gwei [30]: ").strip() or "30"
    
    print("\n⚙️  Configuring blockchain connection...")
    
    try:
        # Create or update configuration
        config, created = BlockchainConfig.objects.get_or_create(
            network_name=network_name,
            defaults={
                'rpc_url': rpc_url,
                'chain_id': int(chain_id),
                'contract_address': contract_address,
                'gas_limit': int(gas_limit),
                'gas_price_gwei': int(gas_price),
                'is_active': True
            }
        )
        
        if not created:
            # Update existing
            config.rpc_url = rpc_url
            config.chain_id = int(chain_id)
            config.contract_address = contract_address
            config.gas_limit = int(gas_limit)
            config.gas_price_gwei = int(gas_price)
            config.is_active = True
            
        # Set private key (will be encrypted)
        config.set_private_key(private_key)
        config.save()
        
        # Deactivate other configurations
        BlockchainConfig.objects.exclude(id=config.id).update(is_active=False)
        
        print("✅ Configuration saved successfully!")
        
        # Test connection
        print("\n🧪 Testing blockchain connection...")
        service = BlockchainService()
        
        try:
            network_info = service.get_network_info()
            print(f"✅ Connected to {network_info['network']}")
            print(f"📊 Chain ID: {network_info['chain_id']}")
            print(f"💰 Account: {network_info['account']}")
            print(f"⛽ Balance: {network_info['balance']} MATIC")
            
            if float(network_info['balance']) < 0.01:
                print("⚠️  WARNING: Low MATIC balance. Get testnet tokens from:")
                print("   https://faucet.polygon.technology/")
                
        except Exception as e:
            print(f"❌ Connection test failed: {e}")
            print("💡 Check your configuration and try again")
            return
            
        print("\n🎯 Configuration complete! Next steps:")
        print("1. Run test: python test_hybrid_logging.py")
        print("2. Check admin: http://127.0.0.1:8080/hospital-admin/verify-logs/")
        print("3. Monitor batches: http://127.0.0.1:8080/hospital-admin/hospital/logbatch/")
        
    except Exception as e:
        print(f"❌ Configuration failed: {e}")
        print("Please check your inputs and try again.")

if __name__ == "__main__":
    main()