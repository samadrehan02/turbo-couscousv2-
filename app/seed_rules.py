from app.chroma_store import (
    add_rule,
    add_intent,
    comparison_collection,
)
import uuid


def add_comparison_type(name: str, description: str):
    comparison_collection.add(
        ids=[f"{name}_{uuid.uuid4()}"],
        documents=[description],
        metadatas=[{"comparison_type": name}]
    )

def seed():

    add_intent(
        intent="comparison",
        description="How do I compare to others?"
    )

    add_intent(
        intent="comparison",
        description="How do I compare to other companies?"
    )

    add_intent(
        intent="comparison",
        description="Wie schneide ich im Vergleich ab?"
    )

    add_intent(
        intent="comparison",
        description="How do I perform compared to others?"
    )

    add_intent(
        intent="comparison",
        description="Am I better or worse than others?"
    )

    add_intent(
        intent="score_trend",
        description="Questions about how a company's score changes over time"
    )

    add_intent(
        intent="score_reasons",
        description="Questions asking why a score is low or what factors affect it"
    )

    add_intent(
        intent="business_impact",
        description="Questions about business, insurance, or financial impact of a score"
    )

    add_intent(
        intent="chat",
        description="General conversation or non-analytical questions"
    )

    add_comparison_type(
        "sector_comparison",
        "How do I compare to my industry or sector?"
    )

    add_comparison_type(
        "sector_comparison",
        "Wie schneide ich im Vergleich zu meiner Branche ab?"
    )

    add_comparison_type(
        "sector_comparison",
        "How does my score compare to companies in my sector?"
    )

    add_comparison_type(
        "size_comparison",
        "How do I compare to companies of similar size?"
    )

    add_comparison_type(
        "size_comparison",
        "How does my score compare to companies with a similar number of employees?"
    )

    add_comparison_type(
        "size_comparison",
        "Wie schneide ich im Vergleich zu ähnlich großen Firmen ab?"
    )

    add_rule(
        rule_id="score_trend_rule",
        intent="score_trend",
        content="""
To answer a score trend question:
- Query historical FinalScore values for the given UserId
- Use tblExternalScanResult
- Order by ScanExecutionDate ascending
- Return ScanExecutionDate and FinalScore
"""
    )

    add_rule(
        rule_id="sector_comparison_rule",
        intent="sector_comparison",
        content="""
To compare a user against their sector:
- Join tblFM_UserDetails to tblFM_Sector
- Determine the user's SectorId
- Compute AVG(FinalScore) for users in the same sector
- Compare with the user's latest FinalScore
"""
    )

    add_rule(
        rule_id="size_comparison_rule",
        intent="size_comparison",
        content="""
To compare a user against similar-sized companies:
- Use TotalEmployees from tblFM_UserDetails
- Group companies into similar employee ranges
- Compute AVG(FinalScore) for the same size group
- Compare with the user's latest FinalScore
"""
    )

    add_rule(
        rule_id="score_reasons_rule",
        intent="score_reasons",
        content="""
To explain why a score is low:
- Query the latest component scores from tblExternalScanResult
- Identify the lowest contributing scores
- Focus on technical weaknesses reflected in those components
"""
    )


if __name__ == "__main__":
    seed()