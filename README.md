
# Stock Miner

Stock Miner is a Python project that analyzes Reddit posts and comments from a SQLite database (`data.db`) to detect mentions of stock companies and tickers. It uses a watchlist (`Gesamtwatchlist.json`) and pattern matching to identify and count company/ticker mentions, including unknown tickers.

## Features
- Scans posts (`title`, `content`) and comments (`content`) from `data.db`
- Matches company names and tickers from `Gesamtwatchlist.json`
- Detects unknown tickers (at least two consecutive uppercase letters not resembling a normal word)
- Outputs a list of mentioned companies/tickers and a count of ticker mentions
- Results are saved to `company_mentions.json` and `unknown_ticker_mentions.json`

## Usage
1. Place your `data.db` and `Gesamtwatchlist.json` in the appropriate folders (adjust paths in `main.py` if needed).
2. Install requirements:
	```sh
	pip install -r requirements.txt
	```
3. Run the main script:
	```sh
	python main.py
	```
4. View the output in the console or in the generated JSON files.

## Project Structure
- `main.py`: Entry point for analysis
- `stock_detector/`: Core logic for detection and parsing
- `Gesamtwatchlist.json`: Company/ticker reference list
- `data.db`: SQLite database with Reddit data

## Requirements
- Python 3.8+
- pandas

## Output
- `company_mentions.json`: Dictionary of company tickers and their mention counts
- `unknown_ticker_mentions.json`: Dictionary of detected unknown tickers and their mention counts
