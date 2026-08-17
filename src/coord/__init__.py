"""coord - the Economic Coordination Layer (PHASE 6, Stage 1).

Stage 1: Economic State + Projection. Advisory only: COORD_LAYER defaults
to False and the layer never changes the agent's decisions (parity guard).
"""

from src.coord.config import COORD_LAYER
from src.coord.state import build_economic_state, get_registry
from src.coord.projection import build_projection

__all__ = ["COORD_LAYER", "build_economic_state", "build_projection", "get_registry"]