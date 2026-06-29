## MIT MathNet Dataset Analysis

### Key Metrics
- 30,676 expert-authored problems
- 47 countries represented
- 17 languages supported
- 25,000+ page corpus

### Technical Pipeline
1. Document OCR with dots-ocr
2. Problem/solution extraction via Gemini-2.5-Flash + GPT-4.1
3. Three-stage verification process

### Benchmark Tasks
1. Problem Solving (78.4% Gemini-3.1-Pro accuracy)
2. Math-Aware Retrieval (<5% Recall@1)
3. Retrieval-Augmented Solving (97.3% with expert retrieval)

### Taxonomy Coverage
- Geometry (23.7%)
- Algebra (28.4%)
- Number Theory (19.1%)
- Combinatorics (28.8%)