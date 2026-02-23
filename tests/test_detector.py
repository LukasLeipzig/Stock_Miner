import unittest
import os
from stock_miner.detector import StockDetector

class TestStockDetector(unittest.TestCase):
    def setUp(self):
        self.cwd = os.path.dirname(os.path.abspath(__file__))
        # config folder is in project root
        project_root = os.path.abspath(os.path.join(self.cwd, os.pardir))
        self.watchlist = os.path.join(project_root, 'config', 'watchlist.json')

    def test_load_watchlist(self):
        detector = StockDetector(self.watchlist)
        # Expect at least one mapping loaded
        self.assertTrue(len(detector.ticker_to_company) > 0)

    def test_detect_mentions_returns_list(self):
        detector = StockDetector(self.watchlist)
        mentions = detector.detect_mentions('I like Microsoft and MSFT a lot', 'testid')
        self.assertIsInstance(mentions, list)

if __name__ == '__main__':
    unittest.main()
