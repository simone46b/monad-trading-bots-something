"""
Base Bot Class
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
import logging
from utils.chain import MonadChain

logger = logging.getLogger(__name__)


class BaseBot(ABC):
    """Base class for all trading bots"""
    
    def __init__(self, chain: MonadChain, config: Dict[str, Any]):
        self.chain = chain
        self.config = config
        self.enabled = config.get('enabled', True)
        self.running = False
        
    @abstractmethod
    def start(self):
        """Start the bot"""
        pass
    
    @abstractmethod
    def stop(self):
        """Stop the bot"""
        pass
    
    def is_enabled(self) -> bool:
        """Check if bot is enabled"""
        return self.enabled
    
    def get_balance(self) -> float:
        """Get wallet balance"""
        return self.chain.get_balance()
    
    def log_info(self, message: str):
        """Log info message"""
        logger.info(f"[{self.__class__.__name__}] {message}")
    
    def log_error(self, message: str):
        """Log error message"""
        logger.error(f"[{self.__class__.__name__}] {message}")

