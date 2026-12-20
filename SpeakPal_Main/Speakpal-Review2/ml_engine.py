import re

DOMAIN_KEYWORDS = {
    "Technical": ["python", "sql", "database", "api", "query", "nosql", "git", "table", "schema", "server", "code", "function", "system", "index", "rest", "architecture", "data", "software"],
    "HR": ["team", "lead", "challenge", "collaborate", "solve", "conflict", "strengths", "experience", "communication", "grow", "learned", "manage", "project", "feedback", "goal"],
    "DataScience": ["model", "learning", "supervised", "unsupervised", "features", "dataset", "pandas", "numpy", "precision", "recall", "metrics", "training", "overfitting", "regression"],
    "SystemDesign": ["scalability", "load", "balancer", "cache", "latency", "throughput", "microservices", "horizontal", "vertical", "redis", "sharding", "distributed", "redundancy"]
}

def evaluate_answer(question: str, answer: str, category: str = "Technical"):
    clean_text = answer.strip()
    words = re.findall(r'\b[a-zA-Z]{2,}\b', clean_text.lower())
    word_count = len(words)

    if word_count == 0:
        return {"overall": 0, "communication": 0, "confidence": 0, "clarity": 0}

    # 1. Clarity: Sentence structure, length variance, and readability
    sentences = [s for s in re.split(r'[.!?]+', clean_text) if s.strip()]
    avg_sentence_len = word_count / max(1, len(sentences))
    if 10 <= avg_sentence_len <= 22:
        clarity_score = 92
    elif 6 <= avg_sentence_len <= 28:
        clarity_score = 84
    else:
        clarity_score = 72

    # 2. Communication: Depth of explanation and domain vocabulary breadth
    target_keywords = DOMAIN_KEYWORDS.get(category, DOMAIN_KEYWORDS["Technical"])
    matched_keywords = [w for w in set(words) if w in target_keywords]
    depth_factor = min(40, int((word_count / 45.0) * 40))
    vocab_factor = min(50, len(matched_keywords) * 14)
    communication_score = max(35, min(96, depth_factor + vocab_factor + 10))

    # 3. Confidence: Assertive tone, lack of hesitant hesitation markers
    fillers = ["maybe", "i think", "sort of", "kind of", "probably", "um", "uh", "not sure", "possibly"]
    filler_count = sum(clean_text.lower().count(f) for f in fillers)
    confidence_base = 86 if word_count >= 25 else 70
    confidence_score = max(35, min(95, confidence_base - (filler_count * 8) + (6 if word_count > 40 else 0)))

    # 4. Overall Weighted Score
    overall = int((communication_score * 0.40) + (clarity_score * 0.35) + (confidence_score * 0.25))

    return {
        "overall": max(20, min(98, overall)),
        "communication": max(20, min(98, communication_score)),
        "confidence": max(20, min(98, confidence_score)),
        "clarity": max(20, min(98, clarity_score))
    }