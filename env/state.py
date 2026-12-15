"""Owned mechanic state with a backward-compatible flat counter view."""
from collections.abc import MutableMapping
from copy import deepcopy

class Counters(MutableMapping):
    """Legacy input/access view. Rules use their explicit owner namespace."""
    def __init__(self,namespaces,owners):self.namespaces,self.owners=namespaces,owners
    def namespace(self,key):return self.namespaces[self.owners.get(key,'champion')]
    def __getitem__(self,key):
        own=self.namespace(key)
        if key in own:return own[key]
        for values in self.namespaces.values():
            if key in values:return values[key]
        raise KeyError(key)
    def __setitem__(self,key,value):self.namespace(key)[key]=value
    def __delitem__(self,key):
        for values in self.namespaces.values():
            if key in values:del values[key];return
        raise KeyError(key)
    def __iter__(self):return iter(dict.fromkeys(k for values in self.namespaces.values() for k in values))
    def __len__(self):return len(list(iter(self)))


def make_state(initial,owners):
    namespaces={owner:{} for owner in ('champion','items','traits','kernel')}
    counters=Counters(namespaces,owners)
    # Preserve legacy flat inputs, including HP/mana copies. Unit owns physical HP/mana.
    for key,value in initial.items():
        if key not in ('mechanics',):counters[key]=deepcopy(value)
    for owner,values in initial.get('mechanics',{}).items():
        if owner not in namespaces or not isinstance(values,dict):raise ValueError('Invalid mechanic namespace')
        namespaces[owner].update(deepcopy(values))
    return namespaces,counters
