import json
from datetime import datetime, timedelta
from typing import List, Dict, Tuple
import pandas as pd
from tqdm import tqdm
import os
import multiprocessing

from .database import DatabaseManager
from .sentiment import SentimentAnalyzer
from .parallel import ParallelProcessor, JoblibParallelProcessor
from . import config

class StockMentionAnalyzer:
    def __init__(self, db_path: str, config_dir: str, results_dir: str = 'results', 
                 use_multiprocessing: bool = True, num_processes: int = None):
        self.db_manager = DatabaseManager(db_path)
        from .detector import StockDetector
        self.detector = StockDetector(f"{config_dir}/watchlist.json")
        self.sentiment_analyzer = SentimentAnalyzer(
            f"{config_dir}/positive_words.json",
            f"{config_dir}/negative_words.json"
        )
        self.results_dir = results_dir
        os.makedirs(results_dir, exist_ok=True)
        
        # Initialize parallel processor if enabled
        self.use_multiprocessing = use_multiprocessing
        if use_multiprocessing:
            try:
                # Try joblib first (better memory management)
                self.parallel_processor = JoblibParallelProcessor(
                    self.detector, 
                    self.sentiment_analyzer,
                    num_jobs=num_processes
                )
                self.processor_type = 'joblib'
            except ImportError:
                # Fall back to multiprocessing
                self.parallel_processor = ParallelProcessor(
                    self.detector,
                    self.sentiment_analyzer,
                    num_processes=num_processes
                )
                self.processor_type = 'multiprocessing'
            print(f"Using {self.processor_type} parallel processing")
        else:
            self.parallel_processor = None
            print("Using single-threaded processing")
        
        print(f"Initialized analyzer with {len(self.detector.ticker_to_company)} companies in watchlist")
    
    def _process_content_serial(self, content_items: List[Dict]) -> Tuple[List[Dict], List[Dict]]:
        """Process content items serially (single-threaded)"""
        all_mentions = []
        processed_content = []
        
        for content in tqdm(content_items, desc="Processing content"):
            try:
                content_text = content['text']
                if not content_text or len(content_text.strip()) < config.MIN_TEXT_LENGTH:
                    continue
                    
                # Generate content hash for tracking
                import hashlib
                content_hash = hashlib.md5(
                    f"{content['post_id']}_{content['comment_id']}_{content_text}".encode('utf-8')
                ).hexdigest()
                
                # Detect mentions
                mentions = self.detector.detect_mentions(content_text, content_hash)
                
                # Analyze sentiment for each mention
                for mention in mentions:
                    sentiment = self.sentiment_analyzer.analyze_text(mention['context_text'])
                    mention['sentiment_score'] = sentiment['score']
                    mention['content_id'] = content_hash
                    all_mentions.append(mention)
                
                # Mark as processed
                processed_content.append({
                    'post_id': content['post_id'],
                    'comment_id': content['comment_id'],
                    'text': content_text,
                    'hash': content_hash
                })
                
            except Exception as e:
                print(f"Error processing content: {str(e)[:100]}")
                continue
        
        return all_mentions, processed_content
    
    def _process_content_parallel(self, content_items: List[Dict]) -> Tuple[List[Dict], List[Dict]]:
        """Process content items in parallel"""
        if self.parallel_processor is None:
            return self._process_content_serial(content_items)
        
        if self.processor_type == 'joblib':
            return self.parallel_processor.process_with_joblib(content_items, batch_size=config.BATCH_SIZE)
        else:
            return self.parallel_processor.process_content_parallel(content_items, chunk_size=50)
    
    def analyze_timeframe(self, timeframe_days: int = 7, 
                         use_cache: bool = True) -> List[Dict]:
        """Analyze mentions for a specific timeframe"""
        # Calculate timeframe
        end_date = datetime.now()
        start_date = end_date - timedelta(days=timeframe_days)
        
        timeframe_str = f"{start_date.strftime('%Y-%m-%d')}_{end_date.strftime('%Y-%m-%d')}"
        print(f"\n{'='*70}")
        print(f"Analyzing timeframe: {timeframe_str} ({timeframe_days} days)")
        print('='*70)
        
        # Get unprocessed content from timeframe
        unprocessed = self.db_manager.get_unprocessed_content(timeframe_days)
        
        if not unprocessed:
            print("No new content to process in this timeframe")
            
            # If using cache, return cached results
            if use_cache:
                print("Checking for cached results...")
                cached_results = self._get_cached_results(timeframe_days)
                if cached_results:
                    print(f"Returning {len(cached_results)} cached results")
                    return cached_results
            return []
        
        print(f"Found {len(unprocessed)} new content items to process")
        
        # Process content (parallel or serial)
        start_time = datetime.now()
        
        if self.use_multiprocessing and len(unprocessed) > 100:
            print("Using parallel processing for large batch...")
            all_mentions, processed_content = self._process_content_parallel(unprocessed)
        else:
            print("Using serial processing...")
            all_mentions, processed_content = self._process_content_serial(unprocessed)
        
        processing_time = (datetime.now() - start_time).total_seconds()
        print(f"Content processing completed in {processing_time:.2f} seconds")
        
        # Save processed content and mentions
        if processed_content:
            print(f"Marking {len(processed_content)} items as processed...")
            save_start = datetime.now()
            self.db_manager.mark_content_processed(processed_content)
            print(f"Database update completed in {(datetime.now() - save_start).total_seconds():.2f} seconds")
        
        if all_mentions:
            print(f"Saving {len(all_mentions)} mentions to database...")
            save_start = datetime.now()
            self.db_manager.save_mentions(all_mentions)
            print(f"Mentions saved in {(datetime.now() - save_start).total_seconds():.2f} seconds")
        else:
            print("No mentions found in this timeframe")
            return []
        
        # Aggregate results
        print("Aggregating results by ticker...")
        aggregate_start = datetime.now()
        aggregated = self.detector.aggregate_mentions(all_mentions)
        print(f"Aggregation completed in {(datetime.now() - aggregate_start).total_seconds():.2f} seconds")
        
        # Analyze sentiment for each ticker
        results = []
        print(f"Analyzing sentiment for {len(aggregated)} tickers...")
        
        for ticker, data in aggregated.items():
            sentiment_start = datetime.now()
            sentiment_analysis = self.sentiment_analyzer.analyze_contexts(data['contexts'])
            
            result = {
                'ticker': ticker,
                'company': self.detector.ticker_to_company.get(ticker, ticker),
                'total_mentions': data['total_mentions'],
                'unique_content_count': data['unique_content_count'],
                'sentiment_score': sentiment_analysis['sentiment_score'],
                'positive_count': sentiment_analysis['positive_contexts'],
                'negative_count': sentiment_analysis['negative_contexts'],
                'neutral_count': sentiment_analysis['neutral_contexts'],
                'timeframe_start': start_date.strftime('%Y-%m-%d'),
                'timeframe_end': end_date.strftime('%Y-%m-%d'),
                'analysis_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'mentions_by_type': dict(data['mentions_by_type']),
                'sentiment_range_min': sentiment_analysis['score_range'][0],
                'sentiment_range_max': sentiment_analysis['score_range'][1],
                'processing_time_seconds': processing_time
            }
            
            # Save to database
            self.db_manager.save_analysis_result(result)
            results.append(result)
        
        total_time = (datetime.now() - start_time).total_seconds()
        print(f"\nTimeframe analysis completed in {total_time:.2f} seconds")
        print(f"Found mentions for {len(results)} companies")
        
        return results
    
    def _get_cached_results(self, timeframe_days: int) -> List[Dict]:
        """Get results from previous analysis"""
        end_date = datetime.now()
        start_date = end_date - timedelta(days=timeframe_days)
        
        conn = self.db_manager._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM analysis_results 
            WHERE timeframe_start = ? AND timeframe_end = ?
            ORDER BY total_mentions DESC
        ''', (start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d')))
        
        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(zip(columns, row)) for row in rows]
    
    def analyze_multiple_timeframes(self, timeframes: List[int] = [1, 7, 30],
                                   use_cache: bool = True):
        """Analyze multiple timeframes with optional parallel processing"""
        all_reports = {}
        
        for days in timeframes:
            print(f"\n{'='*70}")
            print(f"ANALYZING LAST {days} DAY(S)")
            print('='*70)
            
            results = self.analyze_timeframe(days, use_cache=use_cache)
            if results:
                timeframe_str = f"last_{days}_days"
                report = self.generate_report(results, timeframe_str)
                all_reports[timeframe_str] = report
            else:
                print(f"No results for {days} day timeframe")
        
        return all_reports
    
    def generate_report(self, results: List[Dict], timeframe_str: str = None):
        """Generate JSON report from analysis results"""
        if not results:
            print("No results to report")
            return None
        
        if not timeframe_str:
            timeframe_str = f"{results[0]['timeframe_start']}_{results[0]['timeframe_end']}"
        
        # Sort by total mentions
        sorted_results = sorted(results, key=lambda x: x['total_mentions'], reverse=True)
        
        # Calculate summary statistics
        total_mentions = sum(r['total_mentions'] for r in results)
        avg_sentiment = sum(r['sentiment_score'] for r in results) / len(results) if results else 0
        
        report = {
            'metadata': {
                'generated_at': datetime.now().isoformat(),
                'timeframe': timeframe_str,
                'total_companies_analyzed': len(results),
                'total_mentions': total_mentions,
                'average_sentiment': round(avg_sentiment, 3),
                'database_path': self.db_manager.db_path,
                'processing_mode': self.processor_type if self.use_multiprocessing else 'serial'
            },
            'results': sorted_results,
            'summary': {
                'most_mentioned': sorted_results[0] if sorted_results else {},
                'most_positive': max(results, key=lambda x: x['sentiment_score']) if results else {},
                'most_negative': min(results, key=lambda x: x['sentiment_score']) if results else {},
                'top_10_by_mentions': sorted_results[:10] if len(sorted_results) >= 10 else sorted_results
            }
        }
        
        # Save report
        filename = f"{self.results_dir}/stock_mentions_{timeframe_str}.json"
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        print(f"\nReport saved to {filename}")
        
        # Also save CSV version
        df = pd.DataFrame(results)
        csv_filename = f"{self.results_dir}/stock_mentions_{timeframe_str}.csv"
        df.to_csv(csv_filename, index=False, encoding='utf-8')
        print(f"CSV saved to {csv_filename}")
        
        # Print quick summary
        self._print_quick_summary(report)
        
        return report
    
    def _print_quick_summary(self, report: Dict):
        """Print a quick summary of the report"""
        print("\n" + "="*60)
        print("QUICK SUMMARY")
        print("="*60)
        
        metadata = report.get('metadata', {})
        print(f"Timeframe: {metadata.get('timeframe', 'N/A')}")
        print(f"Companies analyzed: {metadata.get('total_companies_analyzed', 0)}")
        print(f"Total mentions: {metadata.get('total_mentions', 0)}")
        print(f"Average sentiment: {metadata.get('average_sentiment', 0):.3f}")
        
        summary = report.get('summary', {})
        if summary.get('most_mentioned'):
            most = summary['most_mentioned']
            print(f"\nMost mentioned:")
            print(f"  {most.get('ticker', 'N/A')} ({most.get('company', 'Unknown')})")
            print(f"  Mentions: {most.get('total_mentions', 0)}")
            print(f"  Sentiment: {most.get('sentiment_score', 0):.3f}")
        
        if summary.get('most_positive'):
            positive = summary['most_positive']
            print(f"\nMost positive:")
            print(f"  {positive.get('ticker', 'N/A')}: {positive.get('sentiment_score', 0):.3f}")
        
        print("="*60)