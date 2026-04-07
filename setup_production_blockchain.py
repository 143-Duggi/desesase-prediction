#!/usr/bin/env python3
"""
🔗 Configure Deployed Blockchain Contract
Hospital Management System - Production Configuration
"""

import os
import sys
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hospitalmanagement.settings')
django.setup()

from hospital.models import BlockchainConfig

def configure_production():
    """Configure the blockchain with the deployed contract"""
    print("🔗 Configuring Production Blockchain")
    print("=" * 50)
    
    # Production configuration
    config_data = {
        'network_name': 'Polygon Amoy',
        'rpc_url': 'https://rpc-amoy.polygon.technology/',
        'contract_address': '0x92CF843FbB1e9F90f8d91eF904C7a9Cae191806D',
        'gas_limit': 500000,
        'gas_price_gwei': 30,
        'is_active': True
    }
    
    # Private key (will be encrypted)
    private_key = 'af607f1a3a87cafb75da5733db3419812f2b73c781db9f21ba380b089f7491e4'
    
    print(f"📝 Contract Address: {config_data['contract_address']}")
    print(f"🌐 Network: {config_data['network_name']}")
    print(f"🔗 RPC URL: {config_data['rpc_url']}")
    
    try:
        # Import blockchain service for encryption
        from hospital.blockchain_service import BlockchainService
        
        # Encrypt the private key
        encrypted_private_key = BlockchainService.encrypt_private_key(private_key)
        
        # Deactivate any existing configurations
        BlockchainConfig.objects.all().update(is_active=False)
        
        # Create new configuration
        config = BlockchainConfig.objects.create(
            network_name=config_data['network_name'],
            rpc_url=config_data['rpc_url'],
            contract_address=config_data['contract_address'],
            gas_limit=config_data['gas_limit'],
            gas_price_gwei=config_data['gas_price_gwei'],
            is_active=config_data['is_active'],
            private_key_encrypted=encrypted_private_key
        )
        
        print("✅ Configuration saved successfully!")
        print(f"🆔 Config ID: {config.id}")
        print(f"🔒 Private key encrypted and stored securely")
        print(f"⚡ Status: {'Active' if config.is_active else 'Inactive'}")
        
        # Test the configuration
        print("\n🧪 Testing blockchain connection...")
        
        from hospital.blockchain_service import BlockchainService
        
        try:
            service = BlockchainService()
            network_info = service.get_network_info()
            
            print("✅ Connection successful!")
            print(f"🌐 Network: {network_info['network']}")
            print(f"🏦 Account: {network_info['account']}")
            print(f"💰 Balance: {network_info['balance']} MATIC")
            
            if float(network_info['balance']) < 0.01:
                print("⚠️  WARNING: Low MATIC balance!")
                print("   Get testnet tokens: https://faucet.polygon.technology/")
                
        except Exception as e:
            print(f"❌ Connection test failed: {e}")
            print("💡 Check your network connection and contract address")
        
        print("\n🎯 Ready to test! Run:")
        print("   python test_hybrid_logging.py")
        
        return config
        
    except Exception as e:
        print(f"❌ Configuration failed: {e}")
        return None

if __name__ == "__main__":
    configure_production()