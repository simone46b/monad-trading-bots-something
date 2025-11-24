"""
Bundler Bot - Bundles multiple transactions together
"""
import asyncio
import time
from typing import Dict, Any, List, Optional
from web3 import Web3
from utils.chain import MonadChain
from bots.base_bot import BaseBot
import logging

logger = logging.getLogger(__name__)


class BundlerBot(BaseBot):
    """Bot that bundles multiple transactions together for efficiency"""
    
    def __init__(self, chain: MonadChain, config: Dict[str, Any]):
        super().__init__(chain, config)
        self.max_transactions = config.get('max_transactions', 10)
        self.bundle_timeout = config.get('bundle_timeout', 5)  # seconds
        self.transaction_queue: List[Dict[str, Any]] = []
        self.bundle_lock = asyncio.Lock()
        
    async def add_transaction(self, transaction: Dict[str, Any], priority: int = 0):
        """Add transaction to bundle queue"""
        async with self.bundle_lock:
            self.transaction_queue.append({
                'transaction': transaction,
                'priority': priority,
                'timestamp': time.time()
            })
            # Sort by priority (higher first)
            self.transaction_queue.sort(key=lambda x: x['priority'], reverse=True)
            
            self.log_info(f"Transaction added to bundle queue. Queue size: {len(self.transaction_queue)}")
    
    async def process_bundles(self):
        """Process transaction bundles"""
        self.log_info("Starting bundle processor...")
        
        while self.running:
            try:
                await asyncio.sleep(self.bundle_timeout)
                
                async with self.bundle_lock:
                    if len(self.transaction_queue) > 0:
                        await self.create_and_send_bundle()
                        
            except Exception as e:
                self.log_error(f"Error processing bundles: {e}")
                await asyncio.sleep(5)
    
    async def create_and_send_bundle(self):
        """Create a bundle from queued transactions and send"""
        try:
            if len(self.transaction_queue) == 0:
                return
            
            # Take up to max_transactions
            bundle_size = min(self.max_transactions, len(self.transaction_queue))
            bundle = self.transaction_queue[:bundle_size]
            self.transaction_queue = self.transaction_queue[bundle_size:]
            
            self.log_info(f"Creating bundle with {bundle_size} transactions")
            
            # In a real implementation, you would:
            # 1. Use a bundler service (like Flashbots) if available on Monad
            # 2. Or send transactions in a batch if supported
            # 3. Or use a multicall contract
            
            # For now, we'll send them sequentially but optimized
            await self.send_bundle(bundle)
            
        except Exception as e:
            self.log_error(f"Error creating bundle: {e}")
    
    async def send_bundle(self, bundle: List[Dict[str, Any]]):
        """Send bundled transactions"""
        try:
            # Get current nonce
            base_nonce = self.chain.get_nonce()
            
            # Prepare all transactions with sequential nonces
            signed_transactions = []
            
            for i, bundle_item in enumerate(bundle):
                transaction = bundle_item['transaction'].copy()
                transaction['nonce'] = base_nonce + i
                
                # Estimate gas for each transaction
                try:
                    gas_estimate = self.chain.estimate_gas(transaction)
                    transaction['gas'] = gas_estimate
                except Exception as e:
                    self.log_error(f"Gas estimation failed for transaction {i}: {e}")
                    continue
                
                # Sign transaction
                signed_txn = self.chain.sign_transaction(transaction)
                signed_transactions.append(signed_txn)
            
            # Send all transactions
            tx_hashes = []
            for signed_txn in signed_transactions:
                try:
                    tx_hash = self.chain.send_transaction(signed_txn)
                    tx_hashes.append(tx_hash)
                except Exception as e:
                    self.log_error(f"Error sending transaction: {e}")
            
            if tx_hashes:
                self.log_info(f"Bundle sent with {len(tx_hashes)} transactions: {tx_hashes}")
                
                # Wait for all receipts
                await self.wait_for_bundle_receipts(tx_hashes)
            else:
                self.log_error("No transactions were sent in bundle")
                
        except Exception as e:
            self.log_error(f"Error sending bundle: {e}")
    
    async def wait_for_bundle_receipts(self, tx_hashes: List[str]):
        """Wait for all transactions in bundle to be confirmed"""
        try:
            tasks = []
            for tx_hash in tx_hashes:
                task = asyncio.create_task(
                    self.wait_for_receipt_async(tx_hash)
                )
                tasks.append(task)
            
            # Wait for all receipts
            receipts = await asyncio.gather(*tasks, return_exceptions=True)
            
            successful = sum(1 for r in receipts if isinstance(r, dict) and r.get('status') == 1)
            failed = len(receipts) - successful
            
            self.log_info(f"Bundle confirmation: {successful} successful, {failed} failed")
            
        except Exception as e:
            self.log_error(f"Error waiting for bundle receipts: {e}")
    
    async def wait_for_receipt_async(self, tx_hash: str) -> Dict[str, Any]:
        """Async wrapper for waiting for receipt"""
        loop = asyncio.get_event_loop()
        receipt = await loop.run_in_executor(
            None,
            lambda: self.chain.wait_for_receipt(tx_hash, timeout=120)
        )
        return receipt
    
    def get_queue_size(self) -> int:
        """Get current queue size"""
        return len(self.transaction_queue)
    
    def clear_queue(self):
        """Clear the transaction queue"""
        async def _clear():
            async with self.bundle_lock:
                self.transaction_queue.clear()
                self.log_info("Transaction queue cleared")
        
        asyncio.create_task(_clear())
    
    def start(self):
        """Start the bundler bot"""
        if not self.is_enabled():
            self.log_info("Bundler bot is disabled")
            return
        
        self.running = True
        self.log_info("Starting Bundler Bot...")
        asyncio.create_task(self.process_bundles())
    
    def stop(self):
        """Stop the bundler bot"""
        self.running = False
        self.log_info("Stopping Bundler Bot...")
        
        # Process remaining queue before stopping
        if len(self.transaction_queue) > 0:
            self.log_info(f"Processing remaining {len(self.transaction_queue)} transactions...")
            asyncio.create_task(self.create_and_send_bundle())

