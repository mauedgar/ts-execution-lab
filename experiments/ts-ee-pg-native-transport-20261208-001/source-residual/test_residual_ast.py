"""AST-only tests of exact changed cleanup bodies. No candidate imports or native effects."""
import ast
import hashlib
import json
import pathlib
import re
import stat
import subprocess
import time
import types
import unittest
from unittest.mock import patch

ROOT=pathlib.Path(__file__).resolve().parent
RUNNER=ROOT/'runner_residual.py'
WRAPPER=ROOT/'wrapper_residual.py'
CHECKS=ROOT.parent/'source-repair'/'checks.py'
def parsed(path):
    raw=path.read_bytes()
    compile(raw,str(path),'exec')
    print('PARSER_PASS',path.name,len(raw),hashlib.sha256(raw).hexdigest(),flush=True)
    return ast.parse(raw)
rt=parsed(RUNNER)
wt=parsed(WRAPPER)
ct=parsed(CHECKS)
def function(tree,name):
    return next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
def compile_nodes(nodes,env):
    tree=ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[]))
    exec(compile(tree,'<extracted exact AST>','exec'),env)
def need(condition,code):
    if not condition:raise RuntimeError(code)
def digest(text):return hashlib.sha256(text.encode()).hexdigest()
# The existing final_equality oracle is reused, not replaced by a permissive mock.
helper_env={}
compile_nodes([function(ct,'final_equality')],helper_env)
final_equality=helper_env['final_equality']
def embedded(tree):
    names={'PROBE','SINK','DNS'}
    for n in tree.body:
        if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in names:
            compile(ast.literal_eval(n.value),n.targets[0].id,'exec')
            print('EMBEDDED_PARSER_PASS',n.targets[0].id,flush=True)
    n=function(tree,'restricted_identity')
    code=next(ast.literal_eval(x.value) for x in n.body if isinstance(x,ast.Assign) and x.targets[0].id=='code')
    compile(code,'restricted_identity','exec')
    print('EMBEDDED_PARSER_PASS restricted_identity',flush=True)
embedded(rt)
# Compile the EXACT finalbody of the runner's main try/finally, not its setup.
main=function(rt,'main')
cleanup=next(n for n in main.body if isinstance(n,ast.Try) and n.finalbody)
variables=('pending','children','image_effect','cid','nid','run','baseline','peer_created','peer_inode',
           'veth_created','veth_index','rules','temp_intent','temp_identity','temp','base_fw',
           'known_rules','failure','absent_temp')
initializer=ast.parse('\n'.join(x+'=state['+repr(x)+']' for x in variables)).body
fn=ast.parse('def exercise(state):\n pass').body[0]
fn.body=initializer+cleanup.finalbody
class Sink:
    def __init__(self,fail=False):self.returncode=None;self.fail=fail;self.waits=0
    def poll(self):return self.returncode
    def terminate(self):pass
    def wait(self,timeout):
        self.waits+=1
        if self.fail:raise subprocess.TimeoutExpired('inert-sink',timeout)
        self.returncode=-15
        return self.returncode
class Log:
    def close(self):pass
class Fixture:
    def __init__(self,*,pending=(),child_fail=False,image='CONFIRMED',failure=None,
                 container=True,fail_step=None,final_drift=False):
        self.cid='c'*64 if container else None
        self.nid='d'*64
        self.baseline={'containers':[],'networks':[],'volumes':[],'namespaces':[]}
        self.inv={k:list(v) for k,v in self.baseline.items()}
        self.inv['containers']=[self.cid] if self.cid else []
        self.inv['networks']=[self.nid]
        self.inv['namespaces']=['ns-inert']
        self.veth=True
        self.rules=True
        self.temp=True
        self.fail_step=fail_step
        self.final_drift=final_drift
        self.actions=[]
        self.events=[]
        self.sink=Sink(child_fail)
        self.state=dict(pending=set(pending),children=[(self.sink,Log())],
            image_effect=image,image_id='synthetic-image',cid=self.cid,nid=self.nid,run='123',
            baseline=self.baseline,peer_created=True,peer_inode=77,veth_created=True,veth_index=11,
            rules=[('iptables','INPUT',['-m','comment','--comment','ts-test-owned','-j','DROP'])],
            temp_intent=True,temp_identity=(1,2,0),temp=self,base_fw={'iptables-save':'baseline','ip6tables-save':'baseline6'},
            known_rules={'iptables-save':set(),'ip6tables-save':set()},failure=failure,absent_temp=lambda:not self.temp)
    def __str__(self):return '/inert/fixture-temp'
    def lstat(self):return types.SimpleNamespace(st_mode=stat.S_IFDIR,st_dev=1,st_ino=2,st_uid=0)
    def inventory(self):return {k:list(v) for k,v in self.inv.items()}
    def firewall(self):
        return {'iptables-save':'drift' if self.rules or self.final_drift else 'baseline','ip6tables-save':'baseline6'}
    def emit(self,kind,**kw):self.events.append((kind,kw))
    def call(self,*args,**kw):
        if args[:3]==('docker','rm','-fv'):
            self.actions.append('container')
            self.inv['containers']=[]
            if self.fail_step=='container':raise TimeoutError('ambiguous container removal')
        elif args[:3]==('ip','netns','del'):
            self.actions.append('peer')
            need(args[3]=='ns-inert','PEER_ID')
            self.inv['namespaces']=[]
        elif args[:3]==('ip','link','del'):
            self.actions.append('veth')
            need(args[3]=='veth-inert','VETH_ID')
            self.veth=False
        elif args[:3]==('docker','network','rm'):
            self.actions.append('network')
            self.inv['networks']=[]
            if self.fail_step=='network':raise TimeoutError('ambiguous network removal')
        elif args[:3]==('iptables','-w','-C'):
            need(self.rules,'RULE_MISSING')
        elif args[:3]==('iptables','-w','-D'):
            self.actions.append('rule')
            if self.fail_step=='rule':raise TimeoutError('ambiguous rule removal')
            self.rules=False
        else:raise AssertionError('unexpected mutation '+repr(args))
    def out(self,*args):
        need(args==('iptables','-w','-S','INPUT'),'UNEXPECTED_QUERY')
        return '-A INPUT -m comment --comment ts-test-owned -j DROP' if self.rules else ''
    def remove_temp(self,path):
        need(path is self,'TEMP_ID')
        self.actions.append('temp')
        self.temp=False
    def run(self):
        # No real subprocess, path, firewall, namespace or Docker operation is available.
        g=dict(need=need,re=re,stat=stat,inventory=self.inventory,firewall=self.firewall,
               links=lambda:({'lo':1,'veth-inert':11} if self.veth else {'lo':1}),
               os=types.SimpleNamespace(stat=lambda p:types.SimpleNamespace(st_ino=77)),
               emit=self.emit,call=self.call,out=self.out,digest=digest,
               verify_owner=lambda kind,ident,run:{'Containers':{}},shutil=types.SimpleNamespace(rmtree=self.remove_temp),
               BR='br-inert',VH='veth-inert',VP='peer-inert',PEER='ns-inert',PG='172.30.250.2',PORT=5432,
               final_equality=final_equality,firewall_delta_summary=lambda *a,**k:{'mock_drift':True},
               image_id='synthetic-image')
        compile_nodes([fn],g)
        rc=g['exercise'](self.state)
        terminal=[x for k,x in self.events if k=='TERMINAL']
        need(len(terminal)==1,'TERMINAL_COUNT')
        return rc,terminal[0]
class RunnerTests(unittest.TestCase):
    def assert_retained(self,f):
        rc,t=f.run()
        self.assertEqual(rc,1)
        self.assertEqual(t['status'],'STOP_RECONCILE_UNKNOWN')
        self.assertEqual(f.actions,[])
        self.assertTrue(t['retention_candidates'])
        self.assertTrue(f.temp and f.rules)
    def test_ambiguous_create_empty_inventory(self):
        self.assert_retained(Fixture(pending=['container-create-start'],container=False))
    def test_other_setup_intents(self):
        for intent in ['network-create','uid-helper','sink-launch:peer','peer-setup','temp-create','rule-insert:uid-deny']:
            with self.subTest(intent=intent):
                self.assert_retained(Fixture(pending=[intent],container=False))
    def test_unjoined_sink(self):
        f=Fixture(child_fail=True)
        self.assert_retained(f)
        self.assertEqual(f.sink.waits,1)
    def test_unknown_image(self):
        self.assert_retained(Fixture(image='UNKNOWN',container=False))
    def test_terminal_failure_absent(self):
        f=Fixture(container=False,failure='known terminal failure after settled setup')
        rc,t=f.run()
        self.assertEqual((rc,t['status']),(1,'FAIL_CLEANUP_CONFIRMED'))
        self.assertEqual(f.actions,['peer','veth','network','rule','temp'])
    def test_ordinary_cleanup(self):
        f=Fixture()
        rc,t=f.run()
        self.assertEqual((rc,t['status']),(0,'PASS'))
        self.assertEqual(f.actions,['container','peer','veth','network','rule','temp'])
    def test_ambiguous_remove_currently_empty(self):
        f=Fixture(fail_step='container')
        rc,t=f.run()
        self.assertEqual(t['status'],'STOP_RECONCILE_UNKNOWN')
        self.assertEqual(f.actions,['container'])
        self.assertTrue(f.rules and f.temp)
    def test_network_removal_uncertainty(self):
        f=Fixture(fail_step='network')
        rc,t=f.run()
        self.assertEqual(t['status'],'STOP_RECONCILE_UNKNOWN')
        self.assertEqual(f.actions,['container','peer','veth','network'])
        self.assertTrue(f.rules and f.temp)
    def test_rule_removal_uncertainty(self):
        f=Fixture(fail_step='rule')
        rc,t=f.run()
        self.assertEqual(t['status'],'STOP_RECONCILE_UNKNOWN')
        self.assertEqual(f.actions,['container','peer','veth','network','rule'])
        self.assertTrue(f.temp)
    def test_final_readback_drift(self):
        f=Fixture(final_drift=True)
        rc,t=f.run()
        self.assertEqual(t['status'],'STOP_RECONCILE_UNKNOWN')
        self.assertEqual(f.actions,['container','peer','veth','network','rule','temp'])
# Wrapper: execute exact main and join predicate with inert dependencies.
class Child:
    pid=98765
    def __init__(self,mode):
        self.mode=mode
        self.returncode=None
        self.waits=[]
        self.terminates=0
        self.kills=0
    def poll(self):
        if self.mode in ('poll-fail-live','poll-fail-terminal'):raise RuntimeError('poll failure')
        if self.mode in ('term-fail','kill-fail','wait-fail'):return None
        self.returncode=0
        return 0
    def wait(self,timeout):
        self.waits.append(timeout)
        if self.mode in ('poll-fail-live','term-fail','kill-fail'):
            raise subprocess.TimeoutExpired('inert-child',timeout)
        if self.mode=='wait-fail':raise RuntimeError('wait failure')
        self.returncode=0
        return 0
    def terminate(self):
        self.terminates+=1
        if self.mode=='term-fail':raise RuntimeError('terminate failure')
    def kill(self):
        self.kills+=1
        raise RuntimeError('kill failure')
class Config:
    name='inert-config'
    def __init__(self,pre_fail):self.present=False;self.pre_fail=pre_fail
    def __str__(self):return '/inert/config'
    def mkdir(self,**kw):self.present=True
    def iterdir(self):return iter(['collision'] if self.pre_fail else [])
class WrapperFixture:
    def __init__(self,mode):
        self.mode=mode;self.config=Config(mode=='pre-fail');self.child=Child(mode)
        self.events=[];self.removed=0;self.launches=0;self.handlers={};self.group_checks=0
    def emit(self,kind,**kw):
        self.events.append((kind,kw))
        if kind=='NATIVE_CHILD_INTENT' and self.mode=='term-fail':self.handlers[15](15,None)
    def signal(self,sig,handler):
        old=self.handlers.get(sig,None);self.handlers[sig]=handler;return old
    def popen(self,*a,**kw):
        self.launches+=1
        need(kw.get('start_new_session') is True,'SESSION_REQUIRED')
        if self.mode=='launch-ambiguous':raise RuntimeError('Popen ambiguous')
        return self.child
    def killpg(self,pid,sig):
        self.group_checks+=1
        need(pid==self.child.pid and sig==0,'ONLY_ORIGINAL_GROUP_OBSERVATION')
        if self.mode=='group-present':return
        if self.mode=='group-permission':raise PermissionError('group unknown')
        raise ProcessLookupError()
    def clean(self,path,recorded):
        need(path is self.config and recorded==(1,2,0),'CONFIG_OWNER')
        self.removed+=1;path.present=False
    def run(self):
        keys=('GITHUB_ACTIONS','GITHUB_REPOSITORY','GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT','RUNNER_OS','RUNNER_ARCH')
        g=dict(need=need,validate_binding=lambda:(pathlib.Path('/inert/runner.py'),self.config),
               emit=self.emit,identity=lambda p:(1,2,0),absent=lambda p:not p.present,
               cleanup_config=self.clean,ATTEMPT='UNBOUND',RUNNER_SHA256='UNBOUND',
               os=types.SimpleNamespace(environ={k:'mock' for k in keys},killpg=self.killpg),
               signal=types.SimpleNamespace(SIGTERM=15,SIGINT=2,signal=self.signal),
               subprocess=types.SimpleNamespace(Popen=self.popen,TimeoutExpired=subprocess.TimeoutExpired),
               sys=types.SimpleNamespace(executable='/inert/python'))
        compile_nodes([function(wt,'joined_child_group_absent'),function(wt,'main')],g)
        if self.mode=='kill-fail':
            clock=iter([0,541,541,1000,1000])
            with patch.object(time,'monotonic',side_effect=lambda:next(clock)):rc=g['main']()
        else:rc=g['main']()
        terminal=[x for k,x in self.events if k=='WRAPPER_TERMINAL']
        need(len(terminal)==1,'WRAPPER_TERMINAL_COUNT')
        return rc,terminal[0]
class WrapperTests(unittest.TestCase):
    def test_joined_group_absent(self):
        f=WrapperFixture('normal')
        rc,t=f.run()
        self.assertEqual((rc,t['status']),(0,'WRAPPER_PASS_REQUIRES_CHILD_RECEIPT'))
        self.assertEqual((f.launches,f.removed),(1,1))
        self.assertTrue(t['child_joined_group_absent'])
    def test_no_launch(self):
        f=WrapperFixture('pre-fail')
        rc,t=f.run()
        self.assertEqual((f.launches,f.removed),(0,1))
        self.assertEqual(t['status'],'STOP_RECONCILE_UNKNOWN')
    def test_ambiguous_or_unjoined_retains(self):
        for mode in ('launch-ambiguous','poll-fail-live','wait-fail','term-fail','kill-fail','group-present','group-permission'):
            with self.subTest(mode=mode):
                f=WrapperFixture(mode)
                rc,t=f.run()
                self.assertEqual((rc,t['status']),(1,'STOP_RECONCILE_UNKNOWN'))
                self.assertEqual((f.launches,f.removed),(1,0))
                self.assertTrue(t['config_retained'] and f.config.present)
                self.assertIsNone(t['config_absent'])
                if mode=='term-fail':self.assertEqual(f.child.terminates,1)
                if mode=='kill-fail':self.assertEqual((f.child.terminates,f.child.kills),(1,1))
    def test_observation_exception_but_same_child_conclusive(self):
        f=WrapperFixture('poll-fail-terminal')
        rc,t=f.run()
        self.assertEqual(t['status'],'STOP_RECONCILE_UNKNOWN')
        self.assertEqual((f.launches,f.removed),(1,1))
        self.assertTrue(t['child_joined_group_absent'])
if __name__=='__main__':
    unittest.main(verbosity=2)
