# Sentiment Analysis Review

## Current Implementation Issues

### 🔴 Critical Issues

#### 1. **Simple Lexicon-Based Approach (Fragile)**
The current implementation uses basic word matching:
```python
positive_count = sum(1 for word in words if word in self.positive_words)
negative_count = sum(1 for word in words if word in self.negative_words)
sentiment_score = (positive_count - negative_count) / total_sentiment_words
```

**Problems:**
- **No context awareness**: "Not great" would count as positive (positive word "great")
- **Negation ignored**: "This is NOT bullish" counts as positive
- **Intensifiers missed**: "Very bullish" = "slightly bullish" (same weight)
- **Sarcasm fails**: "Yeah, sure, great investment" reads as positive
- **Domain-specific terms**: Financial language has unique patterns not captured

**Example failures:**
```
"I wouldn't touch this with a ten-foot pole" 
→ Current: positive (pole, touch, wouldn't ignored)
→ Correct: negative

"The loss was unfortunate but manageable"
→ Current: negative (loss, unfortunate)
→ Correct: neutral/mixed (context shows acceptance)

"This crash should wake up the market"
→ Current: negative (crash)
→ Correct: mixed (negative event but positive intent)
```

---

#### 2. **Fixed Threshold Classification (Arbitrary)**
```python
if sentiment_score > 0.2:
    sentiment_label = 'positive'
elif sentiment_score < -0.2:
    sentiment_label = 'negative'
else:
    sentiment_label = 'neutral'
```

**Problems:**
- **Hardcoded thresholds**: Why 0.2 and -0.2? No justification
- **Not calibrated**: No testing against human judgments
- **Binary distribution**: Stock mentions are rarely purely positive/negative
- **Middle bias**: Large neutral zone (−0.2 to 0.2) causes information loss
- **Not configurable**: Threshold in code, hard to adjust

---

#### 3. **No Word Negation Handling**
Current code processes each word independently:
```python
words = [word for word in tokens if word.isalnum() and word not in self.stop_words]
```

**Problems:**
- "**not** bullish" = "bullish" (one positive word counted)
- "**never** going up" = negative (only "up" positive, misses negation)
- "**no** profit" = "profit" (context reversed)
- "doesn't have growth" = "growth" (inverse completely missed)

**Financial language negation patterns:**
- "not", "no", "never", "neither", "nor"
- "won't", "wouldn't", "can't", "couldn't"
- "lacking", "absent", "without", "lack of"

---

#### 4. **No Intensity/Modifiers Captured**
```python
# Both treated the same:
"bullish" = 0.5 sentiment
"very bullish" = 0.5 sentiment
"extremely bullish" = 0.5 sentiment
"slightly bullish" = 0.5 sentiment
```

**Missing modifiers:**
- Intensifiers: very, extremely, really, quite, so, absolutely
- Diminishers: slightly, somewhat, kind of, sort of, rather, fairly
- Negators: not, no, never, without, lack

**Impact**: Score range compressed, nuance lost

---

#### 5. **Equal Weight for All Words**
```python
sentiment_score = (positive_count - negative_count) / total_sentiment_words
```

**Problems:**
- "bullish" and "buy" weighted equally
- Context length irrelevant: 1 positive word in 100-word text = same as 50 words
- No confidence measures
- Mentions with few sentiment words treated same as many sentiment words

---

#### 6. **Limited Word Lists**
Current positive words (~35): bullish, rocket, moon, surge, rally...
Current negative words (~40): bearish, crash, plunge, tank...

**Issues:**
- Only common expressions covered
- Financial jargon incomplete (underperform, headwinds, tailwinds)
- Domain-specific stocks missing (meme stocks have different language)
- New terms constantly emerge
- No slang handling (ape, diamond hands, rocket emojis)

---

### 🟡 Medium Issues

#### 7. **No Handling of Mixed Sentiment**
```python
"Great growth but concerning debt levels"
→ Positive: growth
→ Negative: debt
→ Score: 0.0 (neutral) ← Information loss!
```

Better: Return breakdown showing mixed sentiment

---

#### 8. **Minimum Text Length Check Too Simple**
```python
if not text or len(text.strip()) < 10:
    return {'score': 0, ...}
```

**Issues:**
- Some valid short comments: "BUY! 🚀" or "SELL NOW"
- Length doesn't correlate with quality
- Emoticons with sentiment ignored
- Should validate sentiment word presence instead

---

#### 9. **No Emoji/Special Character Handling**
Reddit sentiment often in emojis:
- 🚀 = bullish
- 💎 = strong/hold
- 📉 = bearish
- 💰 = bullish

Current code: filtered out or ignored

---

#### 10. **No Temporal/Urgency Words**
Missing important patterns:
- "will moon" = future positive
- "already crashed" = past negative
- "about to" = imminent
- "soon" = near-term

---

## What WOULD Be Robust

### Option 1: **Enhanced Lexicon (Medium Effort, Good Results)**

```python
class RobustSentimentAnalyzer:
    def __init__(self, ...):
        self.word_scores = {  # Instead of binary pos/neg
            'bullish': 0.8,
            'very_bullish': 1.0,
            'slightly_bullish': 0.4,
            'bearish': -0.8,
            'not_bullish': -0.4,  # Pre-computed negations
            'crash': -0.9,
            'mild_decline': -0.3,
        }
        self.negators = {'not', 'no', 'never', 'without', ...}
        self.intensifiers = {'very', 'extremely', 'really', ...}
        self.diminishers = {'slightly', 'somewhat', 'kind of', ...}
        self.emoji_sentiments = {'🚀': 0.7, '📉': -0.6, ...}
```

**Algorithm:**
1. Tokenize with n-grams (catch "not bullish" as unit)
2. Check for negators before each word (flip sign)
3. Check for modifiers (multiply weight by 0.5-1.5)
4. Combine with confidence scores
5. Handle special cases (emojis, caps, repeated letters)

---

### Option 2: **Pre-trained Model (Best Results, More Resources)**

Use fine-tuned transformer model:
- DistilBERT or RoBERTa trained on financial sentiment
- Handles context naturally
- Example: FinBERT, FinanicalPhraseBank
- Trade-off: More CPU/memory, slower

```python
from transformers import AutoTokenizer, AutoModelForSequenceClassification
model = AutoModelForSequenceClassification.from_pretrained(
    "ProsusAI/finbert"  # Financial BERT
)
```

---

### Option 3: **Hybrid Approach (Practical)**
1. Fast lexicon check first (filter obvious cases)
2. Fall back to ML for edge cases
3. Cache results

---

## Proposed Quick Improvements

### **Priority 1: Handle Negations**
```python
def analyze_text(self, text: str) -> Dict:
    # ... existing code ...
    
    # NEW: Handle negations
    negation_window = 2  # Look 2 words before/after
    negators = {'not', 'no', 'never', 'without', 'lack', "n't"}
    
    sentiment_words = []
    for i, word in enumerate(words):
        sentiment = 0
        if word in self.positive_words:
            sentiment = 1
        elif word in self.negative_words:
            sentiment = -1
        else:
            continue
        
        # Check for negation in window
        context_start = max(0, i - negation_window)
        context_end = min(len(words), i + negation_window)
        context = words[context_start:context_end]
        
        if any(neg in context for neg in negators):
            sentiment *= -1  # Flip sentiment
        
        sentiment_words.append(sentiment)
    
    # Score based on sentiment_words not word counts
    if sentiment_words:
        score = sum(sentiment_words) / len(sentiment_words)
    else:
        score = 0
```

---

### **Priority 2: Add Intensifier/Diminisher Weights**
```python
intensifiers = {'very': 1.5, 'extremely': 1.8, 'really': 1.3}
diminishers = {'slightly': 0.5, 'somewhat': 0.6, 'kind': 0.4}

for i, word in enumerate(words):
    multiplier = 1.0
    
    # Check previous word for modifier
    if i > 0:
        prev_word = words[i - 1]
        multiplier *= intensifiers.get(prev_word, 1.0)
        multiplier *= diminishers.get(prev_word, 1.0)
    
    if word in sentiment_words:
        sentiment_words[i] *= multiplier
```

---

### **Priority 3: Add Confidence Score**
```python
# Return confidence in the sentiment prediction
def analyze_text(self, text: str) -> Dict:
    # ... calculation ...
    
    confidence = min(len(sentiment_words) / 10, 1.0)  # More words = more confident
    
    return {
        'score': round(sentiment_score, 3),
        'confidence': round(confidence, 3),  # NEW
        'positive_count': positive_count,
        # ...
    }
```

---

### **Priority 4: Make Thresholds Configurable**
Move thresholds to `config.py`:
```python
# config.py
SENTIMENT_POSITIVE_THRESHOLD = float(
    os.getenv('STOCK_MINER_SENTIMENT_POSITIVE_THRESHOLD', '0.2')
)
SENTIMENT_NEGATIVE_THRESHOLD = float(
    os.getenv('STOCK_MINER_SENTIMENT_NEGATIVE_THRESHOLD', '-0.2')
)
```

---

### **Priority 5: Add More Financial Terms**
Expand word lists with:
```python
new_positive = [
    "tailwind", "catalyst", "thesis", "accumulate", "double", 
    "squeeze", "breakout", "oversold", "reversal", "convergence",
    "moat", "franchise", "secular", "rotation", "momentum"
]

new_negative = [
    "headwind", "downside", "risk", "liquidation", "cascade",
    "unwind", "bubble", "capitulation", "contagion", "systemic",
    "leverage", "divergence", "reversal", "deterioration"
]
```

---

## Recommendation Summary

**Current Implementation:** 
- ⚠️ **Not solid** - Too simplistic, misses negations and context
- ⚠️ **Not robust** - Breaks on common patterns (sarcasm, negation, modifiers)
- ✅ **Fast** - Simple word matching is CPU-efficient
- ⚠️ **Unvalidated** - No human testing/calibration

**For Production Use:** I'd recommend implementing these improvements in priority order:

1. **Add negation handling** (2-3 hours) - Will catch ~30% of current errors
2. **Make thresholds configurable** (30 min) - Allows tuning/A/B testing
3. **Add modifier weights** (2 hours) - Captures intensity nuances
4. **Expand financial word lists** (1-2 hours) - Better domain coverage
5. **Add confidence scores** (1 hour) - Know when prediction uncertain

**Total effort:** ~7-10 hours for 80% improvement
**Alternative:** Switch to FinBERT (more accurate, but slower/heavier)

