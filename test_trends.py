import datetime as dt
import unittest
from unittest.mock import patch
from trends import compare,check
from voice_watch import UTC, example
NOW=dt.datetime(2027,1,1,5,45,tzinfo=UTC)

def window(n,c):
    row=dict(calls=n,priced=n,spend=c)
    return [dict(name='allCalls',result=[row]),dict(name='byAssistant',
            result=[dict(row,assistantId='x')] if n else [])]

class Changes(unittest.TestCase):
    def test_components(self):
        for calls,spend,label in [(20,20,'VOLUME'),(10,20,'CALL COST'),(10,15,'CALL COST')]:
            state,msg=compare(window(calls,spend),window(70,70),NOW)
            self.assertEqual(state[1],(('x',label),))
        self.assertIn('Volume effect -5.00 USD, average call cost effect +15.00 USD',
                      compare(window(5,20),window(70,70),NOW)[1])

    def test_new(self):
        self.assertEqual(compare(window(4,5),window(0,0),NOW)[0][1],(('x','NEW'),))
        for cost in [0,4]:
            self.assertFalse(compare(window(2,cost),window(0,0),NOW)[0][1])
        self.assertFalse(compare(window(10,149),window(70,700),NOW)[0][1])

    def test_partial(self):
        bad=example()
        bad[0]['result'][0]['priced']=0
        with self.assertRaises(ValueError):
            compare(example(),bad,NOW)

    @patch('trends.fetch')
    def test_ranges(self,mock):
        mock.side_effect=[window(10,30),window(70,70)]
        check('fixture',NOW)
        first,second=[x.args for x in mock.call_args_list]
        self.assertEqual(first[2],second[1])
        self.assertEqual(first[1]-first[2],dt.timedelta(days=1))
        self.assertEqual(second[1]-second[2],dt.timedelta(days=7))
        self.assertEqual(first[1].minute,0)
