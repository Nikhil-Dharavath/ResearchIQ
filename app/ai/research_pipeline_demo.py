
from app.ai.research_pipeline import research_company

from app.configurations.defence_indigenisation import (
    DEFENCE_INDIGENISATION_CONFIG,
)
from app.services.qualification_adapter import (
    build_qualification_request,
)
from app.services.qualification_service import qualify_company


# A fictional company, so the demo makes no claims about a real one.
source_material = """

Company: Example Precision Works

Example Precision Works machines aluminium and stainless steel
components up to 400 mm in diameter.

The company is certified to ISO 9001:2015.

It has supplied machined brackets to a railway coach manufacturer
since 2019.

Its workshop in Faridabad has 12 CNC machines.
"""


# Stage 1: Research the company using the defence configuration.
result = research_company(
    source_material,
    DEFENCE_INDIGENISATION_CONFIG,
)


print("\nSTRUCTURED RESEARCH OUTPUT:\n")
print(result["extraction"].model_dump_json(indent=2))


print("\nEVIDENCE VALIDATION:")

if result["is_valid"]:
    print("All evidence quotations passed validation.")
else:
    print("Some evidence quotations failed validation.")

    for error in result["evidence_errors"]:
        print("-", error)


print("\nAGGREGATED EVIDENCE:\n")

if result["aggregation"] is not None:
    print(
        result["aggregation"].model_dump_json(indent=2)
    )
else:
    print("Aggregation skipped: evidence validation failed.")


print("\nTOKEN USAGE:")
print(result["usage"])


print("\nQUALIFICATION ASSESSMENT:\n")

if result["aggregation"] is not None:

    qualification_request = build_qualification_request(
        company_id=1,
        aggregation=result["aggregation"],
        config=DEFENCE_INDIGENISATION_CONFIG,
    )

    qualification = qualify_company(
        qualification_request,
        DEFENCE_INDIGENISATION_CONFIG,
    )

    print(
        qualification.model_dump_json(indent=2)
    )

else:
    print("Qualification skipped: evidence validation failed.")
