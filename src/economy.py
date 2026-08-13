"""
economy.py - Economic calculation engine for the Kaggriculture agent.
"""

from typing import Dict, Optional
from src.gamestate import GameState
from src.constants import (
    WHEAT, CARROT, TOMATO, STRAWBERRY, MELON,
    CROP_CONFIG, FERTILIZER
)


class EconomyEngine:
    """
    Calculates economic values for all possible actions.
    """
    
    def __init__(self):
        self.day = 0
        self.hour = 0
        self.money = 3000
        self.season_days = 30
        self.turns_per_day = 24
    
    def update_state(self, state: GameState):
        """Update internal state from GameState."""
        self.day = state.day
        self.hour = state.hour
        self.money = state.money
    
    def get_remaining_days(self) -> int:
        """Calculate remaining days in the episode."""
        return self.season_days - self.day
    
    def get_remaining_turns(self) -> int:
        """Calculate remaining turns in the episode."""
        remaining_hours = self.turns_per_day - self.hour
        remaining_days = self.season_days - self.day - 1
        return remaining_days * self.turns_per_day + remaining_hours
    
    def crop_profit_estimate(self, crop: str, state: GameState) -> float:
        """Estimate the profit from planting a specific crop now."""
        config = CROP_CONFIG.get(crop)
        if not config:
            return -9999
        
        remaining_days = self.get_remaining_days()
        growth_time = config.get("first_yield_day", 10)
        
        if remaining_days < growth_time:
            return -9999
        
        seed_cost = config.get("seed_cost", 10)
        price = state.prices.get(crop, config.get("base_price", 25))
        max_yield = config.get("max_yield", 4)
        
        expected_revenue = max_yield * price
        profit = expected_revenue - seed_cost
        
        return profit
    
    def harvest_value(self, tile, state: GameState) -> float:
        """Calculate the value of harvesting a plant immediately."""
        if not tile.yield_units:
            return 0
        
        crop = tile.crop
        price = state.prices.get(crop, 25)
        return tile.yield_units * price
    
    def fertilizer_value(self, state: GameState) -> float:
        """
        Calculate the expected value of using fertilizer.
        Returns positive if worth it, negative if not.
        """
        remaining_days = self.get_remaining_days()
        
        if remaining_days < 8:
            return -100
        
        if state.money < 200:
            return -50
        
        # Check if we have young plants
        for _, _, tile in state.iter_plants():
            if tile.is_plant:
                age = state.day - tile.planted_day
                if age <= 2 and tile.crop in ["CARROT", "WHEAT"]:
                    return 60
        
        return -20
    
    def land_value(self, state: GameState) -> float:
        """Calculate the expected value of buying more land."""
        unlocked = len(state.unlocked_quadrants)
        if unlocked >= 4:
            return -9999
        
        remaining_days = self.get_remaining_days()
        if remaining_days < 10:
            return -9999
        
        costs = [1000, 2000, 4000]
        cost = costs[unlocked] if unlocked < len(costs) else 4000
        
        return 2000 - cost
    
    def worker_value(self, state: GameState) -> float:
        """Calculate the expected value of hiring a worker."""
        remaining_days = self.get_remaining_days()
        
        if remaining_days < 5:
            return -9999
        
        if state.get_plant_count() < 3:
            return -100
        
        return 200


# Global instance
economy = EconomyEngine()