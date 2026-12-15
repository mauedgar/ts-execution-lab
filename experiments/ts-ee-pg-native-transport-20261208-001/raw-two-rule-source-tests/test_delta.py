"""New two-rule identity and evidence predicates only. No runner import, socket or native effects.
The nft JSON examples are synthetic supported forms, not acquired A003 native observations.
"""
import ast,copy,hashlib,importlib.util,json,pathlib,re,unittest
from unittest.mock import Mock,patch
ROOT=pathlib.Path(__file__).resolve().parent.parent/'raw-two-rule-residual-source'
OLD=ROOT.parent/'raw-lifecycle-residual-source'
def module(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/(name+'.py'))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
m=module('raw_cleanup')
checks=module('checks')
BR,PG,PORT='tst1pg0','172.30.250.2',5432
COUNTS={'loopback':1,'direct':1}
BASE={'iptables-save':'*filter\n:INPUT ACCEPT [0:0]\nCOMMIT','ip6tables-save':''}
EMPTY={**BASE,'iptables-save':BASE['iptables-save']+'\n'+m.RAW_EMPTY}
ACTIVE=m.expected_active_block(BR,PG,PORT)
ACTIVE_FW={**BASE,'iptables-save':BASE['iptables-save']+'\n'+ACTIVE}
TAB={'family':'ip','name':'raw','handle':23}
CHAIN={'family':'ip','table':'raw','name':'PREROUTING','handle':29,'type':'filter','hook':'prerouting','prio':-300,'policy':'accept'}
def match(left,right,op='=='):return {'match':{'left':left,'right':right,'op':op}}
def rule(iface,ip,handle):
    return {'family':'ip','table':'raw','chain':'PREROUTING','handle':handle,'expr':[
       match({'payload':{'protocol':'ip','field':'daddr'}},ip),
       match({'meta':{'key':'iifname'}},iface,'!='),
       match({'payload':{'protocol':'ip','field':'protocol'}},'tcp'),
       match({'payload':{'protocol':'tcp','field':'dport'}},PORT),
       {'counter':{'packets':4,'bytes':12}},{'drop':None}]}
def active():
    return {'nftables':[{'table':copy.deepcopy(TAB)},{'chain':copy.deepcopy(CHAIN)},
            {'rule':rule('lo','127.0.0.1',31)},{'rule':rule(BR,PG,32)}]}
def retained():return [{'table':copy.deepcopy(TAB)},{'chain':copy.deepcopy(CHAIN)}]
def capture(d=None,text=ACTIVE,counts=None):
    return m.capture_active(active() if d is None else d,text,BR,PG,PORT,COUNTS if counts is None else counts)
def raw_counted():
    return '\n'.join('[4:12] '+l if l.startswith('-A ') else l for l in ACTIVE.splitlines())
def simulated_out(doc):
    def out(*args):
        if args==('nft','-j','-a','list','ruleset'):return json.dumps(doc)
        if args==('iptables-save','-c'):return raw_counted()
        raise AssertionError('unexpected simulated command '+repr(args))
    return out
def node(tree,name):
    return next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
class Delta(unittest.TestCase):
    def setUp(self):
        p=patch.object(m,'sock',side_effect=AssertionError('REAL_SOCKET_FORBIDDEN'))
        p.start();self.addCleanup(p.stop)
    def test_canonical_hashes_join_a003(self):
        hashes=[hashlib.sha256(l.encode()).hexdigest() for l in ACTIVE.splitlines() if l.startswith('-A ')]
        self.assertEqual(hashes,['01d563c21749de36060651595bb955f862ac2d548391dfce58d97658519403e1','241b0fc6e0dfb03ba676f637d9add27ea066e3f1fce84c13a290b30f7408ece7'])
        self.assertEqual(checks.raw_direct_matches(raw_counted(),'lo','127.0.0.1',PORT),[4])
        self.assertEqual(checks.raw_direct_matches(raw_counted(),BR,PG,PORT),[4])
    def test_two_native_handles_and_counter_only_normalization(self):
        birth=capture()
        self.assertEqual(birth['rule_handles'],[31,32])
        self.assertEqual(birth['schema'],'RAW_TWO_RULE_V1')
        d=active();d['nftables'][2]['rule']['expr'][-2]={'counter':{'packets':99,'bytes':101}}
        self.assertEqual(capture(d),birth)
        d['nftables'][3]['rule']['handle']=33
        self.assertNotEqual(capture(d),birth)
    def test_supported_explicit_and_implicit_protocol_forms(self):
        d=active();e=d['nftables'][2]['rule']['expr']
        e[0]['match']['right']={'prefix':{'addr':'127.0.0.1','len':32}}
        e[2]=match({'meta':{'key':'l4proto'}},6)
        self.assertEqual(capture(d)['rule_handles'],[31,32])
        del e[2]
        self.assertEqual(capture(d)['rule_handles'],[31,32])
    def test_canonical_count_order_and_extra_denied(self):
        lines=ACTIVE.splitlines()
        rule_lines=[l for l in lines if l.startswith('-A ')]
        variants=[ACTIVE.replace(rule_lines[0]+'\n',''),ACTIVE.replace('\n'.join(rule_lines),'\n'.join(reversed(rule_lines))),
                  ACTIVE.replace('\nCOMMIT','\n'+rule_lines[0]+'\nCOMMIT'),ACTIVE.replace('-j DROP','-j ACCEPT',1)]
        for s in variants:
            with self.assertRaisesRegex(RuntimeError,'RAW_ACTIVE_RULE_EXACT'):capture(text=s)
        for c in ({'loopback':0,'direct':1},{'loopback':1,'direct':2}):
            with self.assertRaisesRegex(RuntimeError,'RAW_ACTIVE_RULE_EXACT'):capture(counts=c)
    def test_foreign_extra_duplicate_and_reversed_native_denied(self):
        d=active();d['nftables'].append({'rule':rule(BR,PG,33)})
        with self.assertRaisesRegex(RuntimeError,'RAW_ACTIVE_OBJECTS'):capture(d)
        d=active();d['nftables'].append({'set':{'family':'ip','table':'raw','name':'foreign'}})
        with self.assertRaisesRegex(RuntimeError,'RAW_FOREIGN_OBJECT'):capture(d)
        d=active();d['nftables'][3]['rule']['handle']=31
        with self.assertRaisesRegex(RuntimeError,'RAW_RULE_HANDLE_COLLISION'):capture(d)
        d=active();d['nftables'][2],d['nftables'][3]=d['nftables'][3],d['nftables'][2]
        with self.assertRaisesRegex(RuntimeError,'RAW_NATIVE_GUARD_PREDICATE'):capture(d)
    def test_unexpected_predicates_verdict_and_opaque_xt_denied(self):
        for index,replacement in [(0,match({'payload':{'protocol':'ip','field':'daddr'}},'127.0.0.2')),
             (1,match({'meta':{'key':'iifname'}},'other','!=')),
             (2,match({'meta':{'key':'l4proto'}},'udp')),
             (3,match({'payload':{'protocol':'tcp','field':'dport'}},5433)),
             (3,{'xt':{'type':'match','name':'tcp'}}),(5,{'accept':None}),
             (4,{'counter':{'packets':-1,'bytes':0}})]:
            with self.subTest(index=index,replacement=replacement):
                d=active();d['nftables'][2]['rule']['expr'][index]=replacement
                with self.assertRaises(RuntimeError):capture(d)
    def test_stable_joint_observation_and_rejected_shape_evidence(self):
        d=active();events=Mock()
        with patch.object(m,'generation',side_effect=[7,7]):
            self.assertEqual(m.stable_active(simulated_out(d),lambda:ACTIVE_FW,BR,PG,PORT,checks.raw_direct_matches,namespace='synthetic',emit=events),capture(d))
        events.assert_called_once()
        self.assertEqual(events.call_args.args[0],'RAW_ACTIVE_OBSERVATION')
        ev=events.call_args.kwargs
        self.assertTrue(ev['full_normalized_evidence'])
        self.assertEqual(ev['generation'],7)
        self.assertEqual(ev['match_counts'],COUNTS)
        self.assertEqual(ev['normalized_objects'][2]['rule']['expr'][-2],{'counter':{'packets':0,'bytes':0}})
        d['nftables'][2]['rule']['expr'][3]={'xt':{'type':'match','name':'tcp'}}
        events.reset_mock()
        with patch.object(m,'generation',side_effect=[8,8]):
            with self.assertRaises(RuntimeError):
                m.stable_active(simulated_out(d),lambda:ACTIVE_FW,BR,PG,PORT,checks.raw_direct_matches,namespace='synthetic',emit=events)
        self.assertTrue(events.call_args.kwargs['full_normalized_evidence'])
        self.assertEqual(events.call_args.kwargs['normalized_objects'][2]['rule']['expr'][3],{'xt':{'type':'match','name':'tcp'}})
    def test_generation_drift_and_foreign_evidence_bounded(self):
        events=Mock()
        with patch.object(m,'generation',side_effect=[7,8]):
            with self.assertRaisesRegex(RuntimeError,'RAW_ACTIVE_GENERATION_DRIFT'):
                m.stable_active(simulated_out(active()),lambda:ACTIVE_FW,BR,PG,PORT,checks.raw_direct_matches,namespace='synthetic',emit=events)
        events.assert_not_called()
        d=active();d['nftables'].append({'rule':rule(BR,PG,33)})
        with patch.object(m,'generation',side_effect=[9,9]):
            with self.assertRaisesRegex(RuntimeError,'RAW_ACTIVE_OBJECTS'):
                m.stable_active(simulated_out(d),lambda:ACTIVE_FW,BR,PG,PORT,checks.raw_direct_matches,namespace='synthetic',emit=events)
        self.assertFalse(events.call_args.kwargs['full_normalized_evidence'])
        self.assertNotIn('normalized_objects',events.call_args.kwargs)
    def test_only_empty_same_born_structure_and_two_rule_birth(self):
        birth=capture()
        self.assertEqual(m.validate_empty_residual(BASE,EMPTY,retained(),birth),(23,29))
        with self.assertRaisesRegex(RuntimeError,'RAW_RETAINED_IDENTITY'):
            m.validate_empty_residual(BASE,EMPTY,retained()+[{'rule':rule(BR,PG,32)}],birth)
        old={'table':TAB,'chain':CHAIN,'rule_handle':31}
        with self.assertRaisesRegex(RuntimeError,'RAW_TWO_RULE_BIRTH_REQUIRED'):
            m.validate_empty_residual(BASE,EMPTY,retained(),old)
        effect=Mock();events=Mock()
        with patch.object(m,'generation',return_value=7),patch.object(m,'read_raw',return_value=retained()+[{'rule':rule(BR,PG,32)}]),patch.object(m,'guarded_batch',effect):
            with self.assertRaisesRegex(RuntimeError,'RAW_RETAINED_IDENTITY'):
                m.restore_residual(out=None,firewall=lambda:EMPTY,inventory=lambda:[],baseline=[],base_fw=BASE,
                    birth=birth,namespace='synthetic',run='1',attempt='UNADMITTED_SOURCE_ONLY',emit=events,
                    fixture_links=lambda:{'lo':1},owned_links=(BR,),temp_absent=lambda:True)
        effect.assert_not_called();events.assert_not_called()
    def test_prior_restoration_protocol_and_gates_unchanged(self):
        old=ast.parse((OLD/'raw_cleanup.py').read_bytes());new=ast.parse((ROOT/'raw_cleanup.py').read_bytes())
        for name in ('generation','stable_absent','stable_readback','require_fixture_absence','restore_residual'):
            self.assertEqual(ast.dump(node(old,name)),ast.dump(node(new,name)),name)
        # The only guarded batch change is the historical-attempt exclusion.
        orig=(OLD/'raw_cleanup.py').read_text()
        newtext=(ROOT/'raw_cleanup.py').read_text()
        oldbatch=ast.get_source_segment(orig,node(old,'guarded_batch'))
        newbatch=ast.get_source_segment(newtext,node(new,'guarded_batch'))
        self.assertEqual(newbatch.replace(",\n                         'ATTENDANCE-C010-T1-HOSTED-A003'",""),oldbatch)
    def test_inert_entry_and_old_attempts_denied(self):
        tree=ast.parse((ROOT/'runner_source_only.py').read_bytes())
        n=node(tree,'residual_entry')
        env=dict(ATTEMPT='UNADMITTED_SOURCE_ONLY',os=Mock(),re=re,emit=Mock(),signal=Mock(),main=Mock())
        exec(compile(ast.fix_missing_locations(ast.Module(body=[n],type_ignores=[])),'inert','exec'),env)
        for a in ('UNADMITTED_SOURCE_ONLY','ATTENDANCE-C010-T1-HOSTED-A001','ATTENDANCE-C010-T1-HOSTED-A002','ATTENDANCE-C010-T1-HOSTED-A003'):
            env['ATTEMPT']=a;env['os'].environ.get.return_value=a
            self.assertEqual(env['residual_entry'](),2)
        env['main'].assert_not_called();env['signal'].signal.assert_not_called()
        ev=Mock();environ={'GITHUB_ACTIONS':'true','GITHUB_REPOSITORY':'mauedgar/ts-execution-lab','GITHUB_RUN_ATTEMPT':'1','GITHUB_RUN_ID':'123'}
        with patch.object(m.os,'geteuid',return_value=0),patch.object(m.os,'readlink',return_value='synthetic'),patch.dict(m.os.environ,environ,clear=True):
            with self.assertRaisesRegex(RuntimeError,'RAW_RESTORE_SCOPE'):
                m.guarded_batch('synthetic','123','ATTENDANCE-C010-T1-HOSTED-A003',ev,7,23,29)
        m.sock.assert_not_called();ev.assert_not_called()
if __name__=='__main__':
    for path in (ROOT/'runner_source_only.py',ROOT/'raw_cleanup.py',ROOT/'checks.py'):
        data=path.read_bytes();compile(data,str(path),'exec')
        print('PARSER_PASS',path.name,len(data),hashlib.sha256(data).hexdigest(),flush=True)
    unittest.main(verbosity=2)
