from unittest import TestCase
from unittest.mock import patch
from voice_watch import request_body, minute_report, example, D, main, dt, UTC
now=dt.datetime(2026,12,10,tzinfo=UTC)

class Minutes(TestCase):
    def test_only_minutes(self):
        for query in request_body(now,minutes=True)['queries']:
            self.assertEqual([(x['operation'],x['column']) for x in query['operations']],
                             [('sum','minutesUsed'),('count','id'),('count','minutesUsed')])
    def test_limit(self):
        state,text=minute_report(example(),now,D(50))
        self.assertEqual(state[1],(('demo-a','LIMIT'),))
        self.assertIn('55.00 minutes',text)
        self.assertNotIn('$',text)
        self.assertEqual(minute_report(example(),now,D(60))[0][1],(('demo-a','NEAR'),))
        self.assertEqual(minute_report(example(),now,D(100))[0][1],())
        self.assertIn('10.00 minutes over',minute_report(example(),now,D(40))[1])
    def test_incomplete(self):
        for field in ('priced','spend'):
            rows=example()
            rows[1]['result'][0][field]=0
            with self.assertRaises(ValueError):
                minute_report(rows,now,D(100))
    @patch('sys.argv',['vyldor','--minutes','49'])
    @patch.dict('os.environ',{'VAPI_PRIVATE_KEY':'fixture'})
    @patch('voice_watch.fetch',return_value=example())
    @patch('voice_watch.notify')
    def test_once(self,notify,fetch):
        self.assertEqual(main(),0)
        self.assertTrue(fetch.call_args.kwargs['minutes'])
        self.assertIn('minutes',notify.call_args.args[1])
