#!/usr/bin/env python3
"""
Stock Mention Tracker - Main Entry Point
Tracks company mentions in Reddit posts and comments with sentiment analysis
"""

import sys
import os
from datetime import datetime
import argparse

# Add the current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from stock_miner.analyzer import StockMentionAnalyzer
    from stock_miner.utils import get_database_stats, cleanup_old_data, ensure_config_files
    from stock_miner import config
except ImportError as e:
    print(f"Import error: {e}")
    print("\nMake sure you have the stock_miner package structure:")
    print("Stock_Miner/stock_miner/__init__.py")
    print("Stock_Miner/stock_miner/*.py")
    sys.exit(1)

def main():
    parser = argparse.ArgumentParser(
        description='Stock Mention Tracker - Analyze Reddit for company mentions',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --stats                           # Show database statistics
  python main.py --timeframe 7 30                  # Analyze last 7 and 30 days
  python main.py --timeframe 1 --no-parallel       # Analyze yesterday (single-threaded)
  python main.py --timeframe 30 --processes 4      # Use 4 CPU cores
  python main.py --cleanup 90                      # Cleanup data older than 90 days
        """
    )
    
    parser.add_argument('--db', default=config.SHREDDIT_DB_PATH, 
                       help='Path to SQLite database (default: %(default)s)')
    parser.add_argument('--config', default=config.CONFIG_DIR, help='Path to config directory')
    parser.add_argument('--results', default=config.RESULTS_DIR, help='Path to results directory')
    
    parser.add_argument('--timeframe', type=int, nargs='+', default=[7],
                       help='Timeframes to analyze in days (default: 7 30)')
    
    # Multiprocessing options
    parser.add_argument('--no-parallel', action='store_false', dest='use_parallel',
                       help='Disable parallel processing')
    parser.add_argument('--processes', type=int, default=None,
                       help='Number of processes to use (default: 75%% of CPUs)')
    
    # Data management
    parser.add_argument('--cleanup', type=int, default=config.DEFAULT_CLEANUP_DAYS,
                       help='Cleanup data older than N days (default: %(default)s)')
    
    # Info and debugging
    parser.add_argument('--stats', action='store_true', help='Show database statistics')
    parser.add_argument('--verbose', '-v', action='store_true', help='Verbose output')
    
    args = parser.parse_args()
    
    print("=" * 70)
    print("STOCK MINER - Reddit Stock Mention Analyzer")
    print("=" * 70)
    
    # Ensure directories exist
    os.makedirs(args.config, exist_ok=True)
    os.makedirs(args.results, exist_ok=True)
    
    # Ensure config files exist
    if not ensure_config_files(args.config):
        print("WARNING: Configuration files may be missing. Please check the config directory.")
        print(f"Expected in: {os.path.abspath(args.config)}")
        print("Required files: watchlist.json, positive_words.json, negative_words.json")
    
    # Create analyzer
    try:
        analyzer = StockMentionAnalyzer(
            db_path=args.db,
            config_dir=args.config,
            results_dir=args.results,
            use_multiprocessing=args.use_parallel,
            num_processes=args.processes
        )
    except Exception as e:
        print(f"ERROR: Failed to initialize analyzer: {e}")
        sys.exit(1)
    
    if args.stats:
        # Show database statistics
        print("\n" + "="*70)
        print("DATABASE STATISTICS")
        print("="*70)
        stats = get_database_stats(args.db)
        
        if 'error' in stats:
            print(f"\nERROR: {stats['error']}")
            sys.exit(1)
        
        # Print stats in organized format
        categories = {
            'Database Info': ['database_path', 'posts_date_range', 'latest_analysis_date'],
            'Content Counts': ['posts', 'comments'],
            'Tracking Data': ['processed_content', 'company_mentions', 'analysis_results', 'unique_tickers_mentioned']
        }
        
        for category, fields in categories.items():
            print(f"\n{category}:")
            print("-" * 40)
            for field in fields:
                if field in stats:
                    value = stats[field]
                    if value == 'Never':
                        value = 'No analysis yet'
                    print(f"  {field.replace('_', ' ').title():<25}: {value}")
        
        print("\n" + "="*70)
        return
    
    # Cleanup old data if requested
    if args.cleanup:
        print(f"\nCleaning up data older than {args.cleanup} days...")
        deleted = cleanup_old_data(args.db, args.cleanup)
        if deleted > 0:
            print(f"Deleted {deleted} old analysis records")
        else:
            print("No old data to cleanup")
    
    # Analyze specified timeframes
    print(f"\n" + "="*70)
    print(f"STOCK MENTION ANALYSIS")
    print("="*70)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Database: {args.db}")
    print(f"Timeframes: {args.timeframe} day(s)")
    print(f"Parallel processing: {'Enabled' if args.use_parallel else 'Disabled'}")
    if args.use_parallel and args.processes:
        print(f"Number of processes: {args.processes}")
    print("="*70)
    
    try:
        reports = {}
        
        for days in args.timeframe:
            print(f"\n{'='*70}")
            print(f"ANALYZING LAST {days} DAY(S)")
            print('='*70)
            
            results = analyzer.analyze_timeframe(days)
            if results:
                timeframe_str = f"last_{days}_days"
                report = analyzer.generate_report(results, timeframe_str)
                reports[timeframe_str] = report
            else:
                print(f"No results for {days} day timeframe")
        
    except KeyboardInterrupt:
        print("\n\nAnalysis interrupted by user")
        sys.exit(130)
    except Exception as e:
        print(f"\nERROR during analysis: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    if reports:
        print("\n" + "="*70)
        print("ANALYSIS COMPLETE - SUMMARY")
        print("="*70)
        
        overall_stats = {
            'total_companies': 0,
            'total_mentions': 0,
            'timeframes_analyzed': len(reports)
        }
        
        for timeframe, report in reports.items():
            if report:
                metadata = report.get('metadata', {})
                overall_stats['total_companies'] += metadata.get('total_companies_analyzed', 0)
                overall_stats['total_mentions'] += metadata.get('total_mentions', 0)
                
                print(f"\n{timeframe.replace('_', ' ').title()}:")
                print(f"  Companies: {metadata.get('total_companies_analyzed', 0)}")
                print(f"  Mentions: {metadata.get('total_mentions', 0)}")
                print(f"  Avg Sentiment: {metadata.get('average_sentiment', 0):.3f}")
        
        print(f"\nOverall:")
        print(f"  Timeframes analyzed: {overall_stats['timeframes_analyzed']}")
        print(f"  Total companies mentioned: {overall_stats['total_companies']}")
        print(f"  Total mentions: {overall_stats['total_mentions']}")
        
        print(f"\nResults saved to: {os.path.abspath(args.results)}")
    else:
        print("\nNo data analyzed. Either no new content or no mentions found.")
    
    print("\n" + "="*70)

if __name__ == "__main__":
    main()