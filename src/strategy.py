"""
strategy.py - Strategic phase management for the Kaggriculture agent.
"""

from src.gamestate import GameState


class Strategy:
    """
    Manages strategic phases and adapts behavior accordingly.
    """
    
    PHASE_EARLY = "EARLY"
    PHASE_MID = "MID"
    PHASE_LATE = "LATE"
    PHASE_LIQUIDATE = "LIQUIDATE"
    
    def __init__(self):
        self.phase = self.PHASE_EARLY
        self.day = 0
        self.hour = 0
        self.money = 3000
        self.turns_per_day = 24
    
    def update(self, state: GameState):
        """Update phase based on current state."""
        self.day = state.day
        self.hour = state.hour
        self.money = state.money
        
        remaining_hours = self.turns_per_day - state.hour
        remaining_days = 29 - state.day
        remaining_turns = remaining_days * self.turns_per_day + remaining_hours
        
        if remaining_turns < 50:
            self.phase = self.PHASE_LIQUIDATE
        elif state.day < 10:
            self.phase = self.PHASE_EARLY
        elif state.day < 20:
            self.phase = self.PHASE_MID
        else:
            self.phase = self.PHASE_LATE
    
    def is_liquidating(self) -> bool:
        return self.phase == self.PHASE_LIQUIDATE
    
    def is_late(self) -> bool:
        return self.phase in (self.PHASE_LATE, self.PHASE_LIQUIDATE)
    
    def is_early(self) -> bool:
        return self.phase == self.PHASE_EARLY
    
    def should_use_fertilizer(self, state: GameState) -> bool:
        """Determine if we should use fertilizer."""
        if state.shed.get("FERTILIZER", 0) <= 0:
            return False
        
        if self.phase == self.PHASE_LIQUIDATE:
            return False
        
        if self.phase == self.PHASE_EARLY:
            return True
        
        if self.phase == self.PHASE_MID and self.money > 500:
            return True
        
        return False
    
    def should_sell_now(self, product: str, price: int, state: GameState) -> bool:
        """Determine if we should sell a product now."""
        from src.constants import CROP_CONFIG
        
        if self.phase == self.PHASE_LIQUIDATE:
            return True
        
        base_price = CROP_CONFIG.get(product, {}).get("base_price", 25)
        
        if price > base_price * 1.5:
            return True
        
        amount = state.shed.get(product, 0)
        if amount > 15:
            return True
        
        if self.phase == self.PHASE_LATE and price > base_price * 1.2:
            return True
        
        return False


# Global instance
strategy = Strategy()