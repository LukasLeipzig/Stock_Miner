"""
Configuration module for Stock Miner
Centralizes all configuration settings, magic numbers, and environment variables.
Reads from environment variables with sensible defaults.
"""

import os
from pathlib import Path

# ============================================================================
# ENVIRONMENT SETUP
# ============================================================================

# Detect if running from development or production
PROJECT_ROOT = Path(__file__).parent.parent
PARENT_ROOT = PROJECT_ROOT.parent  # Scraper folder (parent of Stock_Miner)
IS_DEV = os.getenv('STOCK_MINER_ENV', 'development') == 'development'

# ============================================================================
# DATABASE CONFIGURATION
# ============================================================================

# Database path - use environment variable or default to project data folder
DATABASE_PATH = os.getenv(
    'STOCK_MINER_DB_PATH',
    str(PROJECT_ROOT / 'data' / 'stock_miner.db')
)

# Shreddit database path - defaults to ../Shreddit/data.db (relative to Stock_Miner)
SHREDDIT_DB_PATH = os.getenv(
    'SHREDDIT_DB_PATH',
    str(PARENT_ROOT / 'Shreddit' / 'data.db')
)

# ============================================================================
# DIRECTORY CONFIGURATION
# ============================================================================

CONFIG_DIR = os.getenv('STOCK_MINER_CONFIG_DIR', str(PROJECT_ROOT / 'config'))
RESULTS_DIR = os.getenv('STOCK_MINER_RESULTS_DIR', str(PROJECT_ROOT / 'results'))
DATA_DIR = os.getenv('STOCK_MINER_DATA_DIR', str(PROJECT_ROOT / 'data'))

# Ensure directories exist
os.makedirs(CONFIG_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

# Configuration file paths
WATCHLIST_FILE = os.path.join(CONFIG_DIR, 'watchlist.json')
POSITIVE_WORDS_FILE = os.path.join(CONFIG_DIR, 'positive_words.json')
NEGATIVE_WORDS_FILE = os.path.join(CONFIG_DIR, 'negative_words.json')

# ============================================================================
# PROCESSING CONFIGURATION
# ============================================================================

# Text processing
MIN_TEXT_LENGTH = int(os.getenv('STOCK_MINER_MIN_TEXT_LENGTH', '10'))
CONTEXT_WINDOW = int(os.getenv('STOCK_MINER_CONTEXT_WINDOW', '50'))  # characters before/after mention

# Parallel processing
USE_MULTIPROCESSING = os.getenv('STOCK_MINER_USE_MULTIPROCESSING', 'true').lower() == 'true'
NUM_PROCESSES = int(os.getenv('STOCK_MINER_NUM_PROCESSES', '0'))  # 0 = auto (75% of CPUs)
BATCH_SIZE = int(os.getenv('STOCK_MINER_BATCH_SIZE', '50'))  # items per batch in parallel processing
JOBLIB_BACKEND = os.getenv('STOCK_MINER_JOBLIB_BACKEND', 'loky')  # 'loky', 'threading', 'multiprocessing'

# ============================================================================
# DATA MANAGEMENT CONFIGURATION
# ============================================================================

# Cleanup
DEFAULT_CLEANUP_DAYS = int(os.getenv('STOCK_MINER_DEFAULT_CLEANUP_DAYS', '60'))

# Database context limiting
MAX_CONTEXTS_STORED = int(os.getenv('STOCK_MINER_MAX_CONTEXTS_STORED', '100'))
CONTEXT_TRUNCATE_LENGTH = int(os.getenv('STOCK_MINER_CONTEXT_TRUNCATE_LENGTH', '500'))

# ============================================================================
# ANALYSIS CONFIGURATION
# ============================================================================

# Default timeframes to analyze (if not specified)
DEFAULT_TIMEFRAMES = list(map(int, os.getenv('STOCK_MINER_DEFAULT_TIMEFRAMES', '7,30').split(',')))

# Sentiment analysis
SENTIMENT_NEUTRAL_THRESHOLD = float(os.getenv('STOCK_MINER_SENTIMENT_NEUTRAL_THRESHOLD', '0.05'))
# Specific positive/negative thresholds (configurable)
SENTIMENT_POSITIVE_THRESHOLD = float(os.getenv('STOCK_MINER_SENTIMENT_POSITIVE_THRESHOLD', '0.2'))
SENTIMENT_NEGATIVE_THRESHOLD = float(os.getenv('STOCK_MINER_SENTIMENT_NEGATIVE_THRESHOLD', '-0.2'))

# Negation/Modifier handling
NEGATION_WINDOW = int(os.getenv('STOCK_MINER_NEGATION_WINDOW', '3'))  # words to look back for negators

# Intensifiers and diminishers (multiplier values)
INTENSIFIERS = {
    'very': 1.5, 'extremely': 1.8, 'really': 1.4, 'so': 1.3, 'absolutely': 1.6,
    'definitely': 1.4, 'strongly': 1.5
}

DIMINISHERS = {
    'slightly': 0.6, 'somewhat': 0.7, 'kind': 0.7, 'rather': 0.8, 'fairly': 0.8
}

# Emoji sentiment mapping (small set, extend as needed)
EMOJI_SENTIMENT = {
    '🚀': 0.8,
    '💎': 0.6,
    '📈': 0.6,
    '📉': -0.6,
    '💀': -0.7,
    '🔥': 0.4,
}

# Confidence scaling: number of sentiment words to reach full confidence
CONFIDENCE_WORDS_SCALE = int(os.getenv('STOCK_MINER_CONFIDENCE_WORDS_SCALE', '5'))

# Default sentiment word lists (used if config files don't exist)
DEFAULT_POSITIVE_WORDS = [
    "bullish", "boom", "rocket", "skyrocket", "moon", "surge", "rally",
    "breakout", "growth", "profit", "beat", "outperform", "buy", "strong buy",
    "accumulate", "recommend", "innovative", "dominant", "undervalued",
    "potential", "opportunity", "recovery", "dividend", "efficient",
    "sustainable", "partnership", "approval", "breakthrough", "competitive",
    "scalable", "demand", "quality", "safe", "record", "accelerate", "win"
]

DEFAULT_NEGATIVE_WORDS = [
    "bearish", "crash", "plunge", "tank", "collapse", "decline", "fall",
    "loss", "fail", "miss", "underperform", "sell", "strong sell", "short",
    "overvalued", "risk", "uncertainty", "volatile", "debt", "bankrupt",
    "layoff", "delay", "recall", "investigation", "lawsuit", "fine",
    "competition", "threat", "recession", "inflation", "shortage",
    "concern", "doubt", "overhyped", "bubble", "fraud", "scandal",
    "error", "outdated", "expensive", "burn", "dilution", "warning",
    "negative", "disappoint"
]

# ============================================================================
# NLTK CONFIGURATION
# ============================================================================

# NLTK data directory - useful for containerized environments
NLTK_DATA_PATH = os.getenv('NLTK_DATA', None)

# ============================================================================
# LOGGING CONFIGURATION
# ============================================================================

VERBOSE = os.getenv('STOCK_MINER_VERBOSE', 'false').lower() == 'true'
LOG_LEVEL = os.getenv('STOCK_MINER_LOG_LEVEL', 'INFO')

# ============================================================================
# VALIDATION
# ============================================================================

def validate_config():
    """Validate configuration settings"""
    errors = []
    
    # Check required paths exist or can be created
    try:
        Path(CONFIG_DIR).mkdir(parents=True, exist_ok=True)
        Path(RESULTS_DIR).mkdir(parents=True, exist_ok=True)
        Path(DATA_DIR).mkdir(parents=True, exist_ok=True)
    except Exception as e:
        errors.append(f"Cannot create required directories: {e}")
    
    # Check required config files
    if not os.path.exists(WATCHLIST_FILE):
        errors.append(f"Watchlist file not found: {WATCHLIST_FILE}")
    
    # Validate numeric configs
    if MIN_TEXT_LENGTH < 1:
        errors.append("MIN_TEXT_LENGTH must be >= 1")
    
    if CONTEXT_WINDOW < 0:
        errors.append("CONTEXT_WINDOW must be >= 0")
    
    if NUM_PROCESSES < 0:
        errors.append("NUM_PROCESSES must be >= 0")
    
    if DEFAULT_CLEANUP_DAYS < 1:
        errors.append("DEFAULT_CLEANUP_DAYS must be >= 1")
    
    return errors


if __name__ == "__main__":
    """Print current configuration for debugging"""
    print("Stock Miner Configuration")
    print("=" * 70)
    print(f"Environment: {'Development' if IS_DEV else 'Production'}")
    print(f"Project Root: {PROJECT_ROOT}")
    print()
    print("Paths:")
    print(f"  CONFIG_DIR: {CONFIG_DIR}")
    print(f"  RESULTS_DIR: {RESULTS_DIR}")
    print(f"  DATA_DIR: {DATA_DIR}")
    print(f"  DATABASE_PATH: {DATABASE_PATH}")
    print()
    print("Processing:")
    print(f"  USE_MULTIPROCESSING: {USE_MULTIPROCESSING}")
    print(f"  NUM_PROCESSES: {NUM_PROCESSES}")
    print(f"  BATCH_SIZE: {BATCH_SIZE}")
    print()
    print("Configuration Validation:")
    validation_errors = validate_config()
    if validation_errors:
        print("  ⚠ ERRORS FOUND:")
        for error in validation_errors:
            print(f"    - {error}")
    else:
        print("  ✓ All checks passed")
