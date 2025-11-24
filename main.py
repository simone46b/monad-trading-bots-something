#!/usr/bin/env python3
"""
Monad Trading Bot - Main Entry Point
"""
import asyncio
import logging
import yaml
import os
from dotenv import load_dotenv
from colorama import init, Fore, Style

from utils.chain import MonadChain
from utils.dex import DEXInterface
from bots.sniper_bot import SniperBot
from bots.volume_bot import VolumeBot
from bots.bundler_bot import BundlerBot

# Initialize colorama
init(autoreset=True)

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bot.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


class TradingBotManager:
    """Manages all trading bots"""
    
    def __init__(self, config_path: str = 'config.yaml'):
        self.config = self.load_config(config_path)
        self.chain = None
        self.dex = None
        self.bots = []
        
    def load_config(self, config_path: str) -> dict:
        """Load configuration from YAML file"""
        try:
            with open(config_path, 'r') as f:
                config = yaml.safe_load(f)
            return config
        except Exception as e:
            logger.error(f"Error loading config: {e}")
            raise
    
    def initialize(self):
        """Initialize chain connection and bots"""
        try:
            # Get private key from environment
            private_key = os.getenv('PRIVATE_KEY')
            if not private_key:
                raise ValueError("PRIVATE_KEY not found in environment variables")
            
            # Get RPC URL
            rpc_url = os.getenv('MONAD_RPC_URL') or self.config['monad']['rpc_url']
            
            # Initialize chain
            print(f"{Fore.CYAN}Connecting to Monad chain...{Style.RESET_ALL}")
            self.chain = MonadChain(rpc_url, private_key)
            
            # Get balance
            balance = self.chain.get_balance()
            print(f"{Fore.GREEN}Connected! Balance: {balance:.4f} ETH{Style.RESET_ALL}")
            
            # Initialize DEX (update with actual router address)
            router_address = self.config.get('dex', {}).get('router_address', '0x0000000000000000000000000000000000000000')
            self.dex = DEXInterface(self.chain.w3, router_address)
            
            # Initialize bots
            if self.config.get('sniper', {}).get('enabled', False):
                sniper = SniperBot(self.chain, self.config['sniper'], self.dex)
                self.bots.append(sniper)
                print(f"{Fore.YELLOW}✓ Sniper Bot initialized{Style.RESET_ALL}")
            
            if self.config.get('volume', {}).get('enabled', False):
                volume = VolumeBot(self.chain, self.config['volume'], self.dex)
                self.bots.append(volume)
                print(f"{Fore.YELLOW}✓ Volume Bot initialized{Style.RESET_ALL}")
            
            if self.config.get('bundler', {}).get('enabled', False):
                bundler = BundlerBot(self.chain, self.config['bundler'])
                self.bots.append(bundler)
                print(f"{Fore.YELLOW}✓ Bundler Bot initialized{Style.RESET_ALL}")
            
            if not self.bots:
                print(f"{Fore.RED}No bots enabled in configuration!{Style.RESET_ALL}")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Initialization error: {e}")
            print(f"{Fore.RED}Initialization failed: {e}{Style.RESET_ALL}")
            return False
    
    def start_all(self):
        """Start all bots"""
        print(f"\n{Fore.CYAN}{'='*50}{Style.RESET_ALL}")
        print(f"{Fore.CYAN}Starting Monad Trading Bot{Style.RESET_ALL}")
        print(f"{Fore.CYAN}{'='*50}{Style.RESET_ALL}\n")
        
        for bot in self.bots:
            bot.start()
        
        print(f"\n{Fore.GREEN}All bots started!{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}Press Ctrl+C to stop{Style.RESET_ALL}\n")
    
    def stop_all(self):
        """Stop all bots"""
        print(f"\n{Fore.YELLOW}Stopping all bots...{Style.RESET_ALL}")
        for bot in self.bots:
            bot.stop()
        print(f"{Fore.GREEN}All bots stopped.{Style.RESET_ALL}")


async def main():
    """Main function"""
    manager = TradingBotManager()
    
    if not manager.initialize():
        return
    
    manager.start_all()
    
    try:
        # Keep the event loop running
        while True:
            await asyncio.sleep(1)
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}Received interrupt signal...{Style.RESET_ALL}")
        manager.stop_all()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print(f"\n{Fore.RED}Bot stopped by user{Style.RESET_ALL}")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        print(f"{Fore.RED}Fatal error: {e}{Style.RESET_ALL}")

