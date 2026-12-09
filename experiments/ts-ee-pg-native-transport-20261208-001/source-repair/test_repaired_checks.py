import unittest
from checks import exact_link_map, owned_rule_prefix, final_equality, firewall_delta_summary

class Repaired(unittest.TestCase):
    def test_link_success(self):
        self.assertEqual(exact_link_map([{'ifname':'lo','ifindex':1},{'ifname':'tst1pg0','ifindex':5}]),{'lo':1,'tst1pg0':5})
    def test_link_invalid(self):
        for bad in [None,[],{},[{'ifname':'lo','ifindex':True}],[{'ifname':'eth0','ifindex':2}], [{'ifname':'lo','ifindex':1},{'ifname':'lo','ifindex':2}], [{'ifname':'lo','ifindex':1},{'ifname':'eth0','ifindex':1}]]:
            with self.subTest(bad=bad), self.assertRaises(RuntimeError): exact_link_map(bad)
    def test_owned_prefix(self):
        a='-A INPUT -m comment --comment "ts-ee-t1-a" -j DROP'
        b='-A INPUT -m comment --comment ts-ee-t1-b -j ACCEPT'
        self.assertEqual(owned_rule_prefix([a,b,'-A INPUT -j RETURN'],['ts-ee-t1-a','ts-ee-t1-b']),(a,b))
        for rules in [[b,a],[a,b,a],['-A INPUT -j ACCEPT',a,b],[a],['-A INPUT -m comment --comment ts-ee-t1-a-extra -j DROP',b]]:
            with self.subTest(rules=rules), self.assertRaises(RuntimeError): owned_rule_prefix(rules,['ts-ee-t1-a','ts-ee-t1-b'])
    def test_final_equality(self):
        b={'containers':[],'networks':['base'],'namespaces':[],'volumes':[]}; f={'iptables-save':'baseline','ip6tables-save':'baseline6'}
        self.assertEqual(final_equality(b,f,b,f,{'lo':1},('tst1pg0','tst1host'),True),[])
        self.assertEqual(final_equality(b,f,{**b,'containers':['late']},{**f,'iptables-save':'late'},{'lo':1,'tst1pg0':2},('tst1pg0',),False),['INVENTORY_DRIFT_OR_UNKNOWN','FIREWALL_DRIFT_OR_UNKNOWN','LINK_RESIDUAL_OR_UNKNOWN','TEMP_RESIDUAL_OR_UNKNOWN'])
        self.assertEqual(len(final_equality(b,f,None,None,None,('tst1pg0',),None)),4)
    def test_mixed_order_and_addition(self):
        a='*filter\n:INPUT ACCEPT [0:0]\n-A INPUT -j DROP\n-A INPUT -j ACCEPT\nCOMMIT'
        b='*filter\n:INPUT ACCEPT [0:0]\n-A INPUT -j ACCEPT\n-A INPUT -j DROP\n-A INPUT -j RETURN\nCOMMIT'
        r=firewall_delta_summary(a,b)
        self.assertTrue(r['order_changed']);self.assertEqual(r['counts'],{'removed':0,'added':1,'order_moves':2});self.assertFalse(r['strict_equal'])
    def test_scoped_native_and_owned(self):
        native='-A PREROUTING -d 172.30.250.2/32 ! -i tst1pg0 -p tcp -m tcp --dport 5432 -j DROP'
        owned='-A INPUT -m comment --comment ts-ee-t1-own -j DROP'
        foreign='-A INPUT -s 10.23.45.67/32 -j ACCEPT'
        text='*raw\n:PREROUTING ACCEPT [0:0]\n'+native+'\nCOMMIT\n*filter\n'+owned+'\n'+foreign+'\nCOMMIT'
        r=firewall_delta_summary('',text,known={owned},scope=('tst1pg0','172.30.250.2',5432))
        self.assertEqual(r['classification_counts'],{'RAW_BUILTIN_STRUCTURE_UNATTRIBUTED':2,'EXACT_NATIVE_DIRECT_DROP_SIGNATURE':1,'UNKNOWN_OR_UNRELATED':2,'EXACT_OBSERVED_OWNED_RULE':1})
        self.assertNotIn('10.23.45.67',str(r));self.assertFalse(r['strict_equal'])
    def test_owned_rule_other_table_is_unknown(self):
        line='-A INPUT -m comment --comment ts-ee-t1-own -j DROP'
        r=firewall_delta_summary('', '*mangle\n'+line+'\nCOMMIT', known={line})
        self.assertEqual(r['classification_counts'], {'UNKNOWN_OR_UNRELATED':2})
        self.assertFalse(r['strict_equal'])
    def test_duplicate_and_bounds(self):
        a='*filter\n'+('\n'.join(['-A INPUT -j DROP']*40))+'\nCOMMIT'
        r=firewall_delta_summary('',a)
        self.assertTrue(r['truncated']);self.assertEqual(r['counts']['added'],41);self.assertEqual(len(r['added']),32)
        self.assertTrue(firewall_delta_summary(a,a)['strict_equal'])
    def test_policy_and_raw_table(self):
        a='*filter\n:INPUT ACCEPT [0:0]\nCOMMIT';b=a.replace('ACCEPT','DROP')+'\n*raw\n:OUTPUT ACCEPT [0:0]\nCOMMIT'
        r=firewall_delta_summary(a,b)
        self.assertEqual(r['counts']['removed'],1);self.assertEqual(r['counts']['added'],3);self.assertFalse(r['strict_equal'])
if __name__=='__main__':unittest.main(verbosity=2)
