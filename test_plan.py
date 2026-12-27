import random
import unittest
from plan import amount, solve


def run_plan(groups, price=10, target=50):
    return solve((f"{i}\t{j}\t{x}" for i, g in enumerate(groups, 1)
                  for j, x in enumerate(g, 1)), amount(str(price)), target)


class PlanTest(unittest.TestCase):
    def test_exact(self):
        a = run_plan([[4, 1, 0, 9], [3, 2]])
        self.assertEqual((a['cap'], a['requests_blocked'], a['accounts_affected']), (3, 1, 1))
        self.assertEqual(a['model_cost_avoided_usd'], '9.00000000')
        self.assertEqual(a['loss_accounts_before'], 1)
        self.assertEqual(a['loss_accounts_after'], 0)

    def test_edges(self):
        self.assertEqual(run_plan([[0, 5]])['status'], 'no_cap_needed')
        self.assertEqual(run_plan([['5.00000001']])['status'], 'no_positive_cap')
        for row in ['', '1 1 4', '2\t2\t0', '1\t1\t-1', '1\t1\tNaN',
                    '1\t1\t0.000000001', '1\t1\t0\n1\t1\t0','2\t1\t3\n1\t1\t2']:
            with self.assertRaises(ValueError):
                solve(row.splitlines(), amount('1'), 5)

    def test_brute_force(self):
        rng = random.Random(42)
        for _ in range(500):
            groups = [[rng.randrange(8) for _ in range(rng.randrange(1, 10))]
                      for _ in range(rng.randrange(1, 8))]
            t = rng.randrange(100)
            a = run_plan(groups, target=t)
            m = max(map(len, groups))
            best = max(k for k in range(m+1) if
                       100*sum(sum(g[:k]) for g in groups) <= 10*len(groups)*(100-t))
            self.assertEqual(a['cap'], best if 0 < best < m else None)
            if best:
                self.assertEqual(a['loss_accounts_after'], sum(sum(g[:best]) > 10 for g in groups))
                self.assertEqual(a['accounts_affected'], sum(len(g)>best for g in groups))
                self.assertEqual(a['requests_blocked'], sum(max(0,len(g)-best) for g in groups))
