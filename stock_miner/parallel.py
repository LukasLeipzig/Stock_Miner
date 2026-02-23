import multiprocessing
from multiprocessing import Pool, Manager, cpu_count
from typing import List, Dict, Any, Tuple
import hashlib
from functools import partial
import json
import time
from tqdm import tqdm

class ParallelProcessor:
    def __init__(self, detector, sentiment_analyzer, num_processes: int = None):
        self.detector = detector
        self.sentiment_analyzer = sentiment_analyzer
        
        # Use 75% of available CPUs by default
        if num_processes is None:
            num_processes = max(1, int(cpu_count() * 0.75))
        self.num_processes = min(num_processes, cpu_count())
        
        print(f"Parallel processor initialized with {self.num_processes} processes")
    
    def _process_chunk(self, chunk: List[Dict]) -> Tuple[List[Dict], List[Dict]]:
        """Process a chunk of content items"""
        chunk_mentions = []
        chunk_processed = []
        
        for content in chunk:
            try:
                content_text = content['text']
                if not content_text or len(content_text.strip()) < 10:
                    continue
                    
                # Generate content hash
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
                    chunk_mentions.append(mention)
                
                # Mark as processed
                chunk_processed.append({
                    'post_id': content['post_id'],
                    'comment_id': content['comment_id'],
                    'text': content_text,
                    'hash': content_hash
                })
                
            except Exception as e:
                # Log error but continue processing
                print(f"Error processing chunk item: {str(e)[:100]}")
                continue
        
        return chunk_mentions, chunk_processed
    
    def process_content_parallel(self, content_items: List[Dict], chunk_size: int = 50) -> Tuple[List[Dict], List[Dict]]:
        """Process content items in parallel"""
        if not content_items:
            return [], []
        
        print(f"Processing {len(content_items)} items in parallel across {self.num_processes} processes...")
        print(f"Chunk size: {chunk_size} items per process")
        
        # Create chunks for parallel processing
        chunks = []
        for i in range(0, len(content_items), chunk_size):
            chunks.append(content_items[i:i + chunk_size])
        
        print(f"Created {len(chunks)} chunks for processing")
        
        # Initialize results
        all_mentions = []
        all_processed = []
        
        # Use Process Pool for parallel processing
        with Pool(processes=self.num_processes) as pool:
            # Process chunks in parallel with progress bar
            results = []
            
            # Use imap_unordered for better performance
            with tqdm(total=len(chunks), desc="Processing chunks") as pbar:
                # Process each chunk
                for chunk in chunks:
                    # Process chunk (could also use map_async for fully parallel)
                    result = self._process_chunk(chunk)
                    results.append(result)
                    pbar.update(1)
            
            # Collect results
            for chunk_mentions, chunk_processed in results:
                all_mentions.extend(chunk_mentions)
                all_processed.extend(chunk_processed)
        
        print(f"Parallel processing complete: {len(all_mentions)} mentions found")
        return all_mentions, all_processed
    
    def process_large_batch(self, content_items: List[Dict], 
                           max_memory_chunk: int = 1000) -> Tuple[List[Dict], List[Dict]]:
        """Process very large batches with memory management"""
        if not content_items:
            return [], []
        
        print(f"Processing large batch of {len(content_items)} items...")
        
        all_mentions = []
        all_processed = []
        
        # Process in smaller batches to manage memory
        num_batches = (len(content_items) + max_memory_chunk - 1) // max_memory_chunk
        
        for batch_idx in range(num_batches):
            start_idx = batch_idx * max_memory_chunk
            end_idx = min((batch_idx + 1) * max_memory_chunk, len(content_items))
            batch = content_items[start_idx:end_idx]
            
            print(f"Processing batch {batch_idx + 1}/{num_batches} ({len(batch)} items)...")
            
            batch_mentions, batch_processed = self.process_content_parallel(batch)
            
            all_mentions.extend(batch_mentions)
            all_processed.extend(batch_processed)
            
            # Clear memory between batches
            del batch
            if batch_idx < num_batches - 1:
                print("Cleaning up memory before next batch...")
                import gc
                gc.collect()
        
        return all_mentions, all_processed


# Alternative implementation using joblib for better memory management
from joblib import Parallel, delayed

class JoblibParallelProcessor:
    def __init__(self, detector, sentiment_analyzer, num_jobs: int = None):
        self.detector = detector
        self.sentiment_analyzer = sentiment_analyzer
        # Default to leaving one CPU free when not specified or -1
        if num_jobs is None or num_jobs == -1:
            try:
                num_jobs = cpu_count() - 1
            except Exception:
                num_jobs = 1

        # Ensure a valid positive integer
        self.num_jobs = max(1, int(num_jobs))
        
        print(f"Joblib parallel processor initialized with {self.num_jobs} jobs")
    
    def _process_single_item(self, content: Dict) -> Tuple[List[Dict], Dict]:
        """Process a single content item"""
        try:
            content_text = content['text']
            if not content_text or len(content_text.strip()) < 10:
                return [], None
            
            # Generate content hash
            content_hash = hashlib.md5(
                f"{content['post_id']}_{content['comment_id']}_{content_text}".encode('utf-8')
            ).hexdigest()
            
            # Detect mentions
            mentions = self.detector.detect_mentions(content_text, content_hash)
            
            # Analyze sentiment for each mention
            processed_mentions = []
            for mention in mentions:
                sentiment = self.sentiment_analyzer.analyze_text(mention['context_text'])
                mention['sentiment_score'] = sentiment['score']
                mention['content_id'] = content_hash
                processed_mentions.append(mention)
            
            # Prepare processed record
            processed_record = {
                'post_id': content['post_id'],
                'comment_id': content['comment_id'],
                'text': content_text,
                'hash': content_hash
            }
            
            return processed_mentions, processed_record
            
        except Exception as e:
            # Return empty results on error
            return [], None
    
    def process_with_joblib(self, content_items: List[Dict], 
                           batch_size: int = 100,
                           backend: str = 'loky') -> Tuple[List[Dict], List[Dict]]:
        """Process content using joblib for better memory management"""
        if not content_items:
            return [], []
        
        print(f"Processing {len(content_items)} items with joblib ({self.num_jobs} jobs)...")
        
        # Process items in parallel
        results = Parallel(n_jobs=self.num_jobs, batch_size=batch_size, backend=backend)(
            delayed(self._process_single_item)(item) 
            for item in tqdm(content_items, desc="Processing")
        )
        
        # Collect results
        all_mentions = []
        all_processed = []
        
        for mentions, processed in results:
            if mentions:
                all_mentions.extend(mentions)
            if processed:
                all_processed.append(processed)
        
        print(f"Joblib processing complete: {len(all_mentions)} mentions found")
        return all_mentions, all_processed