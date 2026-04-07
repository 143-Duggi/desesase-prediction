import hashlib
import json
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from django.contrib.auth.models import User
from django.conf import settings
from django.db import transaction
from .models import ActivityLog, LogBatch, BlockchainConfig

logger = logging.getLogger(__name__)


class HybridLogger:
    """
    Hybrid logging system that stores logs in database and verifies them on blockchain
    """
    
    BATCH_SIZE = 10  # Number of logs per batch
    
    @staticmethod
    def get_client_info(request) -> Dict[str, Any]:
        """Extract client information from request"""
        client_info = {}
        if request:
            client_info['ip_address'] = request.META.get('REMOTE_ADDR')
            client_info['user_agent'] = request.META.get('HTTP_USER_AGENT', '')
            client_info['session_key'] = request.session.session_key
        return client_info
    
    @staticmethod
    def calculate_log_hash(log_data: Dict[str, Any]) -> str:
        """Calculate SHA256 hash of log data"""
        # Create a deterministic string representation
        hash_string = f"{log_data.get('user_id', '')}{log_data.get('log_type', '')}" \
                     f"{log_data.get('action_category', '')}{log_data.get('action_description', '')}" \
                     f"{log_data.get('timestamp', '')}{log_data.get('target_model', '')}" \
                     f"{log_data.get('target_id', '')}"
        
        return hashlib.sha256(hash_string.encode()).hexdigest()
    
    @staticmethod
    def calculate_merkle_root(hashes: List[str]) -> str:
        """Calculate Merkle root from a list of hashes"""
        if not hashes:
            return ""
        
        if len(hashes) == 1:
            return hashes[0]
        
        # Ensure even number of hashes by duplicating the last one if needed
        if len(hashes) % 2 == 1:
            hashes = hashes + [hashes[-1]]
        
        # Build the tree level by level
        current_level = hashes[:]
        
        while len(current_level) > 1:
            next_level = []
            
            for i in range(0, len(current_level), 2):
                left = current_level[i]
                right = current_level[i + 1] if i + 1 < len(current_level) else left
                
                # Hash the concatenation of left and right
                combined = left + right
                next_hash = hashlib.sha256(combined.encode()).hexdigest()
                next_level.append(next_hash)
            
            current_level = next_level
        
        return current_level[0]
    
    @classmethod
    def log_activity(cls, 
                    user: Optional[User],
                    log_type: str,
                    action_category: str,
                    action_description: str,
                    request=None,
                    target_model: Optional[str] = None,
                    target_id: Optional[int] = None,
                    metadata: Optional[Dict[str, Any]] = None) -> ActivityLog:
        """
        Log an activity to the database
        """
        try:
            client_info = cls.get_client_info(request)
            
            log_data = {
                'user_id': user.id if user else None,
                'log_type': log_type,
                'action_category': action_category,
                'action_description': action_description,
                'target_model': target_model,
                'target_id': target_id,
                'timestamp': datetime.now().isoformat(),
                'metadata': metadata or {}
            }
            
            log_hash = cls.calculate_log_hash(log_data)
            
            activity_log = ActivityLog.objects.create(
                user=user,
                log_type=log_type,
                action_category=action_category,
                action_description=action_description,
                target_model=target_model,
                target_id=target_id,
                ip_address=client_info.get('ip_address'),
                user_agent=client_info.get('user_agent'),
                session_key=client_info.get('session_key'),
                metadata=metadata or {},
                log_hash=log_hash
            )
            
            # Check if we need to create a new batch
            cls._check_batch_creation()
            
            return activity_log
            
        except Exception as e:
            logger.error(f"Failed to log activity: {str(e)}")
            raise
    
    @classmethod  
    def _check_batch_creation(cls):
        """Check if we should create a new batch"""
        unbatched_logs = ActivityLog.objects.filter(log_hash__isnull=False, merkle_root__isnull=True).order_by('log_id')
        
        if unbatched_logs.count() >= cls.BATCH_SIZE:
            cls._create_batch(unbatched_logs[:cls.BATCH_SIZE])
    
    @classmethod
    def _create_batch(cls, logs) -> LogBatch:
        """Create a batch from a list of logs"""
        if not logs:
            return None
            
        logs_list = list(logs)
        log_hashes = [log.log_hash for log in logs_list]
        merkle_root = cls.calculate_merkle_root(log_hashes)
        
        # Create the batch
        batch = LogBatch.objects.create(
            start_log_id=logs_list[0].log_id,
            end_log_id=logs_list[-1].log_id,
            merkle_root=merkle_root
        )
        
        # Update logs with the batch reference and merkle root
        ActivityLog.objects.filter(
            log_id__in=[log.log_id for log in logs_list]
        ).update(merkle_root=merkle_root, batch=batch)
        
        logger.info(f"Created batch {batch.batch_id} with {len(logs_list)} logs")
        
        # Try to submit to blockchain if configured
        try:
            cls._submit_batch_to_blockchain(batch)
        except Exception as e:
            logger.warning(f"Failed to submit batch to blockchain: {str(e)}")
        
        return batch
    
    @classmethod
    def _submit_batch_to_blockchain(cls, batch: LogBatch):
        """Submit a batch to the blockchain"""
        try:
            from .blockchain_service import BlockchainService, InsufficientFundsError, NetworkError, ContractError
            service = BlockchainService()
            tx_hash = service.submit_log_hash(batch.merkle_root)
            
            batch.blockchain_tx_hash = tx_hash
            batch.verification_status = 'CONFIRMED'
            batch.save()
            
            logger.info(f"Submitted batch {batch.batch_id} to blockchain: {tx_hash}")
            
        except InsufficientFundsError as e:
            error_msg = f"Insufficient MATIC funds: need {e.required/10**18:.6f} MATIC, have {e.balance/10**18:.6f} MATIC. Get free testnet MATIC at https://faucet.polygon.technology/"
            batch.verification_status = 'INSUFFICIENT_FUNDS'
            batch.error_message = error_msg
            batch.save()
            logger.warning(f"Batch {batch.batch_id} submission failed - insufficient funds: {error_msg}")
            
        except NetworkError as e:
            error_msg = f"Network connection error: {str(e)}"
            batch.verification_status = 'NETWORK_ERROR'
            batch.error_message = error_msg
            batch.save()
            logger.error(f"Batch {batch.batch_id} submission failed - network error: {error_msg}")
            
        except ContractError as e:
            error_msg = f"Smart contract error: {str(e)}"
            batch.verification_status = 'CONTRACT_ERROR'
            batch.error_message = error_msg
            batch.save()
            logger.error(f"Batch {batch.batch_id} submission failed - contract error: {error_msg}")
            
        except Exception as e:
            error_msg = f"Unknown blockchain error: {str(e)}"
            batch.verification_status = 'FAILED'
            batch.error_message = error_msg
            batch.save()
            logger.error(f"Batch {batch.batch_id} submission failed: {error_msg}")
    
    @classmethod
    def create_batch_if_needed(cls) -> Optional[LogBatch]:
        """Create a new batch if there are enough unbatched logs"""
        unbatched_logs = ActivityLog.objects.filter(log_hash__isnull=False, merkle_root__isnull=True).order_by('log_id')
        
        if unbatched_logs.count() >= cls.BATCH_SIZE:
            return cls._create_batch(unbatched_logs[:cls.BATCH_SIZE])
        
        return None
    
    @classmethod
    def log_admin_login(cls, user: User, request, success: bool = True):
        """Log admin login attempts"""
        description = f"Admin login {'successful' if success else 'failed'}"
        return cls.log_activity(
            user=user if success else None,
            log_type='ADMIN_LOGIN',
            action_category='LOGIN',
            action_description=description,
            request=request,
            metadata={'success': success}
        )
    
    @classmethod
    def log_admin_action(cls, user: User, action: str, description: str, request=None, 
                        target_model: str = None, target_id: int = None, metadata: Dict = None):
        """Log admin actions"""
        return cls.log_activity(
            user=user,
            log_type='ADMIN_ACTION',
            action_category=action.upper(),
            action_description=description,
            request=request,
            target_model=target_model,
            target_id=target_id,
            metadata=metadata
        )
    
    @classmethod
    def log_doctor_action(cls, user: User, action: str, description: str, request=None,
                         target_model: str = None, target_id: int = None, metadata: Dict = None):
        """Log doctor actions"""
        return cls.log_activity(
            user=user,
            log_type='DOCTOR_ACTION',
            action_category=action.upper(),
            action_description=description,
            request=request,
            target_model=target_model,
            target_id=target_id,
            metadata=metadata
        )
    
    @classmethod
    def log_patient_action(cls, user: User, action: str, description: str, request=None,
                          target_model: str = None, target_id: int = None, metadata: Dict = None):
        """Log patient actions"""
        return cls.log_activity(
            user=user,
            log_type='PATIENT_ACTION',
            action_category=action.upper(),
            action_description=description,
            request=request,
            target_model=target_model,
            target_id=target_id,
            metadata=metadata
        )
    
    @classmethod
    def check_and_submit_to_blockchain(cls):
        """Check if we have 10 unverified logs and submit to blockchain"""
        unverified_count = ActivityLog.objects.filter(is_verified=False).count()
        
        if unverified_count >= 10:
            try:
                cls.submit_logs_to_blockchain()
            except Exception as e:
                logger.error(f"Failed to submit logs to blockchain: {str(e)}")
    
    @classmethod
    def submit_logs_to_blockchain(cls):
        """Submit a batch of logs to blockchain"""
        from .blockchain_service import BlockchainService
        
        with transaction.atomic():
            # Get the oldest 10 unverified logs
            logs = ActivityLog.objects.filter(is_verified=False).order_by('log_id')[:10]
            
            if not logs:
                return
            
            # Calculate Merkle root
            merkle_root = cls.calculate_merkle_root([log.log_hash for log in logs])
            
            # Create log batch
            log_batch = LogBatch.objects.create(
                start_log_id=logs.first().log_id,
                end_log_id=logs.last().log_id,
                merkle_root=merkle_root
            )
            
            try:
                # Submit to blockchain
                blockchain_service = BlockchainService()
                tx_hash = blockchain_service.submit_log_hash(merkle_root)
                
                # Update batch with transaction hash
                log_batch.blockchain_tx_hash = tx_hash
                log_batch.save()
                
                # Update logs as verified
                for log in logs:
                    log.is_verified = True
                    log.blockchain_tx_hash = tx_hash
                    log.merkle_root = merkle_root
                    log.save()
                
                logger.info(f"Submitted log batch {log_batch.batch_id} to blockchain: {tx_hash}")
                
            except Exception as e:
                logger.error(f"Failed to submit to blockchain: {str(e)}")
                log_batch.verification_status = 'FAILED'
                log_batch.save()
                raise
    
    @staticmethod
    def calculate_merkle_root(hashes: List[str]) -> str:
        """Calculate Merkle root from list of hashes"""
        if not hashes:
            return ""
        
        if len(hashes) == 1:
            return hashes[0]
        
        # Pad with the last hash if odd number
        if len(hashes) % 2 == 1:
            hashes.append(hashes[-1])
        
        next_level = []
        for i in range(0, len(hashes), 2):
            combined = hashes[i] + hashes[i + 1]
            next_level.append(hashlib.sha256(combined.encode()).hexdigest())
        
        return HybridLogger.calculate_merkle_root(next_level)
    
    @classmethod
    def verify_log_integrity(cls, log_id: int) -> bool:
        """Verify the integrity of a specific log"""
        try:
            log = ActivityLog.objects.get(log_id=log_id)
            
            # Recalculate hash
            log_data = {
                'user_id': log.user.id if log.user else None,
                'log_type': log.log_type,
                'action_category': log.action_category,
                'action_description': log.action_description,
                'timestamp': log.timestamp.isoformat(),
                'target_model': log.target_model,
                'target_id': log.target_id
            }
            
            calculated_hash = cls.calculate_log_hash(log_data)
            return calculated_hash == log.log_hash
            
        except ActivityLog.DoesNotExist:
            return False
        except Exception as e:
            logger.error(f"Error verifying log {log_id}: {str(e)}")
            return False
    
    @classmethod
    def verify_blockchain_batch(cls, batch_id: int) -> Dict[str, Any]:
        """Verify a batch of logs against blockchain"""
        from .blockchain_service import BlockchainService
        
        try:
            batch = LogBatch.objects.get(batch_id=batch_id)
            blockchain_service = BlockchainService()
            
            # Get the hash from blockchain
            blockchain_hash = blockchain_service.get_log_hash(batch.blockchain_tx_hash)
            
            # Compare with stored Merkle root
            is_valid = blockchain_hash == batch.merkle_root
            
            if is_valid:
                batch.verification_status = 'CONFIRMED'
                batch.verified_at = datetime.now()
                batch.save()
            
            return {
                'is_valid': is_valid,
                'blockchain_hash': blockchain_hash,
                'stored_hash': batch.merkle_root,
                'batch_id': batch_id
            }
            
        except Exception as e:
            logger.error(f"Error verifying blockchain batch {batch_id}: {str(e)}")
            return {'is_valid': False, 'error': str(e)}

    @classmethod
    def get_log_count(cls):
        """Get total number of logs in the database"""
        return ActivityLog.objects.count()
    
    @classmethod
    def get_recent_batches(cls, limit=5):
        """Get recent log batches"""
        return LogBatch.objects.order_by('-created_at')[:limit]
    
    @classmethod
    def verify_batch_integrity(cls, batch):
        """Verify the integrity of a log batch by recalculating its Merkle root"""
        try:
            # Get all logs for this batch using the relationship
            logs = batch.logs.all().order_by('log_id')
            
            if not logs.exists():
                logger.warning(f"No logs found for batch {batch.batch_id}")
                return False
            
            # Recalculate the Merkle root
            log_hashes = []
            for log in logs:
                if log.log_hash:
                    log_hashes.append(log.log_hash)
            
            if not log_hashes:
                logger.warning(f"No valid log hashes found for batch {batch.batch_id}")
                return False
            
            calculated_root = cls.calculate_merkle_root(log_hashes)
            
            # Compare with stored Merkle root
            is_valid = calculated_root == batch.merkle_root
            
            if not is_valid:
                logger.warning(f"Batch {batch.batch_id} integrity check failed")
                logger.warning(f"Stored root: {batch.merkle_root}")
                logger.warning(f"Calculated root: {calculated_root}")
            
            return is_valid
            
        except Exception as e:
            logger.error(f"Error verifying batch integrity: {e}")
            return False


# Decorator for automatic logging
def log_action(log_type: str, action_category: str, description_template: str = None):
    """Decorator to automatically log function calls"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            # Extract request and user from common patterns
            request = None
            user = None
            
            # Try to find request in args or kwargs
            for arg in args:
                if hasattr(arg, 'user') and hasattr(arg, 'META'):
                    request = arg
                    if hasattr(request, 'user') and request.user.is_authenticated:
                        user = request.user
                    break
            
            # Generate description
            description = description_template or f"{func.__name__} executed"
            if callable(description_template):
                description = description_template(*args, **kwargs)
            
            try:
                result = func(*args, **kwargs)
                
                # Log successful action
                if user:
                    HybridLogger.log_activity(
                        user=user,
                        log_type=log_type,
                        action_category=action_category,
                        action_description=description,
                        request=request
                    )
                
                return result
                
            except Exception as e:
                # Log failed action
                if user:
                    HybridLogger.log_activity(
                        user=user,
                        log_type=log_type,
                        action_category=action_category,
                        action_description=f"{description} - FAILED: {str(e)}",
                        request=request,
                        metadata={'error': str(e), 'success': False}
                    )
                raise
        
        return wrapper
    return decorator