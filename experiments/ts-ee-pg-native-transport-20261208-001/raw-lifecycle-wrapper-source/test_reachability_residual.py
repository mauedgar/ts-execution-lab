"""Residual static reachability criterion; no candidate import or execution."""
import ast
import hashlib
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent.parent / 'raw-lifecycle-residual-source'
RUNNER_SHA256 = '39118b83a9562e0b12beaf2d19926b5af98d0ccc10b3f482e447c89001971201'

class Reachability(unittest.TestCase):
    def test_no_historical_functional_calls(self):
        data = (ROOT / 'runner_source_only.py').read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), RUNNER_SHA256)
        tree = ast.parse(data)
        main, = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'main']
        names = {'count', 'probe', 'denied', 'admin'}
        dormant = [n for n in main.body if isinstance(n, ast.FunctionDef) and n.name in names]
        self.assertEqual(len(dormant), len(names))
        self.assertEqual({n.name for n in dormant}, names)
        # Function definitions execute only their definition-time expressions.
        # Exclude the bodies only after proving those expressions harmless.
        for n in dormant:
            self.assertFalse(n.decorator_list)
            self.assertIsNone(n.returns)
            self.assertFalse(getattr(n, 'type_params', []))
            args = n.args
            self.assertFalse(any(a.annotation is not None for a in
                                 args.posonlyargs + args.args + args.kwonlyargs +
                                 [a for a in (args.vararg,args.kwarg) if a is not None]))
            self.assertTrue(all(isinstance(x, ast.Constant) for x in args.defaults))
            self.assertTrue(all(x is None or isinstance(x, ast.Constant) for x in args.kw_defaults))
        live = [n for stmt in main.body if stmt not in dormant for n in ast.walk(stmt)]
        # Inspect even the remaining nested helper bodies. A reference, alias,
        # or callback to an omitted helper fails, not just a direct call.
        forbidden = names | {'selftest','native_direct_count'}
        self.assertFalse([n.id for n in live if isinstance(n, ast.Name) and n.id in forbidden])
        self.assertFalse([n.attr for n in live if isinstance(n, ast.Attribute) and n.attr in forbidden])
        self.assertFalse([n.id for n in live if isinstance(n, ast.Name) and
                          n.id in {'eval','exec','globals','locals','vars','getattr','setattr','__import__'}])
        calls = [n for n in live if isinstance(n, ast.Call)]
        emitted = {n.args[0].value for n in calls if isinstance(n.func, ast.Name) and
                   n.func.id=='emit' and n.args and isinstance(n.args[0], ast.Constant)}
        self.assertTrue({'RAW_BIRTH_BOUND','RAW_BIRTH_PRE_REMOVAL','RESIDUAL_LIFECYCLE_READY',
                         'RAW_NATIVE_PREFLIGHT_PASS'} <= emitted)
        self.assertFalse({'TLS_LEASE_PASS','WRITE_AUTHORIZATION_NEGATIVE_PASS',
                          'DNS_AND_IPV6_PASS','DENY_PASS'} & emitted)
        self.assertIn('PASS_RESIDUAL_LIFECYCLE', ast.unparse(main))
        print('DORMANT_HELPERS_PROVEN_NO_LIVE_REFERENCES', ','.join(sorted(names)), flush=True)
if __name__=='__main__':
    unittest.main(verbosity=2)
