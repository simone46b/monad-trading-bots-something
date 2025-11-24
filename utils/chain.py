"""
Monad Chain Integration Utilities
"""
from web3 import Web3
from eth_account import Account
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)


class MonadChain:
    """Monad blockchain interaction handler"""
    
    def __init__(self, rpc_url: str, private_key: str):
        self.w3 = Web3(Web3.HTTPProvider(rpc_url))
        self.account = Account.from_key(private_key)
        self.address = self.account.address
        
        if not self.w3.is_connected():
            raise ConnectionError("Failed to connect to Monad RPC")
        
        logger.info(f"Connected to Monad chain. Address: {self.address}")
    
    def get_balance(self) -> float:
        """Get ETH balance in native format"""
        balance_wei = self.w3.eth.get_balance(self.address)
        return self.w3.from_wei(balance_wei, 'ether')
    
    def get_nonce(self) -> int:
        """Get current nonce for address"""
        return self.w3.eth.get_transaction_count(self.address)
    
    def build_transaction(self, to: str, value: float, data: bytes = b'') -> Dict[str, Any]:
        """Build a transaction dictionary"""
        return {
            'to': Web3.to_checksum_address(to),
            'value': self.w3.to_wei(value, 'ether'),
            'data': data,
            'gas': 300000,
            'gasPrice': self.w3.to_wei(1, 'gwei'),
            'nonce': self.get_nonce(),
            'chainId': 10143
        }
    
    def sign_transaction(self, transaction: Dict[str, Any]) -> bytes:
        """Sign a transaction"""
        signed_txn = self.account.sign_transaction(transaction)
        return signed_txn.rawTransaction
    
    def send_transaction(self, signed_txn: bytes) -> str:
        """Send a signed transaction and return tx hash"""
        tx_hash = self.w3.eth.send_raw_transaction(signed_txn)
        logger.info(f"Transaction sent: {tx_hash.hex()}")
        return tx_hash.hex()
    
    def wait_for_receipt(self, tx_hash: str, timeout: int = 120) -> Dict[str, Any]:
        """Wait for transaction receipt"""
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=timeout)
        return receipt
    
    def get_token_balance(self, token_address: str, wallet_address: Optional[str] = None) -> int:
        """Get ERC20 token balance"""
        wallet = wallet_address or self.address
        # ERC20 balanceOf(address) function selector
        function_selector = '0x70a08231'  # balanceOf(address)
        address_padded = wallet[2:].zfill(64)
        data = function_selector + address_padded
        
        result = self.w3.eth.call({
            'to': Web3.to_checksum_address(token_address),
            'data': data
        })
        
        return int(result.hex(), 16)
    
    def estimate_gas(self, transaction: Dict[str, Any]) -> int:
        """Estimate gas for a transaction"""
        try:
            return self.w3.eth.estimate_gas(transaction)
        except Exception as e:
            logger.error(f"Gas estimation failed: {e}")
            return transaction.get('gas', 300000)

