import json
import logging
from web3 import Web3
from eth_account import Account
from cryptography.fernet import Fernet
from django.conf import settings
from django.core.cache import cache
from .models import BlockchainConfig

logger = logging.getLogger(__name__)


class BlockchainError(Exception):
    """Base exception for blockchain-related errors"""
    pass

class InsufficientFundsError(BlockchainError):
    """Raised when wallet has insufficient funds for transaction"""
    def __init__(self, balance, required, message=None):
        self.balance = balance
        self.required = required
        self.shortfall = required - balance
        if message is None:
            message = f"Insufficient funds: need {Web3.from_wei(required, 'ether'):.6f} MATIC, have {Web3.from_wei(balance, 'ether'):.6f} MATIC"
        super().__init__(message)

class NetworkError(BlockchainError):
    """Raised when there are network connectivity issues"""
    pass

class ContractError(BlockchainError):
    """Raised when there are smart contract interaction issues"""
    pass


class BlockchainService:
    """Service for interacting with Polygon Amoy blockchain"""
    
    def __init__(self):
        self.config = self._get_active_config()
        self.w3 = self._initialize_web3()
        self.contract = self._initialize_contract()
    
    def _get_active_config(self) -> BlockchainConfig:
        """Get active blockchain configuration"""
        config = cache.get('blockchain_config')
        if not config:
            config = BlockchainConfig.objects.filter(is_active=True).first()
            if config:
                cache.set('blockchain_config', config, timeout=300)  # 5 minutes
        
        if not config:
            raise ValueError("No active blockchain configuration found")
        
        return config
    
    def _initialize_web3(self) -> Web3:
        """Initialize Web3 connection"""
        w3 = Web3(Web3.HTTPProvider(self.config.rpc_url))
        
        # Add POA middleware for Polygon Amoy (POA chain)
        try:
            from web3.middleware import geth_poa_middleware
            w3.middleware_onion.inject(geth_poa_middleware, layer=0)
        except ImportError:
            # For newer versions of web3.py
            try:
                from web3.middleware.geth_poa import geth_poa_middleware
                w3.middleware_onion.inject(geth_poa_middleware, layer=0)
            except ImportError:
                # For even newer versions
                from web3.middleware import ExtraDataToPOAMiddleware
                w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
        
        if not w3.is_connected():
            raise ConnectionError(f"Cannot connect to {self.config.network_name}")
        
        logger.info(f"Connected to {self.config.network_name}")
        return w3
    
    def _initialize_contract(self):
        """Initialize smart contract instance"""
        contract_abi = self._get_contract_abi()
        
        return self.w3.eth.contract(
            address=Web3.to_checksum_address(self.config.contract_address),
            abi=contract_abi
        )
    
    def _get_contract_abi(self) -> list:
        """Get contract ABI"""
        return [
            {
                "inputs": [
                    {"internalType": "string", "name": "_logHash", "type": "string"}
                ],
                "name": "submitLogHash",
                "outputs": [],
                "stateMutability": "nonpayable",
                "type": "function"
            },
            {
                "inputs": [
                    {"internalType": "uint256", "name": "_index", "type": "uint256"}
                ],
                "name": "getLogHash",
                "outputs": [
                    {"internalType": "string", "name": "", "type": "string"},
                    {"internalType": "uint256", "name": "", "type": "uint256"},
                    {"internalType": "address", "name": "", "type": "address"}
                ],
                "stateMutability": "view",
                "type": "function"
            },
            {
                "inputs": [],
                "name": "getLogCount",
                "outputs": [
                    {"internalType": "uint256", "name": "", "type": "uint256"}
                ],
                "stateMutability": "view",
                "type": "function"
            },
            {
                "anonymous": False,
                "inputs": [
                    {"indexed": True, "internalType": "address", "name": "submitter", "type": "address"},
                    {"indexed": False, "internalType": "string", "name": "logHash", "type": "string"},
                    {"indexed": False, "internalType": "uint256", "name": "timestamp", "type": "uint256"},
                    {"indexed": False, "internalType": "uint256", "name": "index", "type": "uint256"}
                ],
                "name": "LogHashSubmitted",
                "type": "event"
            }
        ]
    
    def _decrypt_private_key(self) -> str:
        """Decrypt the stored private key"""
        try:
            # For this example, we'll use a simple encryption
            # In production, use proper key management
            encryption_key = getattr(settings, 'BLOCKCHAIN_ENCRYPTION_KEY', Fernet.generate_key())
            
            if isinstance(encryption_key, str):
                encryption_key = encryption_key.encode()
            
            fernet = Fernet(encryption_key)
            
            # If the private key is not encrypted, return as is (for development)
            if not self.config.private_key_encrypted.startswith('gAAA'):
                return self.config.private_key_encrypted
            
            decrypted_key = fernet.decrypt(self.config.private_key_encrypted.encode())
            return decrypted_key.decode()
            
        except Exception as e:
            logger.error(f"Failed to decrypt private key: {str(e)}")
            raise ValueError("Invalid private key configuration")
    
    def _get_account(self):
        """Get account from private key"""
        private_key = self._decrypt_private_key()
        return Account.from_key(private_key)
    
    def submit_log_hash(self, log_hash: str) -> str:
        """Submit log hash to blockchain"""
        try:
            account = self._get_account()
            
            # Check current balance
            balance = self.w3.eth.get_balance(account.address)
            
            # Build transaction
            function = self.contract.functions.submitLogHash(log_hash)
            
            # Get gas estimate
            gas_estimate = function.estimate_gas({'from': account.address})
            gas_limit = min(gas_estimate * 2, self.config.gas_limit)
            
            # Get current gas price
            gas_price = self.w3.eth.gas_price
            
            # Calculate total cost
            total_cost = gas_limit * gas_price
            
            # Check if balance is sufficient
            if balance < total_cost:
                raise InsufficientFundsError(balance, total_cost)
            
            # Build transaction
            transaction = function.build_transaction({
                'from': account.address,
                'gas': gas_limit,
                'gasPrice': gas_price,
                'nonce': self.w3.eth.get_transaction_count(account.address),
            })
            
            # Sign transaction
            signed_txn = account.sign_transaction(transaction)
            
            # Send transaction - try both possible attribute names
            try:
                raw_transaction = signed_txn.rawTransaction
            except AttributeError:
                raw_transaction = signed_txn.raw_transaction
            
            tx_hash = self.w3.eth.send_raw_transaction(raw_transaction)
            
            logger.info(f"Submitted log hash to blockchain: {tx_hash.hex()}")
            return tx_hash.hex()
            
        except InsufficientFundsError:
            # Re-raise insufficient funds error as-is
            raise
        except Exception as e:
            # Parse insufficient funds error from RPC response
            error_str = str(e)
            if 'insufficient funds' in error_str.lower():
                # Try to extract balance and cost from error message
                try:
                    # Parse the error message
                    import re
                    balance_match = re.search(r'balance (\d+)', error_str)
                    cost_match = re.search(r'tx cost (\d+)', error_str)
                    
                    if balance_match and cost_match:
                        balance = int(balance_match.group(1))
                        cost = int(cost_match.group(1))
                        raise InsufficientFundsError(balance, cost)
                except:
                    pass
                
                # Fallback for insufficient funds error
                raise InsufficientFundsError(0, 0, "Insufficient funds for transaction")
            
            logger.error(f"Failed to submit log hash: {str(e)}")
            if 'network' in error_str.lower() or 'connection' in error_str.lower():
                raise NetworkError(f"Network error: {str(e)}")
            elif 'contract' in error_str.lower() or 'revert' in error_str.lower():
                raise ContractError(f"Contract error: {str(e)}")
            else:
                raise BlockchainError(f"Blockchain error: {str(e)}")
    
    def get_log_hash(self, tx_hash: str = None, index: int = None) -> str:
        """Get log hash from blockchain by transaction hash or index"""
        try:
            if tx_hash:
                # Get transaction receipt to find the log index
                receipt = self.w3.eth.get_transaction_receipt(tx_hash)
                
                # Parse logs to find LogHashSubmitted event
                for log in receipt.logs:
                    try:
                        decoded = self.contract.events.LogHashSubmitted().process_log(log)
                        return decoded.args.logHash
                    except:
                        continue
                
                raise ValueError("LogHashSubmitted event not found in transaction")
            
            elif index is not None:
                # Get by index
                result = self.contract.functions.getLogHash(index).call()
                return result[0]  # Return the hash string
            
            else:
                raise ValueError("Either tx_hash or index must be provided")
                
        except Exception as e:
            logger.error(f"Failed to get log hash: {str(e)}")
            raise
    
    def get_log_count(self) -> int:
        """Get total number of logs stored on blockchain"""
        try:
            return self.contract.functions.getLogCount().call()
        except Exception as e:
            logger.error(f"Failed to get log count: {str(e)}")
            raise
    
    def verify_transaction(self, tx_hash: str) -> dict:
        """Verify a transaction on the blockchain"""
        try:
            receipt = self.w3.eth.get_transaction_receipt(tx_hash)
            transaction = self.w3.eth.get_transaction(tx_hash)
            
            return {
                'status': receipt.status,
                'block_number': receipt.blockNumber,
                'gas_used': receipt.gasUsed,
                'transaction_hash': tx_hash,
                'from_address': transaction['from'],
                'to_address': transaction['to'],
                'confirmed': receipt.status == 1
            }
            
        except Exception as e:
            logger.error(f"Failed to verify transaction {tx_hash}: {str(e)}")
            return {'error': str(e), 'confirmed': False}
    
    @staticmethod
    def encrypt_private_key(private_key: str) -> str:
        """Encrypt private key for storage"""
        encryption_key = getattr(settings, 'BLOCKCHAIN_ENCRYPTION_KEY', Fernet.generate_key())
        
        if isinstance(encryption_key, str):
            encryption_key = encryption_key.encode()
        
        fernet = Fernet(encryption_key)
        encrypted_key = fernet.encrypt(private_key.encode())
        return encrypted_key.decode()
    
    def get_network_info(self) -> dict:
        """Get network information"""
        try:
            latest_block = self.w3.eth.get_block('latest')
            return {
                'network': self.config.network_name,
                'chain_id': self.w3.eth.chain_id,
                'latest_block': latest_block.number,
                'gas_price': self.w3.eth.gas_price,
                'is_connected': self.w3.is_connected()
            }
        except Exception as e:
            logger.error(f"Failed to get network info: {str(e)}")
            return {'error': str(e), 'is_connected': False}


class BlockchainConfigManager:
    """Manager for blockchain configuration"""
    
    @staticmethod
    def create_config(network_name: str, rpc_url: str, private_key: str, 
                     contract_address: str = None) -> BlockchainConfig:
        """Create a new blockchain configuration"""
        
        # Deactivate other configs
        BlockchainConfig.objects.update(is_active=False)
        
        # Encrypt private key
        encrypted_key = BlockchainService.encrypt_private_key(private_key)
        
        config = BlockchainConfig.objects.create(
            network_name=network_name,
            rpc_url=rpc_url,
            private_key_encrypted=encrypted_key,
            contract_address=contract_address or '',
            is_active=True
        )
        
        # Clear cache
        cache.delete('blockchain_config')
        
        return config
    
    @staticmethod
    def test_connection(config: BlockchainConfig) -> dict:
        """Test blockchain connection"""
        try:
            # Temporarily set this config as active for testing
            original_active = BlockchainConfig.objects.filter(is_active=True).first()
            
            # Set test config as active
            BlockchainConfig.objects.update(is_active=False)
            config.is_active = True
            config.save()
            
            # Test connection
            service = BlockchainService()
            network_info = service.get_network_info()
            
            # Restore original active config
            if original_active:
                BlockchainConfig.objects.update(is_active=False)
                original_active.is_active = True
                original_active.save()
            
            return {'success': True, 'network_info': network_info}
            
        except Exception as e:
            return {'success': False, 'error': str(e)}
        finally:
            # Clear cache
            cache.delete('blockchain_config')