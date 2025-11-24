"""
Volume Bot - Trades based on volume patterns
"""
import asyncio
import time
from typing import Dict, Any, List, Optional
from utils.chain import MonadChain
from utils.dex import DEXInterface
from bots.base_bot import BaseBot
import logging

logger = logging.getLogger(__name__)


class VolumeBot(BaseBot):
    """Volume-based trading bot"""
    
    def __init__(self, chain: MonadChain, config: Dict[str, Any], dex: DEXInterface):
        super().__init__(chain, config)
        self.dex = dex
        self.min_volume_24h = config.get('min_volume_24h', 50000)
        self.volume_spike_threshold = config.get('volume_spike_threshold', 2.0)
        self.buy_percentage = config.get('buy_percentage', 0.1)
        self.sell_percentage = config.get('sell_percentage', 0.2)
        self.tracked_tokens = {}  # token_address -> volume_data
        self.positions = {}  # token_address -> position_data
        
    async def monitor_volume(self):
        """Monitor volume for tracked tokens"""
        self.log_info("Starting volume monitoring...")
        
        while self.running:
            try:
                # Get tokens to monitor (in production, this would be from a list or API)
                tokens_to_check = await self.get_tokens_to_monitor()
                
                for token_address in tokens_to_check:
                    volume_data = await self.get_volume_data(token_address)
                    
                    if volume_data:
                        await self.analyze_volume(token_address, volume_data)
                
                await asyncio.sleep(30)  # Check every 30 seconds
                
            except Exception as e:
                self.log_error(f"Error monitoring volume: {e}")
                await asyncio.sleep(60)
    
    async def get_tokens_to_monitor(self) -> List[str]:
        """Get list of tokens to monitor"""
        # In production, this would:
        # 1. Fetch trending tokens from DEX
        # 2. Filter by minimum volume
        # 3. Return list of addresses
        
        # Placeholder - return empty list
        return []
    
    async def get_volume_data(self, token_address: str) -> Optional[Dict[str, Any]]:
        """Get volume data for a token"""
        try:
            # In production, this would query:
            # - 24h volume from DEX API
            # - Current volume rate
            # - Historical volume averages
            
            # Placeholder structure
            volume_data = {
                'volume_24h': 0.0,
                'volume_1h': 0.0,
                'volume_avg_24h': 0.0,
                'price': 0.0,
                'timestamp': time.time()
            }
            
            # Store in tracked tokens
            if token_address not in self.tracked_tokens:
                self.tracked_tokens[token_address] = []
            
            self.tracked_tokens[token_address].append(volume_data)
            
            # Keep only last 24 hours of data
            cutoff_time = time.time() - 86400
            self.tracked_tokens[token_address] = [
                v for v in self.tracked_tokens[token_address]
                if v['timestamp'] > cutoff_time
            ]
            
            return volume_data
            
        except Exception as e:
            self.log_error(f"Error getting volume data for {token_address}: {e}")
            return None
    
    async def analyze_volume(self, token_address: str, volume_data: Dict[str, Any]):
        """Analyze volume patterns and execute trades"""
        try:
            volume_24h = volume_data.get('volume_24h', 0)
            
            # Check minimum volume requirement
            if volume_24h < self.min_volume_24h:
                return
            
            # Calculate volume spike
            historical_data = self.tracked_tokens.get(token_address, [])
            if len(historical_data) < 2:
                return
            
            avg_volume = sum(v['volume_1h'] for v in historical_data[-24:]) / min(24, len(historical_data))
            current_volume = volume_data.get('volume_1h', 0)
            
            if avg_volume > 0:
                volume_ratio = current_volume / avg_volume
                
                # Detect volume spike
                if volume_ratio >= self.volume_spike_threshold:
                    self.log_info(f"Volume spike detected for {token_address}: {volume_ratio:.2f}x")
                    
                    # Check if we should buy
                    if token_address not in self.positions:
                        await self.execute_buy(token_address, volume_data)
                    else:
                        # Already have position, consider adding or selling
                        await self.manage_position(token_address, volume_data)
                
                # Detect volume drop (potential sell signal)
                elif volume_ratio < 0.5 and token_address in self.positions:
                    self.log_info(f"Volume drop detected for {token_address}: {volume_ratio:.2f}x")
                    await self.consider_sell(token_address, volume_data)
                    
        except Exception as e:
            self.log_error(f"Error analyzing volume for {token_address}: {e}")
    
    async def execute_buy(self, token_address: str, volume_data: Dict[str, Any]):
        """Execute buy order based on volume signal"""
        try:
            balance = self.get_balance()
            buy_amount = balance * self.buy_percentage
            
            if buy_amount < 0.001:  # Minimum buy amount
                self.log_info(f"Insufficient balance for buy: {balance} ETH")
                return
            
            self.log_info(f"Executing volume-based buy: {token_address}, Amount: {buy_amount} ETH")
            
            # In production, execute actual DEX swap
            # For now, just log the action
            
            # Store position
            self.positions[token_address] = {
                'buy_amount': buy_amount,
                'buy_price': volume_data.get('price', 0),
                'timestamp': time.time(),
                'volume_at_buy': volume_data.get('volume_24h', 0)
            }
            
        except Exception as e:
            self.log_error(f"Error executing buy: {e}")
    
    async def manage_position(self, token_address: str, volume_data: Dict[str, Any]):
        """Manage existing position"""
        try:
            position = self.positions.get(token_address)
            if not position:
                return
            
            # Check if volume continues to increase (hold)
            # Or if volume starts decreasing (consider partial sell)
            current_volume = volume_data.get('volume_24h', 0)
            buy_volume = position.get('volume_at_buy', 0)
            
            if buy_volume > 0:
                volume_change = (current_volume - buy_volume) / buy_volume
                
                # If volume dropped significantly, consider selling
                if volume_change < -0.3:  # 30% drop
                    await self.consider_sell(token_address, volume_data)
                    
        except Exception as e:
            self.log_error(f"Error managing position: {e}")
    
    async def consider_sell(self, token_address: str, volume_data: Dict[str, Any]):
        """Consider selling position"""
        try:
            if token_address not in self.positions:
                return
            
            position = self.positions[token_address]
            current_price = volume_data.get('price', 0)
            buy_price = position.get('buy_price', 0)
            
            if buy_price == 0:
                return
            
            # Calculate PnL
            pnl_percent = ((current_price - buy_price) / buy_price) * 100
            
            # Sell if profit or if volume dropped significantly
            if pnl_percent > 5 or pnl_percent < -10:  # 5% profit or 10% loss
                await self.execute_sell(token_address, volume_data)
                
        except Exception as e:
            self.log_error(f"Error considering sell: {e}")
    
    async def execute_sell(self, token_address: str, volume_data: Dict[str, Any]):
        """Execute sell order"""
        try:
            if token_address not in self.positions:
                return
            
            position = self.positions[token_address]
            self.log_info(f"Executing volume-based sell: {token_address}")
            
            # In production, execute actual DEX swap
            # Calculate sell amount based on sell_percentage
            
            # Remove position
            del self.positions[token_address]
            
        except Exception as e:
            self.log_error(f"Error executing sell: {e}")
    
    def start(self):
        """Start the volume bot"""
        if not self.is_enabled():
            self.log_info("Volume bot is disabled")
            return
        
        self.running = True
        self.log_info("Starting Volume Bot...")
        asyncio.create_task(self.monitor_volume())
    
    def stop(self):
        """Stop the volume bot"""
        self.running = False
        self.log_info("Stopping Volume Bot...")

