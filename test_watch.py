from datetime import datetime
import subprocess
import sys
import unittest
from unittest.mock import patch
from pathlib import Path
from watch import D, UTC, analyze, deliver, poll, read_key


def data(spend, byok=0):
    return {'usage_monthly': D(spend), 'byok_usage_monthly': D(byok)}


class TestWatch(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,11,10,tzinfo=UTC)

    def test_pace(self):
        status,body=analyze(data('32.50','5'),D(100),self.now)
        self.assertEqual(status,'PACE')
        self.assertIn('$125.00',body)
        self.assertIn('$2.97',body)
        self.assertIn('estimates',body)
        self.assertEqual(analyze(data(42),D(100),self.now.replace(day=1))[0],'OK')
        for n,state in [(79,'OK'),(80,'NEAR'),(100,'LIMIT'),(110,'LIMIT')]:
            self.assertEqual(analyze(data(n),D(100),self.now.replace(day=30))[0],state)

    def test_transition(self):
        messages=[]
        previous=None
        for seq in [data(1),data(1),{},data(-1),data(3),data(99),data(99),data(110)]:
            previous=poll('example',D(100),self.now,previous,None,
                          lambda k:seq, lambda _,s,b:messages.append(s))
        self.assertEqual(messages,['OK','UNAVAILABLE','OK','NEAR','LIMIT'])
        poll('example',D(100),self.now.replace(month=12),previous,None,
             lambda k:data(110),lambda _,s,b:messages.append(s))
        self.assertEqual(messages[-2:],['LIMIT','LIMIT'])

    def test_bad_values(self):
        for v in [data('NaN'),data('Infinity'),data(-1),dict(usage_monthly=1),
                  data(5)|{'is_management_key':True},data(2)|{'usage_monthly':True}]:
            self.assertEqual(poll('invalid',D(10),self.now,None,None,
                                  lambda k:v,lambda *args:None)[1],'UNAVAILABLE')

    @patch('watch.http.client.HTTPSConnection')
    def test_no_redirect_or_key_echo(self,https):
        conn=https.return_value
        response=conn.getresponse.return_value
        response.status=302
        with self.assertRaises(ValueError):
            read_key('test-token')
        self.assertEqual(conn.request.call_count,1)
        self.assertEqual(conn.request.call_args.args,('GET','/api/v1/key'))
        https.assert_called_once_with('openrouter.ai',timeout=12)
        response.status=200
        response.read.return_value=b'{"data":{"usage_monthly":0.21,"byok_usage_monthly":0,"label":"test-token"}}'
        state,text=analyze(read_key('test-token'),D(20),self.now)
        self.assertNotIn('test-token',text)
        self.assertIn('$0.21',text)

    @patch('watch.subprocess.run')
    @patch('builtins.print')
    def test_delivery(self,_,send):
        deliver('finance@example.com','NEAR','alert')
        self.assertNotIn('OPENROUTER_API_KEY',send.call_args.kwargs['env'])
        self.assertIn(b'To: finance@example.com',send.call_args.kwargs['input'])

    def test_missing_key(self):
        p=subprocess.run([sys.executable,'-I',str(Path(__file__).with_name('watch.py')),
                          '--budget','100'],env={},capture_output=True)
        self.assertNotEqual(p.returncode,0)
        self.assertIn(b'OPENROUTER_API_KEY',p.stderr)

    def test_auto(self):
        v=data('60','41')|dict(limit_reset='monthly',limit=100,include_byok_in_limit=False)
        result=analyze(v,None,self.now.replace(day=29))
        self.assertEqual(result[0],'OK')
        self.assertIn('excludes external',result[1])
        self.assertEqual(analyze(v,D(100),self.now)[0],'LIMIT')
        v['include_byok_in_limit']=True
        self.assertEqual(analyze(v,None,self.now)[0],'LIMIT')
        for interval in ['daily','weekly',None]:
            v['limit_reset']=interval
            with self.assertRaises(ValueError):
                analyze(v,None,self.now)
