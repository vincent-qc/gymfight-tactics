"""Documented item rules from the pinned canonical catalog; see audit.json for limits."""
from .helpers import *

def start_primary(sim,u,cid,original_hp):percent_hp(sim,u,effect(cid,'HealthMaxMultiplierMinusOne'))
