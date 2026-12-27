import json
import unittest
from unittest.mock import patch
from voice_watch import D, UTC, dt, example, request_body, validate, summarize, notify, fetch

NOW=dt.datetime(2027,1,16,tzinfo=UTC)


class VoiceTest(unittest.TestCase):
    def test_request(self):
        queries=request_body(NOW)['queries']
        self.assertEqual(queries[0]['timeRange']['start'],'2027-01-01T00:00:00Z')
        self.assertEqual(queries[1]['groupBy'],['assistantId'])
        self.assertEqual({x['column'] for x in queries[0]['operations']},{'id','cost'})

    def test_reconcile(self):
        for field,v in [('priced',0),('spend',51),('assistantId',None),
                        ('assistantId','demo-b'),('assistantId','malformed\n'),
                        ('calls',-1),('spend','NaN')]:
            rows=example()
            rows[1]['result'][0][field]=v
            with self.assertRaises(ValueError):
                validate(rows)

    def test_states(self):
        rows=example()
        state,text=summarize(rows,NOW,D(49))
        self.assertEqual(state[1],(('demo-a','LIMIT'),))
        self.assertNotIn('demo-b',text)
        self.assertEqual(summarize(rows[::-1],NOW,D(90))[0][1],(('demo-a','PACE'),))
        self.assertEqual(summarize(rows,NOW,D(200))[0][1],())
        with patch('voice_watch.deliver') as mail, patch('builtins.print'):
            notify(state,text,'finance@example.com')
            self.assertNotIn('demo-a',mail.call_args.args[-1])

    @patch('voice_watch.http.client.HTTPSConnection')
    def test_api(self,https):
        conn=https.return_value
        r=conn.getresponse.return_value
        r.status=200
        r.read.return_value=json.dumps(example()).encode()
        self.assertEqual(validate(fetch('test-only',NOW))[1],55)
        self.assertEqual(conn.request.call_args.args,('POST','/analytics'))
        self.assertNotIn('test-only',conn.request.call_args.kwargs['body'])
        r.status=302
        with self.assertRaises(ValueError):
            fetch('test-only',NOW)
        self.assertEqual(conn.request.call_count,2)
