"""
JobForge AI — Skill Inventory builder.

Writes the SkillInventory JSON that the Tailor Agent treats as its only source of facts.
It does not parse CVs: the inventory is hand-written Python using the models in
`src/jobforge/models/cv.py`.

Your own profile stays private:
    1. Copy this file to `scripts/my_skill_inventory.py` (git-ignored).
    2. Edit `build_inventory()` there to describe yourself.
    3. Run this script; it uses `my_skill_inventory.py` when present,
       otherwise the fictional example below.

Usage:
    python scripts/extract_skill_inventory.py

Output: data/skill_inventory.json (git-ignored)
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from jobforge.config.settings import DATA_DIR
from jobforge.models.cv import EduEntry, ProjectEntry, SkillInventory, WorkEntry

PERSONAL_PROFILE = Path(__file__).parent / "my_skill_inventory.py"


def build_inventory() -> SkillInventory:
    """A fictional example profile. Replace it in your private copy."""
    return SkillInventory(
        technical_skills={
            "languages": ["Python", "SQL"],
            "machine_learning": ["scikit-learn", "XGBoost", "PyTorch"],
            "llm_and_agents": ["LangChain", "LangGraph", "RAG"],
            "data_engineering": ["pandas", "Airflow", "dbt"],
            "mlops_and_cloud": ["Docker", "FastAPI", "GitHub Actions", "AWS"],
        },
        projects=[
            ProjectEntry(
                name="Support Ticket Router",
                short_description="Classifies incoming support tickets and routes them to the right team.",
                technologies=["Python", "scikit-learn", "FastAPI", "Docker"],
                quantified_metrics=["0.91 macro-F1 on a held-out set"],
                domain="NLP",
                is_deployed=True,
                github_url="https://github.com/example/ticket-router",
            ),
            ProjectEntry(
                name="Policy Q&A Assistant",
                short_description="Retrieval-augmented assistant that answers questions over internal policy documents.",
                technologies=["LangChain", "RAG", "PyTorch"],
                quantified_metrics=["85% answer accuracy on a 200-question eval set"],
                domain="LLM applications",
            ),
        ],
        work_experience=[
            WorkEntry(
                role="Data Analyst",
                company="Example Retail Ltd",
                location="Manchester, UK",
                date_range="2021 – 2023",
                achievements=[
                    "Built weekly demand forecasts used by the planning team.",
                    "Automated reporting pipelines in Airflow and dbt.",
                ],
                quantified_metrics=["Cut report preparation time by 60%"],
            ),
        ],
        education=[
            EduEntry(
                degree="MSc Data Science",
                institution="Example University",
                date="2024",
                key_modules=["Machine Learning", "Deep Learning", "Statistics"],
            ),
        ],
        certifications=["Example Cloud Practitioner"],
        quantified_achievements=[
            "0.91 macro-F1 on a held-out set",
            "85% answer accuracy on a 200-question eval set",
            "Cut report preparation time by 60%",
        ],
    )


def _load_builder():
    """Use the private profile when it exists, otherwise the fictional example."""
    if not PERSONAL_PROFILE.exists():
        return build_inventory
    spec = importlib.util.spec_from_file_location("my_skill_inventory", PERSONAL_PROFILE)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {PERSONAL_PROFILE}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build_inventory


def main() -> None:
    builder = _load_builder()
    source = "private profile" if builder is not build_inventory else "fictional example"
    inventory = builder()
    output_path = DATA_DIR / "skill_inventory.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(inventory.model_dump(), f, indent=2)
    print(f"Skill Inventory ({source}) -> {output_path}")


if __name__ == "__main__":
    main()
