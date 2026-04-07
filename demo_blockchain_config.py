#!/usr/bin/env python3
"""
🧪 Blockchain Configuration Test
Simulates blockchain deployment for demonstration purposes
"""

import os
import sys
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hospitalmanagement.settings')
django.setup()

from hospital.models import BlockchainConfig

def create_demo_config():
    """Create a demo blockchain configuration for testing"""
    print("🔗 Creating Demo Blockchain Configuration")
    print("=" * 50)
    
    # Demo configuration (DO NOT USE IN PRODUCTION)
    demo_config = {
        'network_name': 'Polygon Amoy (Demo)',
        'rpc_url': 'https://rpc-amoy.polygon.technology/',
        'contract_address': '0x1234567890123456789012345678901234567890',  # Demo address
        'private_key_encrypted': 'demo_encrypted_key_placeholder',
        'gas_limit': 500000,
        'gas_price_gwei': 30,
        'is_active': False  # Disabled for demo
    }
    
    # Create or update demo configuration
    config, created = BlockchainConfig.objects.get_or_create(
        network_name=demo_config['network_name'],
        defaults=demo_config
    )
    
    if not created:
        for key, value in demo_config.items():
            setattr(config, key, value)
        config.save()
    
    print(f"✅ Demo configuration {'created' if created else 'updated'}")
    print(f"📊 Network: {config.network_name}")
    print(f"🔗 RPC URL: {config.rpc_url}")
    print(f"📝 Contract: {config.contract_address}")
    print(f"⚠️  Status: {'Active' if config.is_active else 'Inactive (Demo)'}")
    
    print("\n💡 Next Steps:")
    print("1. Deploy real smart contract using Remix IDE")
    print("2. Update configuration with real contract address")
    print("3. Add private key for real transactions")
    print("4. Set is_active = True")
    print("5. Run: python test_hybrid_logging.py")
    
    return config

if __name__ == "__main__":
    create_demo_config()