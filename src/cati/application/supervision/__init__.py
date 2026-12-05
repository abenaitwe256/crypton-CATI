"""Continuous position supervision engine.

Supervises every open authorized position until closure. Produces
decisions: CONTINUE, ADJUST, TAKE PROFIT, TERMINATE, HOLD.

Deterministic risk controls never wait for AI approval before enforcing
required protective action.
"""
