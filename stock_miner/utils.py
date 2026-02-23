import json
import sqlite3
from datetime import datetime, timedelta
from typing import List, Dict
import pandas as pd
import os
from . import config

def ensure_config_files(config_dir: str):
    """Ensure config files exist, create defaults if missing"""
    os.makedirs(config_dir, exist_ok=True)
    
    # Check for watchlist
    watchlist_path = os.path.join(config_dir, 'watchlist.json')
    if not os.path.exists(watchlist_path):
        print(f"WARNING: watchlist.json not found in {config_dir}")
        print("Please add your watchlist file with 5000 companies")
        return False
    
    # Check for sentiment dictionaries
    positive_path = os.path.join(config_dir, 'positive_words.json')
    negative_path = os.path.join(config_dir, 'negative_words.json')
    
    if not os.path.exists(positive_path):
        print(f"Creating default positive_words.json...")
        with open(positive_path, 'w', encoding='utf-8') as f:
            json.dump(config.DEFAULT_POSITIVE_WORDS, f, indent=2)
    
    if not os.path.exists(negative_path):
        print(f"Creating default negative_words.json...")
        with open(negative_path, 'w', encoding='utf-8') as f:
            json.dump(config.DEFAULT_NEGATIVE_WORDS, f, indent=2)
    
    return True

def export_to_json(data: List[Dict], filename: str):
    """Export data to JSON file"""
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def get_database_stats(db_path: str) -> Dict:
    """Get statistics about the database"""
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        stats = {
            'database_path': db_path,
            'posts': cursor.execute('SELECT COUNT(*) FROM posts').fetchone()[0],
            'comments': cursor.execute('SELECT COUNT(*) FROM comments').fetchone()[0],
        }
        
        # Check if tracking tables exist
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='processed_content'")
        if cursor.fetchone():
            stats['processed_content'] = cursor.execute('SELECT COUNT(*) FROM processed_content').fetchone()[0]
            stats['company_mentions'] = cursor.execute('SELECT COUNT(*) FROM company_mentions').fetchone()[0]
            stats['analysis_results'] = cursor.execute('SELECT COUNT(*) FROM analysis_results').fetchone()[0]
            stats['unique_tickers_mentioned'] = cursor.execute('SELECT COUNT(DISTINCT ticker) FROM company_mentions').fetchone()[0]
            
            # Get latest analysis date
            cursor.execute('SELECT MAX(analysis_date) FROM analysis_results')
            latest_date = cursor.fetchone()[0]
            stats['latest_analysis_date'] = latest_date or 'Never'
        else:
            stats['tracking_tables'] = 'Not created yet'
        
        # Get date range of posts
        cursor.execute('SELECT MIN(created_at), MAX(created_at) FROM posts')
        min_date, max_date = cursor.fetchone()
        stats['posts_date_range'] = f"{min_date or 'N/A'} to {max_date or 'N/A'}"
        
        conn.close()
        return stats
    except Exception as e:
        return {'error': str(e), 'database_path': db_path}

def cleanup_old_data(db_path: str, days_to_keep: int = 180):
    """Cleanup old processed data"""
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        cutoff_date = (datetime.now() - timedelta(days=days_to_keep)).strftime('%Y-%m-%d')
        
        # Delete old analysis results
        cursor.execute('''
            DELETE FROM analysis_results 
            WHERE analysis_date < ?
        ''', (cutoff_date,))
        
        deleted_rows = cursor.rowcount
        
        # Also cleanup old processed content mentions
        cursor.execute('''
            DELETE FROM company_mentions 
            WHERE created_at < ?
        ''', (cutoff_date,))
        
        deleted_mentions = cursor.rowcount
        
        conn.commit()
        conn.close()
        
        return deleted_rows + deleted_mentions
    except Exception as e:
        print(f"Error during cleanup: {e}")
        return 0