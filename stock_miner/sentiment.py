import json
import re
from typing import List, Dict, Tuple, Set
from collections import Counter
import nltk
from nltk.tokenize import word_tokenize
from nltk.corpus import stopwords
from . import config

# Download NLTK data (run once)
try:
    nltk.data.find('tokenizers/punkt')
    nltk.data.find('corpora/stopwords')
except LookupError:
    print("Downloading NLTK data...")
    nltk.download('punkt', quiet=True)
    nltk.download('stopwords', quiet=True)
    print("NLTK data downloaded successfully")

class SentimentAnalyzer:
    def __init__(self, positive_words_path: str, negative_words_path: str):
        self.positive_words = self._load_word_list(positive_words_path)
        self.negative_words = self._load_word_list(negative_words_path)
        # Load stopwords with a safe fallback if NLTK data is unavailable
        try:
            self.stop_words = set(stopwords.words('english'))
        except Exception:
            # Minimal fallback stopword set
            self.stop_words = {
                'the', 'and', 'is', 'in', 'it', 'of', 'to', 'a', 'for', 'on', 'that',
                'this', 'with', 'as', 'are', 'was', 'be', 'by', 'an'
            }

        # Add financial/business stopwords
        additional_stopwords = {'said', 'says', 'like', 'just', 'get', 'got', 'going',
                               'one', 'would', 'could', 'also', 'may', 'might', 'even'}
        self.stop_words.update(additional_stopwords)
        
        print(f"Loaded {len(self.positive_words)} positive words and {len(self.negative_words)} negative words")
    
    def _load_word_list(self, filepath: str) -> Set[str]:
        """Load word list from JSON file"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                words = json.load(f)
            return set(word.lower() for word in words)
        except FileNotFoundError:
            print(f"Warning: Word list not found at {filepath}, using empty set")
            return set()
        except json.JSONDecodeError as e:
            print(f"Warning: Invalid JSON in {filepath}: {e}, using empty set")
            return set()
    
    def analyze_text(self, text: str) -> Dict:
        """Analyze sentiment of a text"""
        if not text or len(text.strip()) < 1:
            return {
                'score': 0,
                'positive_count': 0,
                'negative_count': 0,
                'label': 'neutral',
                'total_words': 0,
                'sentiment_words_found': 0,
                'confidence': 0.0
            }

        try:
            # Allow NLTK data path override
            if getattr(config, 'NLTK_DATA_PATH', None):
                try:
                    nltk.data.path.append(config.NLTK_DATA_PATH)
                except Exception:
                    pass

            text_lower = text.lower()

            # Emoji-based sentiment (fast path)
            sentiment_sum = 0.0
            sentiment_count = 0
            for emoji, val in getattr(config, 'EMOJI_SENTIMENT', {}).items():
                if emoji in text:
                    cnt = text.count(emoji)
                    sentiment_sum += val * cnt
                    sentiment_count += cnt

            # Tokenize text
            try:
                tokens = word_tokenize(text_lower)
            except Exception:
                tokens = re.findall(r"[a-zA-Z0-9']+", text_lower)

            # Prepare negators and modifier maps
            negators = {"not", "no", "never", "without", "lack", "none", "neither", "nor", "n't"}
            negation_window = getattr(config, 'NEGATION_WINDOW', 3)
            intensifiers = getattr(config, 'INTENSIFIERS', {})
            diminishers = getattr(config, 'DIMINISHERS', {})

            # Filter tokens: keep words and contractions, but preserve negators
            words = [w for w in tokens if re.match(r"[a-zA-Z0-9']+", w) and (w not in self.stop_words or w in negators)]

            final_pos = 0
            final_neg = 0

            # Iterate tokens and compute sentiment per occurrence
            for i, w in enumerate(words):
                if w in self.positive_words or w in self.negative_words:
                    base = 1.0 if w in self.positive_words else -1.0

                    # Check for negation in preceding window
                    window_start = max(0, i - negation_window)
                    window = words[window_start:i]
                    if any(ng in window for ng in negators):
                        base *= -1.0

                    # Check for modifier immediately before the word
                    multiplier = 1.0
                    if i > 0:
                        prev = words[i - 1]
                        if prev in intensifiers:
                            multiplier *= float(intensifiers.get(prev, 1.0))
                        if prev in diminishers:
                            multiplier *= float(diminishers.get(prev, 1.0))

                    value = base * multiplier
                    sentiment_sum += value
                    sentiment_count += 1

                    if value > 0:
                        final_pos += 1
                    elif value < 0:
                        final_neg += 1

            # Final score and confidence
            if sentiment_count > 0:
                sentiment_score = max(-1.0, min(1.0, sentiment_sum / sentiment_count))
            else:
                sentiment_score = 0.0

            confidence = 0.0
            scale = getattr(config, 'CONFIDENCE_WORDS_SCALE', 5)
            if sentiment_count > 0:
                confidence = min(1.0, sentiment_count / float(scale))

            # Determine sentiment label using configurable thresholds
            pos_thr = getattr(config, 'SENTIMENT_POSITIVE_THRESHOLD', 0.2)
            neg_thr = getattr(config, 'SENTIMENT_NEGATIVE_THRESHOLD', -0.2)
            if sentiment_score >= pos_thr:
                sentiment_label = 'positive'
            elif sentiment_score <= neg_thr:
                sentiment_label = 'negative'
            else:
                sentiment_label = 'neutral'

            return {
                'score': round(sentiment_score, 3),
                'positive_count': final_pos,
                'negative_count': final_neg,
                'label': sentiment_label,
                'total_words': len(words),
                'sentiment_words_found': sentiment_count,
                'confidence': round(confidence, 3)
            }
        except Exception as e:
            print(f"Error in sentiment analysis: {e}")
            return {
                'score': 0,
                'positive_count': 0,
                'negative_count': 0,
                'label': 'neutral',
                'total_words': 0,
                'sentiment_words_found': 0,
                'confidence': 0.0
            }
    
    def analyze_contexts(self, contexts: List[str]) -> Dict:
        """Analyze multiple contexts and return aggregated sentiment"""
        if not contexts:
            return {
                'sentiment_score': 0,
                'positive_contexts': 0,
                'negative_contexts': 0,
                'neutral_contexts': 0,
                'total_contexts': 0,
                'score_range': (0, 0)
            }

        all_scores = []
        positive_count = 0
        negative_count = 0
        neutral_count = 0
        weighted_sum = 0.0
        weight_total = 0.0

        for context in contexts:
            if not context or len(context.strip()) == 0:
                continue

            analysis = self.analyze_text(context)
            score = analysis.get('score', 0.0)
            conf = analysis.get('confidence', 0.0)
            all_scores.append(score)

            # Weighted aggregation by confidence
            weighted_sum += score * conf
            weight_total += conf

            if analysis['label'] == 'positive':
                positive_count += 1
            elif analysis['label'] == 'negative':
                negative_count += 1
            else:
                neutral_count += 1

        if weight_total > 0:
            avg_score = weighted_sum / weight_total
        elif all_scores:
            avg_score = sum(all_scores) / len(all_scores)
        else:
            avg_score = 0.0

        min_score = min(all_scores) if all_scores else 0.0
        max_score = max(all_scores) if all_scores else 0.0

        return {
            'sentiment_score': round(avg_score, 3),
            'positive_contexts': positive_count,
            'negative_contexts': negative_count,
            'neutral_contexts': neutral_count,
            'total_contexts': len(contexts),
            'score_range': (round(min_score, 3), round(max_score, 3))
        }