"""Small offline check for parsing, scoring and fail-closed memory behavior."""
import json
from unittest.mock import patch
from test import memory_guard, parse_json, TEMPLATE
from compare import compare
assert parse_json(json.dumps(TEMPLATE)) == TEMPLATE
try:
    parse_json('{}')
except ValueError:
    pass
else:
    raise AssertionError('Incomplete JSON must fail')
assert list(compare({'hp':100,'gold':None},{'hp':99})) == [
    {'path':'/hp','expected':100,'actual':99,'correct':False}]
with patch('subprocess.check_output', return_value='System-wide memory free percentage: 20%'):
    try:
        memory_guard()
    except RuntimeError:
        pass
    else:
        raise AssertionError('Low headroom must refuse inference')
with patch('subprocess.check_output', return_value='unrecognized output'):
    try:
        memory_guard()
    except RuntimeError:
        pass
    else:
        raise AssertionError('Unknown memory state must refuse inference')
print('All checks passed')
