"""
Sniper Bot - Buys tokens immediately on launch
"""
import asyncio
import time
from typing import Dict, Any, Optional
from web3 import Web3
from utils.chain import MonadChain
from utils.dex import DEXInterface
from bots.base_bot import BaseBot
import logging

logger = logging.getLogger(__name__)


class SniperBot(BaseBot):
    """Sniper bot that buys tokens immediately when they launch"""
    
    def __init__(self, chain: MonadChain, config: Dict[str, Any], dex: DEXInterface):
        super().__init__(chain, config)
        self.dex = dex
        self.max_slippage = config.get('max_slippage', 5)
        self.min_liquidity = config.get('min_liquidity', 10000)
        self.max_buy_amount = config.get('max_buy_amount', 1.0)
        self.auto_sell = config.get('auto_sell', True)
        self.profit_target = config.get('profit_target', 50)
        self.stop_loss = config.get('stop_loss', 20)
        self.positions = {}  # token_address -> position_data
        
    async def monitor_new_pairs(self):
        """Monitor for new token pairs"""
        self.log_info("Starting to monitor for new token pairs...")
        
        while self.running:
            try:
                # In production, this would listen to DEX factory events
                # For now, we'll use a placeholder that checks periodically
                new_tokens = await self.detect_new_tokens()
                
                for token in new_tokens:
                    if await self.should_snipe(token):
                        await self.execute_snipe(token)
                
                await asyncio.sleep(1)  # Check every second
                
            except Exception as e:
                self.log_error(f"Error monitoring pairs: {e}")
                await asyncio.sleep(5)
    
    async def detect_new_tokens(self) -> list:
        """Detect newly launched tokens"""
        # Placeholder - in production, this would:
        # 1. Listen to PairCreated events from DEX factory
        # 2. Filter for new pairs
        # 3. Return list of token addresses
        
        # For demo purposes, return empty list
        # In production, implement actual event listening
        return []
    
    async def should_snipe(self, token_address: str) -> bool:
        """Determine if we should snipe this token"""
        try:
            # Check liquidity
            liquidity_info = self.dex.get_liquidity(token_address, "")
            total_liquidity = liquidity_info.get('total_liquidity', 0)
            
            if total_liquidity < self.min_liquidity:
                self.log_info(f"Token {token_address} has insufficient liquidity: ${total_liquidity}")
                return False
            
            # Check if we have enough balance
            balance = self.get_balance()
            if balance < self.max_buy_amount:
                self.log_info(f"Insufficient balance: {balance} ETH")
                return False
            
            # Additional checks can be added here:
            # - Token contract verification
            # - Honeypot detection
            # - Owner checks
            
            return True
            
        except Exception as e:
            self.log_error(f"Error checking token {token_address}: {e}")
            return False
    
    async def execute_snipe(self, token_address: str):
        """Execute snipe buy"""
        try:
            self.log_info(f"Sniping token: {token_address}")
            
            # Get WETH address (or native ETH handling)
            weth_address = "0x0000000000000000000000000000000000000000"  # Update with actual WETH
            path = [weth_address, token_address]
            
            # Calculate buy amount
            buy_amount = min(self.max_buy_amount, self.get_balance() * 0.95)
            
            # Get expected output with slippage
            amount_in_wei = Web3.to_wei(buy_amount, 'ether')
            amounts_out = self.dex.get_amounts_out(amount_in_wei, path)
            amount_out_min = int(amounts_out[-1] * (100 - self.max_slippage) / 100)
            
            # Build transaction
            deadline = int(time.time()) + 300  # 5 minutes
            swap_data = self.dex.encode_swap_exact_eth_for_tokens(
                amount_out_min,
                path,
                self.chain.address,
                deadline
            )
            
            transaction = self.chain.build_transaction(
                to=self.dex.router_address,
                value=buy_amount,
                data=swap_data
            )
            
            # Estimate and update gas
            gas_estimate = self.chain.estimate_gas(transaction)
            transaction['gas'] = gas_estimate
            
            # Sign and send
            signed_txn = self.chain.sign_transaction(transaction)
            tx_hash = self.chain.send_transaction(signed_txn)
            
            # Wait for confirmation
            receipt = self.chain.wait_for_receipt(tx_hash)
            
            if receipt['status'] == 1:
                self.log_info(f"Successfully sniped {token_address}. TX: {tx_hash}")
                
                # Store position
                self.positions[token_address] = {
                    'buy_tx': tx_hash,
                    'buy_amount': buy_amount,
                    'token_amount': amounts_out[-1],
                    'buy_price': buy_amount / (amounts_out[-1] / 1e18),
                    'timestamp': time.time()
                }
                
                # Start monitoring for sell if auto_sell enabled
                if self.auto_sell:
                    asyncio.create_task(self.monitor_position(token_address))
            else:
                self.log_error(f"Snipe failed for {token_address}. TX: {tx_hash}")
                
        except Exception as e:
            self.log_error(f"Error executing snipe: {e}")
    
    async def monitor_position(self, token_address: str):
        """Monitor position and execute sell if conditions met"""
        if token_address not in self.positions:
            return
        
        position = self.positions[token_address]
        
        while self.running and token_address in self.positions:
            try:
                # Get current price
                current_price = await self.get_current_price(token_address)
                buy_price = position['buy_price']
                
                # Calculate profit/loss percentage
                pnl_percent = ((current_price - buy_price) / buy_price) * 100
                
                # Check profit target
                if pnl_percent >= self.profit_target:
                    self.log_info(f"Profit target reached ({pnl_percent:.2f}%) for {token_address}")
                    await self.execute_sell(token_address)
                    break
                
                # Check stop loss
                if pnl_percent <= -self.stop_loss:
                    self.log_error(f"Stop loss triggered ({pnl_percent:.2f}%) for {token_address}")
                    await self.execute_sell(token_address)
                    break
                
                await asyncio.sleep(5)  # Check every 5 seconds
                
            except Exception as e:
                self.log_error(f"Error monitoring position {token_address}: {e}")
                await asyncio.sleep(10)
    
    async def get_current_price(self, token_address: str) -> float:
        """Get current token price"""
        # Placeholder - implement actual price fetching from DEX
        # This would query the DEX pair reserves
        return 0.0
    
    async def execute_sell(self, token_address: str):
        """Execute sell order"""
        try:
            if token_address not in self.positions:
                return
            
            position = self.positions[token_address]
            self.log_info(f"Selling {token_address}...")
            
            # Get token balance
            token_balance = self.chain.get_token_balance(token_address)
            
            if token_balance == 0:
                self.log_error(f"No tokens to sell for {token_address}")
                del self.positions[token_address]
                return
            
            # Build sell transaction (swap tokens for ETH)
            # Implementation similar to execute_snipe but reversed
            
            # For now, just log
            self.log_info(f"Would sell {token_balance} tokens of {token_address}")
            
            # Remove position after sell
            del self.positions[token_address]
            
        except Exception as e:
            self.log_error(f"Error executing sell: {e}")
    
    def start(self):
        """Start the sniper bot"""
        if not self.is_enabled():
            self.log_info("Sniper bot is disabled")
            return
        
        self.running = True
        self.log_info("Starting Sniper Bot...")
        asyncio.create_task(self.monitor_new_pairs())
    
    def stop(self):
        """Stop the sniper bot"""
        self.running = False
        self.log_info("Stopping Sniper Bot...")

