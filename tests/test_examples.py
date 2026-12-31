import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from explain import check
from render import state


def load(name):
    return json.loads((ROOT / 'templates' / (name + '.json')).read_text(encoding='utf8'))


def snap(name, t):
    return state(load(name)['scenes'][0], t)


class LessonTests(unittest.TestCase):
    def test_templates(self):
        for name in ['M01','H01','N01','C01','D01']:
            with self.subTest(name=name):
                self.assertEqual(check(load(name)), 30 if name=='N01' else 20)

    def test_dns(self):
        for t,src,dst in [(8,'pc','dns'),(15,'dns','pc')]:
            event=snap('N01',t)[1][0][0]
            self.assertEqual((event['from'],event['to']), (src,dst))
        for tick in range(23*24,30*24):
            nodes,arrows=snap('N01',tick/24)
            self.assertFalse(arrows)
            self.assertEqual(nodes['pc']['value'],'本地缓存有效')

    def test_math(self):
        for t in (3,5,7,18):
            nodes,_=snap('M01',t)
            self.assertEqual(sum(n['kind']=='block' and n['visible'] for n in nodes.values()),10)
            self.assertEqual('value' in nodes['ans'], t>=15.5)

    def test_hanzi(self):
        self.assertNotIn('林', load('H01')['scenes'][0]['title'])
        before,_=snap('H01',12)
        after,_=snap('H01',18)
        self.assertTrue(before['mu1']['visible'])
        self.assertFalse(after['mu1']['visible'])
        self.assertEqual(after['mu2']['value'],'林')

    def test_cpu(self):
        nodes,_=snap('C01',18)
        val=sum(int(n['label'])*int(n['value']) for n in nodes.values() if n['kind']=='bit')
        self.assertEqual(val,5)
        self.assertEqual(nodes['ans']['value'].split()[-1],str(val))

    def test_order(self):
        self.assertEqual(snap('D01',9)[0]['code']['value'],'price(200)=180')
        self.assertEqual(snap('D01',18)[0]['code']['value'],'200-10=190')

    def test_length(self):
        doc=load('N01')
        with self.assertRaises(ValueError):
            check(doc,full=True)
        doc['scenes']=[dict(doc['scenes'][0],id=f'test-{i}') for i in range(10)]
        self.assertEqual(check(doc,full=True),300)
