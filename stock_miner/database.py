import sqlite3
from typing import List, Dict, Tuple, Any, Set
import pandas as pd
from datetime import datetime, timedelta
import json
from . import config

class DatabaseManager:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._create_tracking_tables()
    
    def _create_tracking_tables(self):
        """Create tables for tracking mentions and analysis results"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Check if tables already exist
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='processed_content'")
        if cursor.fetchone():
            print("Tracking tables already exist")
            conn.close()
            return
        
        # Table for tracking processed content
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS processed_content (
                content_id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id INTEGER,
                comment_id INTEGER,
                content_hash TEXT UNIQUE,
                processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (post_id) REFERENCES posts(id),
                FOREIGN KEY (comment_id) REFERENCES comments(id)
            )
        ''')
        
        # Table for tracking individual mentions
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS company_mentions (
                mention_id INTEGER PRIMARY KEY AUTOINCREMENT,
                content_id INTEGER,
                ticker TEXT,
                mention_type TEXT,  -- 'company_name', 'ticker', or 'both'
                context_text TEXT,
                sentiment_score REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (content_id) REFERENCES processed_content(content_id)
            )
        ''')
        
        # Table for analysis results
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS analysis_results (
                result_id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT,
                total_mentions INTEGER,
                unique_content_count INTEGER,
                sentiment_score REAL,
                positive_count INTEGER,
                negative_count INTEGER,
                neutral_count INTEGER,
                timeframe_start DATE,
                timeframe_end DATE,
                analysis_date DATE DEFAULT CURRENT_DATE,
                UNIQUE(ticker, timeframe_start, timeframe_end)
            )
        ''')
        
        # Create indexes for better performance
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_processed_content_hash ON processed_content(content_hash)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_company_mentions_ticker ON company_mentions(ticker)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_company_mentions_content ON company_mentions(content_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_analysis_ticker_time ON analysis_results(ticker, timeframe_start, timeframe_end)')
        
        conn.commit()
        conn.close()
        print("Created tracking tables in database")

    def _get_connection(self):
        """Return a SQLite connection with sensible defaults."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def get_unprocessed_content(self, since_days: int = None) -> List[Dict]:
        """Get content that hasn't been processed yet"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        query = '''
            SELECT 
                p.id as post_id,
                NULL as comment_id,
                COALESCE(p.title || ' ' || p.content, p.title, p.content) as text,
                p.created_at,
                'post' as content_type
            FROM posts p
            WHERE NOT EXISTS (
                SELECT 1 FROM processed_content pc 
                WHERE pc.post_id = p.id
            )
        '''
        
        if since_days:
            query += f" AND p.created_at >= datetime('now', '-{since_days} days')"
        
        query += '''
            UNION ALL
            
            SELECT 
                c.post_id,
                c.id as comment_id,
                c.content as text,
                c.created_at,
                'comment' as content_type
            FROM comments c
            WHERE NOT EXISTS (
                SELECT 1 FROM processed_content pc 
                WHERE pc.comment_id = c.id
            )
        '''
        
        if since_days:
            query += f" AND c.created_at >= datetime('now', '-{since_days} days')"
        
        try:
            cursor.execute(query)
            results = [dict(row) for row in cursor.fetchall()]
        except sqlite3.OperationalError as e:
            # Likely missing posts/comments tables in a fresh or different DB
            print(f"Warning: Could not query content tables: {e}")
            results = []
        finally:
            conn.close()

        return results
    
    def mark_content_processed(self, content_list: List[Dict]):
        """Mark content as processed"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        for content in content_list:
            import hashlib
            content_hash = hashlib.md5(
                f"{content['post_id']}_{content['comment_id']}_{content['text']}".encode('utf-8')
            ).hexdigest()
            
            cursor.execute('''
                INSERT OR IGNORE INTO processed_content 
                (post_id, comment_id, content_hash) 
                VALUES (?, ?, ?)
            ''', (
                content['post_id'] if content['post_id'] is not None else None,
                content['comment_id'] if content['comment_id'] is not None else None,
                content_hash
            ))
        
        conn.commit()
        conn.close()
    
    def save_mentions(self, mentions: List[Dict]):
        """Save detected mentions to database"""
        if not mentions:
            return
            
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        for mention in mentions:
            try:
                cursor.execute('''
                    INSERT INTO company_mentions 
                    (content_id, ticker, mention_type, context_text, sentiment_score)
                    VALUES (?, ?, ?, ?, ?)
                ''', (
                    mention['content_id'],
                    mention['ticker'],
                    mention['mention_type'],
                    mention['context_text'][:config.CONTEXT_TRUNCATE_LENGTH] if mention['context_text'] else '',
                    mention['sentiment_score']
                ))
            except Exception as e:
                print(f"Error saving mention: {e}")
                continue
        
        conn.commit()
        conn.close()
    
    def save_analysis_result(self, result: Dict):
        """Save analysis result to database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT OR REPLACE INTO analysis_results 
                (ticker, total_mentions, unique_content_count, sentiment_score, 
                 positive_count, negative_count, neutral_count, timeframe_start, timeframe_end)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                result['ticker'],
                result['total_mentions'],
                result['unique_content_count'],
                result['sentiment_score'],
                result['positive_count'],
                result['negative_count'],
                result['neutral_count'],
                result['timeframe_start'],
                result['timeframe_end']
            ))
        except Exception as e:
            print(f"Error saving analysis result: {e}")
        
        conn.commit()
        conn.close()
    
    def get_previous_analysis(self, ticker: str, timeframe_start: str, timeframe_end: str) -> Dict:
        """Get previous analysis for a ticker in a timeframe"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM analysis_results 
            WHERE ticker = ? AND timeframe_start = ? AND timeframe_end = ?
        ''', (ticker, timeframe_start, timeframe_end))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return dict(row)
        return None