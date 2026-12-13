"""Shared research harness for the nesting competition."""
from .instance import Instance, PieceType, load_instance
from .solution import Placement, Solution

__all__ = ["Instance", "PieceType", "load_instance", "Placement", "Solution"]
