"""Source-only checks for changed lifecycle and binding interactions. Never import runner."""
import ast, hashlib, importlib.util, os, pathlib, re, signal, struct, unittest
from unittest.mock import MagicMock, Mock, patch
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parent/'raw-lifecycle-residual-source'
PINS={"runner_source_only.py":"39118b83a9562e0b12beaf2d19926b5af98d0ccc10b3f482e447c89001971201","raw_cleanup.py":"984ea5c65577016b904f977c0a3f7d2ec5db539f02f73f6ac8fb8dc1ddfc8c45","checks.py":"ddfe552168b0147aa89fb170815f24a16804fd70aa294603b307043539b92b43"}
def parse(path):
    data=path.read_bytes()
    compile(data,str(path),'exec')
    return ast.parse(data)
trees={n:parse(ROOT/n) for n in PINS}
wt=parse(HERE/'wrapper.py')
rt=trees['runner_source_only.py']
def fn(tree,name):
    nodes=[n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name==name]
    assert len(nodes)==1
    return nodes[0]
def const(tree,name):
    return next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id==name)
def extract(*nodes,env):
    exec(compile(ast.fix_missing_locations(ast.Module(body=list(nodes),type_ignores=[])),'isolated-ast','exec'),env)
spec=importlib.util.spec_from_file_location('residual_raw',ROOT/'raw_cleanup.py')
raw=importlib.util.module_from_spec(spec);spec.loader.exec_module(raw)
class Delta(unittest.TestCase):
    def setUp(self):
        self.deny=patch.object(raw,'sock',side_effect=AssertionError('REAL_SOCKET_FORBIDDEN'))
        self.deny.start();self.addCleanup(self.deny.stop)
    def test_exact_source_pins(self):
        self.assertEqual(set(p.name for p in ROOT.iterdir()),set(PINS))
        for name,digest in PINS.items():
            self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),digest)
        self.assertEqual(const(wt,'RUNNER_SHA256'),PINS['runner_source_only.py'])
        self.assertEqual(const(wt,'RAW_SHA256'),PINS['raw_cleanup.py'])
        self.assertEqual(const(wt,'CHECKS_SHA256'),PINS['checks.py'])
        self.assertEqual(const(wt,'SOURCE_COMMIT'),'e2405d1907835516ddaeed7699c229037c68733c')
        self.assertEqual(const(wt,'SOURCE_TREE'),'6ab9301228c002958f7bb5794a6eaacf03bf2430')
    def test_inert_entry_denies_without_signal_or_main(self):
        env=dict(ATTEMPT='UNADMITTED_SOURCE_ONLY',os=Mock(),re=re,emit=Mock(),signal=Mock(),main=Mock())
        extract(fn(rt,'residual_entry'),env=env)
        self.assertEqual(env['residual_entry'](),2)
        env['main'].assert_not_called();env['signal'].signal.assert_not_called()
        self.assertEqual(env['emit'].call_args.args[0],'BLOCKED_PRECONDITION')
        for a in ('ATTENDANCE-C010-T1-HOSTED-A001','ATTENDANCE-C010-T1-HOSTED-A002'):
            env['ATTEMPT']=a;env['os'].environ.get.return_value=a
            self.assertEqual(env['residual_entry'](),2)
        env['main'].assert_not_called()
    def test_signal_and_escaped_main_terminal(self):
        env=dict(ATTEMPT='ATTENDANCE-C010-T1-HOSTED-A999',os=Mock(),re=re,emit=Mock(),signal=Mock(SIGTERM=15,SIGINT=2),main=Mock(side_effect=RuntimeError('synthetic')))
        env['os'].environ.get.return_value=env['ATTEMPT']
        extract(fn(rt,'interrupted'),fn(rt,'residual_entry'),env=env)
        for sig in (2,15):
            with self.assertRaisesRegex(InterruptedError,'SIGNAL_'+str(sig)):env['interrupted'](sig,None)
        self.assertEqual(env['residual_entry'](),1)
        self.assertEqual(env['signal'].signal.call_count,2)
        self.assertEqual(env['emit'].call_args.kwargs['status'],'STOP_RECONCILE_UNKNOWN')
        env['main'].assert_called_once_with()
    def test_wrapper_denies_unbound_before_config_creation(self):
        env=dict(ATTEMPT=const(wt,'ATTEMPT'),SOURCE_COMMIT=const(wt,'SOURCE_COMMIT'),SOURCE_TREE=const(wt,'SOURCE_TREE'),RUNNER_SHA256=const(wt,'RUNNER_SHA256'),RAW_SHA256=const(wt,'RAW_SHA256'),CHECKS_SHA256=const(wt,'CHECKS_SHA256'),WORKFLOW_REF=const(wt,'WORKFLOW_REF'),emit=Mock(),os=Mock(),subprocess=Mock())
        extract(fn(wt,'need'),fn(wt,'validate_binding'),fn(wt,'main'),env=env)
        self.assertEqual(env['main'](),2)
        self.assertEqual(env['emit'].call_args.kwargs['reason'],'NATIVE_ADMISSION_UNBOUND')
        self.assertEqual(env['emit'].call_args.kwargs['native_effect'],'NONE')
        env['subprocess'].assert_not_called()
    def test_no_historical_functional_calls(self):
        main=fn(rt,'main')
        calls=[n for n in ast.walk(main) if isinstance(n,ast.Call)]
        self.assertFalse(any(isinstance(n.func,ast.Name) and n.func.id in {'selftest','probe','denied','admin','native_direct_count'} for n in calls))
        emitted={n.args[0].value for n in calls if isinstance(n.func,ast.Name) and n.func.id=='emit' and n.args and isinstance(n.args[0],ast.Constant)}
        self.assertTrue({'RAW_BIRTH_BOUND','RAW_BIRTH_PRE_REMOVAL','RESIDUAL_LIFECYCLE_READY','RAW_NATIVE_PREFLIGHT_PASS'}<=emitted)
        self.assertFalse({'TLS_LEASE_PASS','WRITE_AUTHORIZATION_NEGATIVE_PASS','DNS_AND_IPV6_PASS','DENY_PASS'}&emitted)
        self.assertIn('PASS_RESIDUAL_LIFECYCLE',ast.unparse(main))
    def test_ack_observed_once(self):
        fake=MagicMock(); fake.__enter__.return_value=fake
        emit=Mock();env={'GITHUB_ACTIONS':'true','GITHUB_REPOSITORY':'mauedgar/ts-execution-lab','GITHUB_RUN_ATTEMPT':'1','GITHUB_RUN_ID':'123'}
        replies=[(2,k,struct.pack('=i',0)+bytes(16)) for k in (11,12,13)]
        with patch.object(raw,'sock',return_value=fake),patch.object(raw,'recv',return_value=replies),patch.object(raw.os,'geteuid',return_value=0),patch.object(raw.os,'readlink',return_value='inert'),patch.dict(raw.os.environ,env,clear=True):
            self.assertEqual(raw.guarded_batch('inert','123','ATTENDANCE-C010-T1-HOSTED-A999',emit,7,23,29),0)
        fake.sendto.assert_called_once()
        emit.assert_called_once()
        self.assertEqual(emit.call_args.args[0],'RAW_BATCH_ACK')
        self.assertEqual(emit.call_args.kwargs['acks'],{'11':0,'12':0,'13':0})
    def test_rejection_no_ack_no_replay(self):
        fake=MagicMock();fake.__enter__.return_value=fake
        emit=Mock();env={'GITHUB_ACTIONS':'true','GITHUB_REPOSITORY':'mauedgar/ts-execution-lab','GITHUB_RUN_ATTEMPT':'1','GITHUB_RUN_ID':'123'}
        with patch.object(raw,'sock',return_value=fake),patch.object(raw,'recv',return_value=[(2,11,struct.pack('=i',-16)+bytes(16))]),patch.object(raw.os,'geteuid',return_value=0),patch.object(raw.os,'readlink',return_value='inert'),patch.dict(raw.os.environ,env,clear=True):
            self.assertEqual(raw.guarded_batch('inert','123','ATTENDANCE-C010-T1-HOSTED-A999',emit,7,23,29),16)
        fake.sendto.assert_called_once();self.assertEqual([c.args[0] for c in emit.call_args_list],['BATCH_REJECT'])
    def test_historical_batch_denied_before_socket(self):
        emit=Mock();env={'GITHUB_ACTIONS':'true','GITHUB_REPOSITORY':'mauedgar/ts-execution-lab','GITHUB_RUN_ATTEMPT':'1','GITHUB_RUN_ID':'123'}
        with patch.object(raw.os,'geteuid',return_value=0),patch.object(raw.os,'readlink',return_value='inert'),patch.dict(raw.os.environ,env,clear=True):
            for a in ('ATTENDANCE-C010-T1-HOSTED-A001','ATTENDANCE-C010-T1-HOSTED-A002'):
                with self.assertRaisesRegex(RuntimeError,'RAW_RESTORE_SCOPE'):raw.guarded_batch('inert','123',a,emit,7,23,29)
        raw.sock.assert_not_called();emit.assert_not_called()
if __name__=='__main__':
    for name,digest in PINS.items():
        print('PARSER_PASS',name,digest,flush=True)
    print('PARSER_PASS wrapper.py',hashlib.sha256((HERE/'wrapper.py').read_bytes()).hexdigest(),flush=True)
    for name in ('PROBE','SINK','DNS'):
        compile(const(rt,name),name,'exec');print('EMBEDDED_PARSER_PASS',name,flush=True)
    node=fn(rt,'restricted_identity')
    code=next(ast.literal_eval(n.value) for n in node.body if isinstance(n,ast.Assign) and n.targets[0].id=='code')
    compile(code,'restricted_identity','exec');print('EMBEDDED_PARSER_PASS restricted_identity',flush=True)
    unittest.main(verbosity=2)
