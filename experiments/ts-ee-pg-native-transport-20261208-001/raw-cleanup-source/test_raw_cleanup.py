"""Only pure adapter predicates and simulated calls. No socket or native mutation."""
import ast,copy,hashlib,importlib.util,json,pathlib,unittest
from unittest.mock import patch,Mock
ROOT=pathlib.Path(__file__).resolve().parent
trees={}
for p in (ROOT/'runner_source_only.py',ROOT/'raw_cleanup.py',ROOT/'checks.py'):
    data=p.read_bytes()
    compile(data,str(p),'exec');trees[p.name]=ast.parse(data)
    print('PARSER_PASS',p.name,len(data),hashlib.sha256(data).hexdigest(),flush=True)
rt=trees['runner_source_only.py']
for node in rt.body:
    if isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ('PROBE','SINK','DNS'):
        compile(ast.literal_eval(node.value),node.targets[0].id,'exec')
        print('EMBEDDED_PARSER_PASS',node.targets[0].id,flush=True)
fn=next(n for n in rt.body if isinstance(n,ast.FunctionDef) and n.name=='restricted_identity')
code=next(ast.literal_eval(n.value) for n in fn.body if isinstance(n,ast.Assign) and n.targets[0].id=='code')
compile(code,'restricted_identity','exec');print('EMBEDDED_PARSER_PASS restricted_identity',flush=True)
spec=importlib.util.spec_from_file_location('raw_cleanup',ROOT/'raw_cleanup.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
BR,PG,PORT='tst1pg0','172.30.250.2',5432
BASE={'iptables-save':'*filter\n:INPUT ACCEPT [0:0]\nCOMMIT','ip6tables-save':''}
EMPTY={**BASE,'iptables-save':BASE['iptables-save']+'\n'+m.RAW_EMPTY}
ACTIVE=EMPTY['iptables-save'].replace('\n:OUTPUT ACCEPT [0:0]\nCOMMIT','\n:OUTPUT ACCEPT [0:0]\n-A PREROUTING -d '+PG+'/32 ! -i '+BR+' -p tcp -m tcp --dport 5432 -j DROP\nCOMMIT')
TAB={'family':'ip','name':'raw','handle':23}
CHAIN={'family':'ip','table':'raw','name':'PREROUTING','handle':29,'type':'filter','hook':'prerouting','prio':-300,'policy':'accept'}
RULE={'family':'ip','table':'raw','chain':'PREROUTING','handle':31,'expr':[{'match':{'left':1,'right':1,'op':'=='}},{'counter':{'packets':0,'bytes':0}},{'drop':None}]}
def doc(*items):return {'nftables':list(items)}
def active():return doc({'table':copy.deepcopy(TAB)},{'chain':copy.deepcopy(CHAIN)},{'rule':copy.deepcopy(RULE)})
def retained():return [{'table':copy.deepcopy(TAB)},{'chain':copy.deepcopy(CHAIN)}]
def birth():return m.capture_active(active(),ACTIVE,BR,PG,PORT,1)
class Test(unittest.TestCase):
    def setUp(self):
        # An accidental unmocked protocol call must fail without opening a socket.
        self.p=patch.object(m,'sock',side_effect=AssertionError('REAL_NETLINK_FORBIDDEN'))
        self.p.start();self.addCleanup(self.p.stop)
    def test_active_identity_counters_only(self):
        old=birth();v=active();v['nftables'][2]['rule']['expr'][1]['counter']={'packets':19,'bytes':42}
        self.assertEqual(m.capture_active(v,ACTIVE,BR,PG,PORT,1),old)
        v['nftables'][2]['rule']['expr'][0]['match']['right']=2
        self.assertNotEqual(m.capture_active(v,ACTIVE,BR,PG,PORT,1),old)
    def test_active_rejects_extra_rule(self):
        v=active();v['nftables'].append({'rule':RULE})
        with self.assertRaisesRegex(RuntimeError,'RAW_ACTIVE_OBJECTS'):m.capture_active(v,ACTIVE,BR,PG,PORT,1)
    def test_wrong_canonical_or_count(self):
        for text,count in [(ACTIVE.replace('-j DROP','-j ACCEPT'),1),(ACTIVE,0)]:
            with self.assertRaisesRegex(RuntimeError,'RAW_ACTIVE_RULE_EXACT'):m.capture_active(active(),text,BR,PG,PORT,count)
    def test_exact_residual(self):
        self.assertEqual(m.validate_empty_residual(BASE,EMPTY,retained(),birth()),(23,29))
    def test_foreign_and_changed_native_identity(self):
        for items in [retained()+[{'rule':RULE}],[{'table':{**TAB,'handle':24}},{'chain':CHAIN}],[{'table':TAB},{'chain':{**CHAIN,'policy':'drop'}}]]:
            with self.assertRaisesRegex(RuntimeError,'RAW_RETAINED_IDENTITY'):m.validate_empty_residual(BASE,EMPTY,items,birth())
    def test_wrong_baseline_or_other_drift(self):
        for base,now in [(EMPTY,EMPTY),(BASE,{**EMPTY,'ip6tables-save':'drift'}),(BASE,{**EMPTY,'iptables-save':EMPTY['iptables-save'].replace('INPUT ACCEPT','INPUT DROP')})]:
            with self.assertRaisesRegex(RuntimeError,'RAW_ONLY_RESIDUAL_REQUIRED'):m.validate_empty_residual(base,now,retained(),birth())
    def test_missing_birth(self):
        with self.assertRaisesRegex(RuntimeError,'RAW_BIRTH_MISSING'):m.validate_empty_residual(BASE,EMPTY,retained(),None)
    def test_save_framing(self):
        for text in [m.RAW_EMPTY+'\n'+m.RAW_EMPTY,'*raw\n:OUTPUT ACCEPT [0:0]','COMMIT']:
            with self.assertRaises(RuntimeError):m.raw_block(text)
    def test_raw_foreign_object(self):
        with self.assertRaisesRegex(RuntimeError,'RAW_FOREIGN_OBJECT'):m.raw_objects(doc({'set':{'family':'ip','table':'raw','name':'foreign'}}))
    def test_stable_absent_and_drift(self):
        with patch.object(m,'generation',side_effect=[4,4]),patch.object(m,'read_raw',return_value=[]):
            self.assertEqual(m.stable_absent(None,lambda:BASE),BASE)
        with patch.object(m,'generation',side_effect=[4,5]),patch.object(m,'read_raw',return_value=[]):
            with self.assertRaisesRegex(RuntimeError,'RAW_ABSENCE_OR_GENERATION_DRIFT'):m.stable_absent(None,lambda:BASE)
    def exercise(self,fw,objs,gens,ack,expected=None,link_map=None,temp_ok=True):
        mutate=Mock(return_value=ack);events=Mock()
        with patch.object(m,'generation',side_effect=gens),patch.object(m,'read_raw',side_effect=objs),patch.object(m,'guarded_batch',mutate):
            kwargs=dict(out=None,firewall=Mock(side_effect=fw),inventory=lambda:[],baseline=[],base_fw=BASE,birth=birth(),namespace='inert',run='123',attempt='UNADMITTED_SOURCE_ONLY',emit=events,
                        fixture_links=lambda:{'lo':1} if link_map is None else link_map,
                        owned_links=(BR,'tst1host','tst1peer0'),temp_absent=lambda:temp_ok)
            if expected:
                with self.assertRaisesRegex(RuntimeError,expected):m.restore_residual(**kwargs)
            else:m.restore_residual(**kwargs)
        return mutate,events
    def test_positive_conditional(self):
        effect,events=self.exercise([EMPTY,BASE],[retained(),[]],[7,7,8,8],0)
        effect.assert_called_once_with('inert','123','UNADMITTED_SOURCE_ONLY',events,7,23,29)
    def test_noop(self):
        effect,events=self.exercise([BASE],[[]],[7,7],0);effect.assert_not_called()
    def test_generation_drift_no_mutation(self):
        effect,events=self.exercise([EMPTY],[retained()],[7,8],0,'RAW_GENERATION_OR_INVENTORY_DRIFT');effect.assert_not_called()
    def test_reject_no_retry(self):
        effect,events=self.exercise([EMPTY],[retained()],[7,7],85,'RAW_CONDITIONAL_RESTORE_REJECTED');self.assertEqual(effect.call_count,1)
    def test_postcondition_required(self):
        effect,events=self.exercise([EMPTY,EMPTY],[retained(),[]],[7,7,8,8],0,'RAW_RESTORE_POSTCONDITION');self.assertEqual(effect.call_count,1)
    def test_fixture_link_residual_denies_effect(self):
        for name in (BR,'tst1host','tst1peer0'):
            with self.subTest(name=name):
                effect,events=self.exercise([EMPTY],[retained()],[7],0,'RAW_FIXTURE_LINK_OR_TEMP_RESIDUAL',link_map={'lo':1,name:2})
                effect.assert_not_called();events.assert_not_called()
    def test_fixture_temp_residual_denies_effect(self):
        effect,events=self.exercise([EMPTY],[retained()],[7],0,'RAW_FIXTURE_LINK_OR_TEMP_RESIDUAL',temp_ok=False)
        effect.assert_not_called();events.assert_not_called()
    def test_post_ack_nonraw_generation_drift_no_pass(self):
        effect,events=self.exercise([EMPTY,BASE],[retained(),[]],[7,7,8,9],0,'RAW_READBACK_GENERATION_DRIFT')
        self.assertEqual(effect.call_count,1)
        self.assertFalse(any(c.args and c.args[0]=='RAW_RESTORE_PASS' for c in events.call_args_list))
    def test_final_runner_generation_drift_sticky_unknown(self):
        # Execute only the exact final observation try and status expressions,
        # not the runner module, main, cleanup, or any native effect.
        def assigns(node,name):
            return isinstance(node,ast.Assign) and any(isinstance(v,ast.Name) and v.id==name for v in node.targets)
        final_tries=[n for n in ast.walk(rt) if isinstance(n,ast.Try) and any(assigns(v,'after_inv') for v in n.body)]
        gates=[n for n in ast.walk(rt) if assigns(n,'cleanup_ok')]
        statuses=[n for n in ast.walk(rt) if assigns(n,'status') and any(isinstance(x,ast.Name) and x.id=='cleanup_ok' for x in ast.walk(n.value))]
        self.assertEqual((len(final_tries),len(gates),len(statuses)),(1,1,1))
        env=dict(inventory=lambda:[],firewall=lambda:BASE,out=None,stable_readback=m.stable_readback,
                 errors=[],pending={},joined=True,release_allowed=True,image_effect='CONFIRMED',failure=None)
        block=ast.Module(body=[final_tries[0],gates[0],statuses[0]],type_ignores=[])
        with patch.object(m,'generation',side_effect=[10,11]),patch.object(m,'read_raw',return_value=[]),patch.object(m,'guarded_batch') as effect:
            exec(compile(block,'final_observation_only','exec'),env)
            effect.assert_not_called()
        self.assertEqual(env['errors'],['final_readback:RAW_READBACK_GENERATION_DRIFT'])
        self.assertFalse(env['cleanup_ok']);self.assertEqual(env['status'],'STOP_RECONCILE_UNKNOWN')
    def test_old_or_unbound_attempt_denied(self):
        with patch.object(m.os,'geteuid',return_value=0),patch.object(m.os,'readlink',return_value='inert'),patch.dict(m.os.environ,{'GITHUB_ACTIONS':'true','GITHUB_REPOSITORY':'mauedgar/ts-execution-lab','GITHUB_RUN_ATTEMPT':'1','GITHUB_RUN_ID':'123'},clear=True):
            for attempt in ('UNADMITTED_SOURCE_ONLY','ATTENDANCE-C010-T1-HOSTED-A002'):
                with self.assertRaisesRegex(RuntimeError,'RAW_RESTORE_SCOPE'):m.guarded_batch('inert','123',attempt,Mock(),7,23,29)
if __name__=='__main__':unittest.main(verbosity=2)
