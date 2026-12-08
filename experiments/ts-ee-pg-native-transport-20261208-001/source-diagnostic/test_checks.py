import unittest
from checks import raw_direct_matches, firewall_delta_summary

RULE = '-A PREROUTING -d 172.30.250.2/32 ! -i tst1pg0 -p tcp -m tcp --dport 5432 -j DROP'
def snap(*lines, table='raw'):
    return '\n'.join(['*'+table, ':PREROUTING ACCEPT [0:0]', *lines, 'COMMIT'])
class Checks(unittest.TestCase):
    def match(self,s):
        return raw_direct_matches(s,'tst1pg0','172.30.250.2',5432)
    def test_exact(self): self.assertEqual(self.match(snap('[2:120] '+RULE)),[2])
    def test_zero(self): self.assertEqual(self.match(snap('[0:0] '+RULE)),[0])
    def test_wrong_table(self): self.assertEqual(self.match(snap('[2:120] '+RULE,table='filter')),[])
    def test_wrong_scope(self):
        for rule in [RULE.replace('5432','5433'), RULE.replace('tst1pg0','foreign'),RULE.replace('172.30.250.2','172.30.250.3'),RULE.replace('! -i','-i'),RULE.replace('DROP','ACCEPT'),RULE+' -s 198.18.0.0/15']:
            self.assertEqual(self.match(snap('[2:120] '+rule)),[])
    def test_missing_counter(self): self.assertEqual(self.match(snap(RULE)),[])
    def test_duplicate(self): self.assertEqual(self.match(snap('[1:60] '+RULE,'[2:120] '+RULE)),[1,2])
    def test_tables(self): self.assertEqual(self.match(snap('[4:240] '+RULE,table='filter')+'\n'+snap('[1:60] '+RULE)),[1])
    def test_clean(self): self.assertEqual(firewall_delta_summary(snap(),snap()),{'removed':[],'added':[],'order_or_other_drift':False})
    def test_rule_add(self): self.assertEqual(firewall_delta_summary(snap(),snap(RULE))['added'][0]['kind'],'RULE')
    def test_raw_table_creation(self): self.assertEqual({x['kind'] for x in firewall_delta_summary('',snap())['added']},{'CHAIN','TABLE'})
    def test_order(self): self.assertTrue(firewall_delta_summary(snap('-A X -j DROP','-A X -j ACCEPT'),snap('-A X -j ACCEPT','-A X -j DROP'))['order_or_other_drift'])
    def test_change_policy(self): self.assertEqual(len(firewall_delta_summary(snap(),snap().replace('ACCEPT','DROP'))['removed']),1)
if __name__=='__main__': unittest.main(verbosity=2)
