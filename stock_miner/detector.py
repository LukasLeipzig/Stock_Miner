import re
import json
from typing import List, Dict
from collections import defaultdict
from . import config

class StockDetector:
    def __init__(self, watchlist_path: str):
        self.company_to_ticker = {}
        self.ticker_to_company = {}
        self._load_watchlist_safe(watchlist_path)
        print(f"Loaded {len(self.ticker_to_company)} companies from watchlist")
    
    def _load_watchlist_safe(self, watchlist_path: str):
        """Load watchlist safely, handling errors"""
        try:
            with open(watchlist_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            print(f"Error loading watchlist: {e}")
            data = []
        
        count = 0
        for entry in data:
            try:
                company = str(entry.get('company', '')).strip()
                ticker = str(entry.get('ticker', '')).strip().upper()
                
                if company and ticker and len(company) > 1 and len(ticker) > 1:
                    self.company_to_ticker[company.lower()] = ticker
                    self.ticker_to_company[ticker] = company
                    count += 1
            except Exception as e:
                print(f"Warning: Skipping invalid entry: {e}")
                continue
        
        print(f"Successfully loaded {count} valid entries")
    
    def detect_mentions(self, text: str, content_id: str = None) -> List[Dict]:
        """Simple mention detection"""
        if not text or len(text) < config.MIN_TEXT_LENGTH:
            return []
        
        mentions = []
        
        # Check for company mentions (with word boundaries)
        for company_lower, ticker in self.company_to_ticker.items():
            if not company_lower or not ticker:
                continue
            
            # Use regex with word boundaries to avoid partial matches
            pattern = rf'(?<!\w){re.escape(company_lower)}(?!\w)'
            matches = re.finditer(pattern, text.lower())
            
            for match in matches:
                idx = match.start()
                ctx_start = max(0, idx - config.CONTEXT_WINDOW)
                ctx_end = min(len(text), idx + len(company_lower) + config.CONTEXT_WINDOW)
                context = text[ctx_start:ctx_end]
                
                mentions.append({
                    'content_id': content_id,
                    'ticker': ticker,
                    'mention_type': 'company',
                    'context_text': context,
                    'position': idx
                })
        
        # Check for ticker mentions (exact match with strict word boundaries)
        for ticker in self.ticker_to_company.keys():
            if not ticker:
                continue
                
            # Use negative lookahead/lookbehind for strict word boundary matching
            # This ensures ticker is not part of a larger word (e.g., XP in "export")
            pattern = rf'(?<!\w){re.escape(ticker)}(?!\w)'
            matches = re.finditer(pattern, text, re.IGNORECASE)
            
            for match in matches:
                idx = match.start()
                ctx_start = max(0, idx - config.CONTEXT_WINDOW)
                ctx_end = min(len(text), idx + len(ticker) + config.CONTEXT_WINDOW)
                context = text[ctx_start:ctx_end]
                
                mentions.append({
                    'content_id': content_id,
                    'ticker': ticker,
                    'mention_type': 'ticker',
                    'context_text': context,
                    'position': idx
                })
        
        return mentions
    
    def aggregate_mentions(self, all_mentions: List[Dict]) -> Dict[str, Dict]:
        """Aggregate mentions by ticker"""
        result = {}
        
        for mention in all_mentions:
            ticker = mention.get('ticker')
            if not ticker:
                continue
                
            if ticker not in result:
                result[ticker] = {
                    'total_mentions': 0,
                    'contexts': [],
                    'content_ids': set(),
                    'mentions_by_type': defaultdict(int)
                }
            
            result[ticker]['total_mentions'] += 1
            
            context = mention.get('context_text')
            if context:
                result[ticker]['contexts'].append(context)
            
            content_id = mention.get('content_id')
            if content_id:
                result[ticker]['content_ids'].add(content_id)
            # Count mention type (company/ticker/etc.)
            mtype = mention.get('mention_type') or 'unknown'
            result[ticker]['mentions_by_type'][mtype] += 1
        
        # Convert sets to counts
        for ticker, data in result.items():
            data['unique_content_count'] = len(data['content_ids'])
            data['contexts'] = data['contexts'][:100]  # Limit contexts
            del data['content_ids']  # Remove the set
        
        return result

# Keep a backwards-compatible alias for older imports
SimpleStockDetector = StockDetector