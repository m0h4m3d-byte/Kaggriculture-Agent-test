"""
planner.py - Strategic planner for the Kaggriculture agent.
✅ UPDATED: Added MELON support and animal care
✅ CHANGE 2: MELON fertilization priority (most valuable crop)
✅ FIXED: Harvest only when fully mature (max_yield_day)
"""

from typing import Optional
from src.gamestate import GameState
from src.task import Task, TaskBuilder
from src.navigation import (
    find_nearest_empty, find_nearest_weed,
    find_nearest_plant_with_yield, find_nearest_animal
)
from src.economy import economy
from src.strategy import strategy
from src.constants import (
    WHEAT, CARROT, MELON, FERTILIZER, CROP_CONFIG,
    GOOSE, COW, SHEEP
)


class Planner:
    """
    Strategic planner that uses economic analysis for decision making.
    ✅ UPDATED: Added MELON support and animal care
    ✅ CHANGE 2: MELON fertilization priority
    ✅ FIXED: Harvest only when fully mature
    """
    
    def __init__(self, debug: bool = True):
        self.debug = debug
        self.day = 0
        self.plant_counter = 0
    
    def plan(self, state: GameState) -> Task:
        """
        Plan the next action using economic analysis.
        
        Returns:
            Task to execute
        """
        self.day = state.day
        
        # Update strategy and economy
        strategy.update(state)
        economy.update_state(state)
        
        # Debug logging
        if self.debug:
            print(f"[DEBUG] Day {state.day}, Hour {state.hour}")
            print(f"[DEBUG] Phase: {strategy.phase}")
            print(f"[DEBUG] Money: ${state.money:.0f}")
        
        # --- LIQUIDATION PHASE ---
        if strategy.is_liquidating():
            return self._plan_liquidation(state)
        
        # --- LATE GAME ---
        if strategy.is_late():
            if not self._can_plant_mature(state):
                return self._plan_harvest_or_sell(state)
        
        # --- NORMAL PLANNING ---
        
        # 1. ANIMAL CARE (NEW - highest priority if we have animals)
        animal_task = self._plan_animal_care(state)
        if animal_task:
            return animal_task
        
        # 2. WATER
        water_task = self._plan_water(state)
        if water_task:
            return water_task
        
        # 3. HARVEST (only fully mature plants)
        harvest_task = self._plan_harvest(state)
        if harvest_task:
            return harvest_task
        
        # 4. REMOVE WEEDS
        weed_task = self._plan_remove_weed(state)
        if weed_task:
            return weed_task
        
        # 5. FERTILIZE (strategic)
        fertilize_task = self._plan_fertilize(state)
        if fertilize_task:
            return fertilize_task
        
        # 6. PLANT (with MELON priority)
        plant_task = self._plan_plant(state)
        if plant_task:
            return plant_task
        
        # 7. MOVE
        move_task = self._plan_move(state)
        if move_task:
            return move_task
        
        # 8. PASS
        if self.debug:
            print("[DEBUG] → PASS")
        return TaskBuilder.pass_action()
    
    def _plan_liquidation(self, state: GameState) -> Task:
        """Special plan for liquidation phase."""
        if self.debug:
            print("[DEBUG] 🔥 LIQUIDATION PHASE")
        
        current_tile = state.get_current_tile()
        if current_tile and current_tile.is_plant:
            if current_tile.yield_units > 0:
                if self.debug:
                    print("[DEBUG] → HARVEST (liquidation)")
                return TaskBuilder.harvest()
        
        for x, y, tile in state.iter_plants():
            if tile.yield_units > 0:
                if self.debug:
                    print(f"[DEBUG] → MOVE to harvest at ({x},{y})")
                return TaskBuilder.move_to(x, y)
        
        return TaskBuilder.pass_action()
    
    def _plan_water(self, state: GameState) -> Optional[Task]:
        """Plan watering if needed."""
        current_tile = state.get_current_tile()
        
        if current_tile and current_tile.is_plant:
            if not current_tile.watered_today:
                if self.debug:
                    print("[DEBUG] → WATER")
                return TaskBuilder.water()
        
        return None
    
    def _plan_harvest(self, state: GameState) -> Optional[Task]:
        """
        Plan harvesting ONLY when plant is fully mature.
        FIXED: Harvest only when age >= max_yield_day (full maturity).
        """
        current_tile = state.get_current_tile()
        
        if current_tile and current_tile.is_plant:
            if current_tile.yield_units > 0:
                age = state.day - current_tile.planted_day
                config = CROP_CONFIG.get(current_tile.crop, {})
                max_yield_day = config.get("max_yield_day", 10)
                
                # ✅ Only harvest when fully mature
                if age >= max_yield_day:
                    if self.debug:
                        print(f"[DEBUG] → HARVEST {current_tile.crop} (age {age} >= {max_yield_day})")
                    return TaskBuilder.harvest()
                else:
                    if self.debug:
                        print(f"[DEBUG] → {current_tile.crop} too young (age {age} < {max_yield_day})")
        
        # Search for mature plants with yield
        for x, y, tile in state.iter_plants():
            if tile.yield_units > 0:
                age = state.day - tile.planted_day
                config = CROP_CONFIG.get(tile.crop, {})
                max_yield_day = config.get("max_yield_day", 10)
                
                if age >= max_yield_day:
                    if self.debug:
                        print(f"[DEBUG] → MOVE to harvest mature {tile.crop} at ({x},{y})")
                    return TaskBuilder.move_to(x, y)
        
        return None
    
    def _plan_remove_weed(self, state: GameState) -> Optional[Task]:
        """Plan to remove weeds."""
        current_tile = state.get_current_tile()
        if current_tile and current_tile.is_weed:
            if self.debug:
                print("[DEBUG] → DIG (remove weed)")
            return TaskBuilder.dig()
        
        target = find_nearest_weed(state)
        if target:
            x, y = target
            if self.debug:
                print(f"[DEBUG] → MOVE to remove weed at ({x},{y})")
            return TaskBuilder.move_to(x, y)
        
        return None
    
    def _plan_fertilize(self, state: GameState) -> Optional[Task]:
        """
        Plan fertilization ONLY when profitable.
        ✅ CHANGE 2: MELON priority (most valuable crop)
        """
        if state.shed.get(FERTILIZER, 0) <= 0:
            return None
        
        if state.money < 200:
            return None
        
        if not strategy.should_use_fertilizer(state):
            return None
        
        current_tile = state.get_current_tile()
        if not (current_tile and current_tile.is_plant):
            return None
        
        # Don't re-fertilize
        if current_tile.fertilized_until_day >= state.day:
            return None
        
        age = state.day - current_tile.planted_day
        if age > 2:
            return None
        
        crop = current_tile.crop
        
        # ✅ CHANGE 2: Fertilize MELON (priority 1 - most valuable)
        if crop == "MELON":
            if self.debug:
                print("[DEBUG] → FERTILIZE MELON")
            return TaskBuilder.fertilize()
        
        # Fertilize CARROT (priority 2)
        if crop == "CARROT":
            if self.debug:
                print("[DEBUG] → FERTILIZE CARROT")
            return TaskBuilder.fertilize()
        
        return None
    
    def _plan_plant(self, state: GameState) -> Optional[Task]:
        """
        Plant crops with priority: MELON > CARROT > WHEAT
        ✅ UPDATED: Added MELON support
        """
        current_tile = state.get_current_tile()
        
        if not (current_tile and current_tile.is_empty):
            return None
        
        remaining_days = 30 - state.day
        
        # MELON priority (only if enough time)
        if remaining_days >= 10 and state.seeds.get(MELON, 0) > 0:
            if self.debug:
                print("[DEBUG] → PLANT MELON")
            return TaskBuilder.plant(MELON)
        
        # Carrot priority (60% of the time)
        self.plant_counter += 1
        prefer_carrot = (self.plant_counter % 5) < 3
        
        crops = ["CARROT", "WHEAT"] if prefer_carrot else ["WHEAT", "CARROT"]
        
        for crop in crops:
            if state.seeds.get(crop, 0) > 0:
                config = CROP_CONFIG.get(crop, {})
                growth_time = config.get("first_yield_day", 10)
                
                if remaining_days >= growth_time:
                    if self.debug:
                        print(f"[DEBUG] → PLANT {crop}")
                    return TaskBuilder.plant(crop)
        
        # Emergency: plant wheat
        if state.seeds.get("WHEAT", 0) > 0:
            if self.debug:
                print("[DEBUG] → PLANT WHEAT (emergency)")
            return TaskBuilder.plant("WHEAT")
        
        return None
    
    def _plan_move(self, state: GameState) -> Optional[Task]:
        """Plan movement to a valuable target."""
        has_seeds = any(state.seeds.get(crop, 0) > 0 for crop in ["WHEAT", "CARROT", "MELON"])
        if not has_seeds:
            return None
        
        target = find_nearest_empty(state)
        if target:
            if self.debug:
                print(f"[DEBUG] → MOVE to {target}")
            return TaskBuilder.move_to(target[0], target[1])
        
        return None
    
    # ============================================================
    # ANIMAL CARE
    # ============================================================
    
    def _plan_animal_care(self, state: GameState) -> Optional[Task]:
        """
        Plan daily animal care.
        Priority: FEED > CARE > HARVEST > COLLECT_FERTILIZER
        """
        current_tile = state.get_current_tile()
        
        # Check current tile first
        if current_tile and current_tile.is_animal:
            
            # 1. FEED (highest priority - prevents escape)
            if not current_tile.fed_today:
                if state.shed.get(WHEAT, 0) > 0:
                    if self.debug:
                        print(f"[DEBUG] → FEED {current_tile.animal}")
                    return TaskBuilder.feed()
                else:
                    # No wheat available, will buy in market
                    pass
            
            # 2. CARE (second priority - increases production)
            if current_tile.fed_today and not current_tile.cared_today:
                if self.debug:
                    print(f"[DEBUG] → CARE {current_tile.animal}")
                return TaskBuilder.care()
            
            # 3. HARVEST (collect products)
            if current_tile.fed_today and current_tile.yield_units > 0:
                if self.debug:
                    print(f"[DEBUG] → HARVEST {current_tile.animal}")
                return TaskBuilder.harvest()
            
            # 4. COLLECT_FERTILIZER
            if current_tile.fertilizer_available:
                if self.debug:
                    print("[DEBUG] → COLLECT_FERTILIZER")
                return TaskBuilder.collect_fertilizer()
        
        # Find nearest animal that needs attention
        target = find_nearest_animal(state)
        if target:
            x, y = target
            tile = state.get_tile(x, y)
            if tile and tile.is_animal:
                if not tile.fed_today:
                    if self.debug:
                        print(f"[DEBUG] → MOVE to feed at ({x},{y})")
                    return TaskBuilder.move_to(x, y)
                elif tile.fed_today and not tile.cared_today:
                    if self.debug:
                        print(f"[DEBUG] → MOVE to care at ({x},{y})")
                    return TaskBuilder.move_to(x, y)
                elif tile.fed_today and tile.yield_units > 0:
                    if self.debug:
                        print(f"[DEBUG] → MOVE to harvest at ({x},{y})")
                    return TaskBuilder.move_to(x, y)
                elif tile.fertilizer_available:
                    if self.debug:
                        print(f"[DEBUG] → MOVE to collect fertilizer at ({x},{y})")
                    return TaskBuilder.move_to(x, y)
        
        return None
    
    def _can_plant_mature(self, state: GameState) -> bool:
        """Check if any crop can mature before game ends."""
        remaining_days = 30 - state.day
        
        for crop in ["WHEAT", "CARROT", "MELON"]:
            if state.seeds.get(crop, 0) > 0:
                config = CROP_CONFIG.get(crop, {})
                growth_time = config.get("first_yield_day", 10)
                if remaining_days >= growth_time:
                    return True
        return False
    
    def _plan_harvest_or_sell(self, state: GameState) -> Task:
        """In late game, harvest or sell."""
        harvest_task = self._plan_harvest(state)
        if harvest_task:
            return harvest_task
        
        return TaskBuilder.pass_action()


# Global instance
planner = Planner(debug=True)