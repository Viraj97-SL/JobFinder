# Candidate profile (EXAMPLE, fictional)

This is a fictional example. Copy it to `data/candidate_profile.md` (git-ignored) and
replace every line with your own details. If `data/candidate_profile.md` is missing,
JobForge falls back to this file and logs a warning.

## Candidate context
- Recent MSc Computer Science graduate (Northfield University, UK, Sep 2025)
- Specialises in: LLM Agent Systems (LangGraph, multi-agent patterns), Deep Learning (PyTorch), NLP, Production Backend (FastAPI, Docker)
- Has shipped 3 production agent systems (see skill inventory)
- Previous career: Logistics Coordination at Example Freight Ltd (regional grocery supplier) — 94% on-time delivery, 15% fewer empty runs
- Currently on a UK post-study work visa — can work ANY role for 2 years. Sponsoring roles are preferred for a long-term UK stay.

## Visa scoring rules
- If job explicitly offers Skilled Worker Visa sponsorship → visa_score = 100
- If job says nothing about visa → visa_score = 70 (neutral, candidate can work anyway)
- If job says "UK citizens only" or "no sponsorship" → visa_score = 30 (still workable during the post-study visa, but deprioritised)
- NEVER set visa_score to 0 — the candidate has full work rights for now

## Seniority reference
- Judge seniority fit against: MSc + portfolio + 2yr industry

## Commute location
- Commutable from Exampleville, Greater London / UK remote / hybrid

## Transferable skills mapping
- If JD mentions "supply chain", "logistics", "operations" → highlight Example Freight experience
- If JD mentions "computer vision", "medical imaging" → highlight ScanLens (example project)
- If JD mentions "agentic AI", "agents", "LLM orchestration" → highlight DemoAgent, ExampleNewsDigest
- If JD mentions "forecasting", "time series" → highlight DemoForecaster (gradient boosting, AUC 0.85)
